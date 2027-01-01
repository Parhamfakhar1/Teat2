from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ImproperlyConfigured
from django.core import mail
from django.test import TestCase, override_settings
from unittest.mock import patch
from rest_framework.test import APIClient

from apps.users.models import City, Interest, PhoneOTP, ProfilePhoto, Province, User, UserSession


class IdentityVerificationAPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="person@example.com", password="test-password")
        self.admin = User.objects.create_user(
            email="admin@example.com", password="test-password", is_staff=True
        )
        self.client = APIClient()

    def tearDown(self):
        if self.user.identity_video:
            self.user.identity_video.storage.delete(self.user.identity_video.name)

    def test_upload_is_private_admin_only_and_not_returned_by_profile(self):
        video_bytes = b"0000ftypisomidentity-video"
        self.client.force_authenticate(self.user)
        uploaded = SimpleUploadedFile("id.mp4", video_bytes, content_type="video/mp4")
        response = self.client.post("/api/users/verification/video/", {"video": uploaded}, format="multipart")
        self.assertEqual(response.status_code, 200)

        status_response = self.client.get("/api/users/verification/")
        self.assertEqual(status_response.status_code, 200)
        self.assertEqual(status_response.data["status"], User.IdentityVerificationStatus.PENDING)
        self.assertEqual(status_response.data["reason"], "")
        self.assertIsNotNone(status_response.data["submitted_at"])
        self.assertFalse(status_response.data["is_verified"])

        self.user.refresh_from_db()
        self.assertTrue(self.user.identity_video.name.startswith(f"identity_verification/{self.user.pk}/"))
        self.assertTrue(self.user.identity_video.storage.exists(self.user.identity_video.name))
        with self.assertRaises(ValueError):
            self.user.identity_video.url

        profile = self.client.get("/api/users/profile/")
        self.assertEqual(profile.status_code, 200)
        self.assertFalse(any("identity_video" in key for key in profile.data["data"]))
        self.assertFalse(any("identity_verification" in str(value) for value in profile.data["data"].values()))
        self.assertIn("is_verified", profile.data["data"])

        denied = self.client.get(f"/api/users/admin/users/{self.user.pk}/identity-video/")
        self.assertEqual(denied.status_code, 403)

        self.client.force_authenticate(self.admin)
        admin_status = self.client.get(f"/api/users/admin/users/{self.user.pk}/verification/")
        self.assertEqual(admin_status.status_code, 200)
        self.assertEqual(admin_status.data["status"], User.IdentityVerificationStatus.PENDING)
        streamed = self.client.get(f"/api/users/admin/users/{self.user.pk}/identity-video/")
        self.assertEqual(streamed.status_code, 200)
        self.assertEqual(streamed["Content-Type"], "video/mp4")
        self.assertEqual(b"".join(streamed.streaming_content), video_bytes)
        self.assertIn("no-store", streamed["Cache-Control"])

        self.client.patch(
            f"/api/users/admin/users/{self.user.pk}/verification/",
            {"is_verified": True},
            format="json",
        )
        self.user.refresh_from_db()
        previous_video_name = self.user.identity_video.name
        self.client.force_authenticate(self.user)
        replacement = self.client.post(
            "/api/users/verification/video/",
            {"video": SimpleUploadedFile("replacement.mp4", b"0000ftypisomnew-video", content_type="video/mp4")},
            format="multipart",
        )
        self.assertEqual(replacement.status_code, 200)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_verified)
        self.assertFalse(self.user.identity_video.storage.exists(previous_video_name))

    def test_video_upload_rejects_invalid_type_and_size(self):
        self.client.force_authenticate(self.user)
        invalid = self.client.post(
            "/api/users/verification/video/",
            {"video": SimpleUploadedFile("fake.mp4", b"not a video")},
            format="multipart",
        )
        self.assertEqual(invalid.status_code, 400)

        with override_settings(MAX_IDENTITY_VIDEO_SIZE=8):
            too_large = self.client.post(
                "/api/users/verification/video/",
                {"video": SimpleUploadedFile("large.mp4", b"0000ftyp" + b"x")},
                format="multipart",
            )
        self.assertEqual(too_large.status_code, 400)

    def test_only_admin_can_change_verification_and_profile_cannot_override_it(self):
        self.client.force_authenticate(self.user)
        ordinary_user = self.client.patch(
            f"/api/users/admin/users/{self.user.pk}/verification/",
            {"is_verified": True},
            format="json",
        )
        self.assertEqual(ordinary_user.status_code, 403)
        profile_update = self.client.patch(
            "/api/users/update/", {"is_verified": True}, format="json"
        )
        self.assertEqual(profile_update.status_code, 400)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_verified)

        self.client.force_authenticate(self.admin)
        verified = self.client.patch(
            f"/api/users/admin/users/{self.user.pk}/verification/",
            {"is_verified": True},
            format="json",
        )
        self.assertEqual(verified.status_code, 200)
        self.assertTrue(verified.data["is_verified"])

        invalid = self.client.patch(
            f"/api/users/admin/users/{self.user.pk}/verification/",
            {"is_verified": "not-a-bool"},
            format="json",
        )
        self.assertEqual(invalid.status_code, 400)

        self.client.force_authenticate(self.user)
        unverified = self.client.patch(
            "/api/users/update/", {"identity_video": "somewhere.mp4"}, format="json"
        )
        self.assertEqual(unverified.status_code, 400)


class AuthLifecycleAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_password_reset_is_enumeration_safe_and_revokes_old_sessions(self):
        user = User.objects.create_user(email="reset@example.com", password="Original-password-123!")
        login = self.client.post(
            "/api/users/auth/login/email/",
            {"email": user.email, "password": "Original-password-123!"},
            format="json",
        )
        self.assertEqual(login.status_code, 200)

        with override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
            existing = self.client.post("/api/users/auth/password-reset/request/", {"email": user.email}, format="json")
            missing = self.client.post("/api/users/auth/password-reset/request/", {"email": "missing@example.com"}, format="json")
            self.assertEqual(existing.status_code, 200)
            self.assertEqual(existing.data, missing.data)
            self.assertEqual(len(mail.outbox), 1)
            token = mail.outbox[0].body.split("token: ", 1)[1].splitlines()[0]

            reset = self.client.post(
                "/api/users/auth/password-reset/confirm/",
                {"email": user.email, "token": token, "new_password": "New-password-456!"},
                format="json",
            )
        self.assertEqual(reset.status_code, 200)

        old_password = self.client.post(
            "/api/users/auth/login/email/",
            {"email": user.email, "password": "Original-password-123!"},
            format="json",
        )
        new_password = self.client.post(
            "/api/users/auth/login/email/",
            {"email": user.email, "password": "New-password-456!"},
            format="json",
        )
        self.assertEqual(old_password.status_code, 401)
        self.assertEqual(new_password.status_code, 200)
        old_refresh = self.client.post(
            "/api/users/auth/token/refresh/",
            {"refresh": login.data["refresh"]},
            format="json",
        )
        self.assertEqual(old_refresh.status_code, 401)

    def test_phone_registration_and_login_work_with_development_sms_fallback(self):
        with override_settings(DEBUG=True, SMS_DEBUG_CODE_ENABLED=True):
            with patch("apps.users.api.views.auth_views.send_sms", side_effect=ImproperlyConfigured("SMS provider missing")):
                request = self.client.post(
                    "/api/users/auth/register/phone/request-code/",
                    {"phone_number": "09123456789"},
                    format="json",
                )
                self.assertEqual(request.status_code, 200)
                code = request.data["debug_code"]
                challenge = PhoneOTP.objects.get(phone_number="09123456789", purpose=PhoneOTP.Purpose.REGISTER)
                self.assertNotEqual(challenge.code_digest, code)

                registered = self.client.post(
                    "/api/users/auth/register/phone/verify-code/",
                    {"phone_number": "09123456789", "code": code},
                    format="json",
                )
                self.assertEqual(registered.status_code, 201)
                self.assertTrue(User.objects.get(phone_number="09123456789").phone_verified)

                reused = self.client.post(
                    "/api/users/auth/register/phone/verify-code/",
                    {"phone_number": "09123456789", "code": code},
                    format="json",
                )
                self.assertEqual(reused.status_code, 400)

                login_code = self.client.post(
                    "/api/users/auth/login/phone/request-code/",
                    {"phone_number": "09123456789"},
                    format="json",
                ).data["debug_code"]
                phone_login = self.client.post(
                    "/api/users/auth/login/phone/verify-code/",
                    {"phone_number": "09123456789", "code": login_code},
                    format="json",
                )
                self.assertEqual(phone_login.status_code, 200)

    def test_otp_rate_limit_returns_retry_headers_and_a_localized_message(self):
        with override_settings(DEBUG=True, SMS_DEBUG_CODE_ENABLED=True):
            with patch("apps.users.api.views.auth_views.send_sms", side_effect=ImproperlyConfigured("SMS provider missing")):
                for phone in ("09123456780", "09123456781", "09123456782"):
                    response = self.client.post(
                        "/api/users/auth/register/phone/request-code/",
                        {"phone_number": phone},
                        format="json",
                        REMOTE_ADDR="203.0.113.222",
                    )
                    self.assertEqual(response.status_code, 200)

                limited = self.client.post(
                    "/api/users/auth/register/phone/request-code/",
                    {"phone_number": "09123456783"},
                    format="json",
                    REMOTE_ADDR="203.0.113.222",
                )
        self.assertEqual(limited.status_code, 429)
        self.assertTrue(limited["Retry-After"].isdigit())
        self.assertIn("X-RateLimit-Limit", limited)
        self.assertIn("X-RateLimit-Remaining", limited)
        self.assertIn("X-RateLimit-Reset", limited)
        self.assertIn("تعداد درخواست‌ها", limited.data["error"]["message"])

    def test_device_sessions_can_be_listed_revoked_individually_and_all_at_once(self):
        user = User.objects.create_user(email="sessions@example.com", password="Password-12345!")
        first = self.client.post(
            "/api/users/auth/login/email/",
            {"email": user.email, "password": "Password-12345!"},
            format="json",
            HTTP_X_DEVICE_NAME="Desktop",
        )
        second = self.client.post(
            "/api/users/auth/login/email/",
            {"email": user.email, "password": "Password-12345!"},
            format="json",
            HTTP_X_DEVICE_NAME="Phone",
        )
        first_client = APIClient()
        first_client.credentials(HTTP_AUTHORIZATION=f"JWT {first.data['access']}")
        second_client = APIClient()
        second_client.credentials(HTTP_AUTHORIZATION=f"JWT {second.data['access']}")

        listed = first_client.get("/api/users/auth/sessions/")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.data["data"]), 2)
        self.assertEqual({item["device"] for item in listed.data["data"]}, {"Desktop", "Phone"})
        self.assertEqual(sum(item["current"] for item in listed.data["data"]), 1)

        from rest_framework_simplejwt.tokens import UntypedToken
        second_session_id = UntypedToken(second.data["access"]).get("session_id")
        revoked = first_client.delete(f"/api/users/auth/sessions/{second_session_id}/")
        self.assertEqual(revoked.status_code, 200)
        self.assertEqual(second_client.get("/api/users/profile/").status_code, 401)

        logout_all = first_client.post("/api/users/auth/logout/all/")
        self.assertEqual(logout_all.status_code, 200)
        self.assertEqual(first_client.get("/api/users/profile/").status_code, 401)
        stale_refresh = self.client.post(
            "/api/users/auth/token/refresh/",
            {"refresh": first.data["refresh"]},
            format="json",
        )
        self.assertEqual(stale_refresh.status_code, 401)

    def test_deleted_account_releases_email_for_registration(self):
        registered = self.client.post(
            "/api/users/auth/register/email/",
            {"email": "reusable@example.com", "password": "Password-12345!"},
            format="json",
        )
        self.assertEqual(registered.status_code, 201)
        self.client.credentials(HTTP_AUTHORIZATION=f"JWT {registered.data['access']}")
        deleted = self.client.delete("/api/users/delete/")
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(self.client.get("/api/users/profile/").status_code, 401)

        self.client.credentials()
        replacement = self.client.post(
            "/api/users/auth/register/email/",
            {"email": "reusable@example.com", "password": "Different-password-456!"},
            format="json",
        )
        self.assertEqual(replacement.status_code, 201)

    def test_reference_data_and_profile_location_ids_are_writable(self):
        user = User.objects.create_user(email="location@example.com", password="Password-12345!")
        province = Province.objects.create(province_id="01", name="Test Province")
        city = City.objects.create(city_id="0101", name="Test City", province=province)
        interest = Interest.objects.create(name="Hiking")
        self.client.force_authenticate(user)

        self.assertEqual(self.client.get("/api/references/provinces/").data[0]["id"], province.pk)
        self.assertEqual(
            self.client.get(f"/api/references/cities/?province_id={province.pk}").data[0]["id"],
            city.pk,
        )
        self.assertEqual(self.client.get("/api/references/interests/").data[0]["id"], interest.pk)

        updated = self.client.patch(
            "/api/users/update/",
            {"city_id": city.pk, "province_id": province.pk, "interests": [interest.pk]},
            format="json",
        )
        self.assertEqual(updated.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.city, city)
        self.assertEqual(user.province, province)
        self.assertEqual(list(user.interests.all()), [interest])

    def test_email_and_phone_changes_require_confirmation(self):
        user = User.objects.create_user(email="contact-change@example.com", password="Password-12345!")
        self.client.force_authenticate(user)

        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            DEBUG=True,
            SMS_DEBUG_CODE_ENABLED=True,
        ):
            email_request = self.client.post(
                "/api/users/auth/change-email/request/",
                {"email": "new-contact@example.com"},
                format="json",
            )
            self.assertEqual(email_request.status_code, 200)
            email_token = mail.outbox[-1].body.rsplit(": ", 1)[1].strip()
            email_confirm = self.client.post(
                "/api/users/auth/change-email/confirm/",
                {"email": "new-contact@example.com", "token": email_token},
                format="json",
            )
            self.assertEqual(email_confirm.status_code, 200)
            user.refresh_from_db()
            self.assertEqual(user.email, "new-contact@example.com")

            with patch("apps.users.api.views.auth_views.send_sms", side_effect=ImproperlyConfigured("SMS provider missing")):
                phone_request = self.client.post(
                    "/api/users/auth/change-phone/request/",
                    {"phone_number": "09123456789"},
                    format="json",
                )
            self.assertEqual(phone_request.status_code, 200)
            phone_confirm = self.client.post(
                "/api/users/auth/change-phone/confirm/",
                {"phone_number": "09123456789", "code": phone_request.data["debug_code"]},
                format="json",
            )
            self.assertEqual(phone_confirm.status_code, 200)
            user.refresh_from_db()
            self.assertEqual(user.phone_number, "09123456789")
            self.assertTrue(user.phone_verified)

    def test_profile_photo_gallery_supports_primary_selection_and_delete(self):
        from io import BytesIO
        from PIL import Image

        user = User.objects.create_user(email="photos@example.com", password="Password-12345!")
        self.client.force_authenticate(user)

        def upload(name, color):
            image_bytes = BytesIO()
            Image.new("RGB", (2, 2), color=color).save(image_bytes, format="PNG")
            return SimpleUploadedFile(name, image_bytes.getvalue(), content_type="image/png")

        first = self.client.post("/api/users/photos/", {"image": upload("first.png", "red")}, format="multipart")
        second = self.client.post("/api/users/photos/", {"image": upload("second.png", "blue")}, format="multipart")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertTrue(first.data["data"]["is_primary"])
        self.assertFalse(second.data["data"]["is_primary"])

        selected = self.client.post(f"/api/users/photos/{second.data['data']['id']}/set-primary/")
        self.assertEqual(selected.status_code, 200)
        self.assertTrue(selected.data["data"]["is_primary"])
        deleted = self.client.delete(f"/api/users/photos/{second.data['data']['id']}/")
        self.assertEqual(deleted.status_code, 200)
        photos = self.client.get("/api/users/photos/")
        self.assertEqual(photos.status_code, 200)
        self.assertEqual(len(photos.data), 1)
        self.assertTrue(photos.data[0]["is_primary"])

        for photo in ProfilePhoto.objects.filter(user=user):
            photo.image.storage.delete(photo.image.name)


class ReferenceImportCommandTests(TestCase):
    def test_import_command_loads_long_city_ids_and_is_idempotent(self):
        import json
        import tempfile
        from io import StringIO
        from pathlib import Path

        from django.core.management import call_command

        with tempfile.TemporaryDirectory() as data_dir:
            directory = Path(data_dir)
            (directory / "provinces.json").write_text(
                json.dumps([{"id": 100, "name": "Test Province"}]),
                encoding="utf-8",
            )
            (directory / "cities.json").write_text(
                json.dumps([{"id": 1000001001101, "name": "Test City", "province_id": 100}]),
                encoding="utf-8",
            )

            call_command("load_references", data_dir=data_dir, stdout=StringIO())
            call_command("load_references", data_dir=data_dir, stdout=StringIO())

        self.assertEqual(Province.objects.count(), 1)
        self.assertEqual(City.objects.count(), 1)
        city = City.objects.get()
        self.assertEqual(city.city_id, "1000001001101")
        self.assertEqual(city.province.name, "Test Province")
