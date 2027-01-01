from datetime import date, timedelta

from django.test import TestCase
from rest_framework.test import APIClient

from apps.users.models import User
from apps.matching.models import ChatRequest
from apps.notification.models import Notification


class DiscoverFeedTests(TestCase):
    def setUp(self):
        self.viewer = User.objects.create_user(email="viewer@example.com", password="Test-password-123!")
        self.candidate = User.objects.create_user(
            email="candidate@example.com",
            password="Test-password-123!",
            gender=User.Gender.FEMALE,
            date_of_birth=date.today() - timedelta(days=30 * 365),
        )
        self.client = APIClient()
        self.client.force_authenticate(self.viewer)

    def test_discover_keeps_eligible_profiles_with_zero_score(self):
        response = self.client.get("/api/discover/profile/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total_profiles"], 1)
        self.assertEqual(response.data["data"][0]["id"], self.candidate.pk)

    def test_discover_filters_gender_and_age(self):
        response = self.client.get("/api/discover/profile/?gender=female&min_age=29&max_age=31")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([profile["id"] for profile in response.data["data"]], [self.candidate.pk])

        invalid_range = self.client.get("/api/discover/profile/?min_age=35&max_age=20")
        self.assertEqual(invalid_range.status_code, 400)


class ChatRequestNotificationTests(TestCase):
    def setUp(self):
        self.sender = User.objects.create_user(email="request-sender@example.com", password="test-password")
        self.receiver = User.objects.create_user(email="request-receiver@example.com", password="test-password")
        self.client = APIClient()

    def test_notifications_are_created_only_after_successful_accept_or_reject(self):
        accepted_request = ChatRequest.objects.create(from_user=self.sender, to_user=self.receiver)
        self.client.force_authenticate(self.receiver)
        accepted = self.client.post(f"/api/chat-requests/{accepted_request.pk}/accept/")
        self.assertEqual(accepted.status_code, 200)
        accepted_notification = Notification.objects.get(notification_type="chat_request_accepted")
        self.assertEqual(accepted_notification.recipient, self.sender)
        self.assertEqual(accepted_notification.actor, self.receiver)
        self.assertFalse(accepted_notification.is_read)

        duplicate_accept = self.client.post(f"/api/chat-requests/{accepted_request.pk}/accept/")
        self.assertEqual(duplicate_accept.status_code, 400)
        self.assertEqual(Notification.objects.count(), 1)

        other_sender = User.objects.create_user(email="other-sender@example.com", password="test-password")
        rejected_request = ChatRequest.objects.create(from_user=other_sender, to_user=self.receiver)
        rejected = self.client.post(f"/api/chat-requests/{rejected_request.pk}/reject/")
        self.assertEqual(rejected.status_code, 200)
        rejected_notification = Notification.objects.get(notification_type="chat_request_rejected")
        self.assertEqual(rejected_notification.recipient, other_sender)
        self.assertEqual(rejected_notification.actor, self.receiver)
        self.assertFalse(rejected_notification.is_read)

        duplicate_reject = self.client.post(f"/api/chat-requests/{rejected_request.pk}/reject/")
        self.assertEqual(duplicate_reject.status_code, 400)
        self.assertEqual(Notification.objects.count(), 2)
