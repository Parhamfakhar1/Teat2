from django.test import TestCase
from rest_framework.test import APIClient

from apps.notification.models import Notification
from apps.users.models import User


class NotificationHistoryAPITests(TestCase):
    def setUp(self):
        self.recipient = User.objects.create_user(email="notification-recipient@example.com", password="test-password")
        self.actor = User.objects.create_user(email="notification-actor@example.com", password="test-password")
        self.client = APIClient()
        self.client.force_authenticate(self.recipient)

    def test_history_is_paginated_scoped_and_read_actions_preserve_notifications(self):
        notifications = [
            Notification.objects.create(
                recipient=self.recipient,
                actor=self.actor,
                notification_type="test",
                message=f"Notification {index}",
            )
            for index in range(22)
        ]
        Notification.objects.create(
            recipient=self.actor,
            actor=self.recipient,
            notification_type="private",
            message="This belongs to another user.",
        )

        first_page = self.client.get("/api/notifications/?page=1&is_read=false")
        self.assertEqual(first_page.status_code, 200)
        self.assertEqual(first_page.data["count"], 22)
        self.assertEqual(len(first_page.data["data"]), 20)
        self.assertTrue(all(not item["is_read"] for item in first_page.data["data"]))
        self.assertEqual(Notification.objects.filter(recipient=self.recipient).count(), 22)

        marked = self.client.post(f"/api/notifications/{notifications[0].pk}/read/")
        self.assertEqual(marked.status_code, 200)
        self.assertTrue(marked.data["data"]["is_read"])
        self.assertEqual(
            self.client.post(f"/api/notifications/{notifications[0].pk}/read/").status_code,
            200,
        )
        self.assertEqual(
            self.client.post(f"/api/notifications/{Notification.objects.filter(recipient=self.actor).first().pk}/read/").status_code,
            404,
        )

        read_all = self.client.post("/api/notifications/read-all/")
        self.assertEqual(read_all.status_code, 200)
        self.assertEqual(read_all.data["updated_count"], 21)
        self.assertEqual(Notification.objects.filter(recipient=self.recipient, is_read=False).count(), 0)
        self.assertEqual(Notification.objects.filter(recipient=self.recipient).count(), 22)
