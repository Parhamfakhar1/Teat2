from django.urls import path

from apps.notification.api.views.notification_view import (
    list_notifications,
    mark_all_notifications_read,
    mark_notification_read,
    read_unread_notifications,
)


urlpatterns = [
    path("", list_notifications, name="list-notifications"),
    path("unread/read/", read_unread_notifications, name="read-unread-notifications"),
    path("read-all/", mark_all_notifications_read, name="read-all-notifications"),
    path("<int:notification_id>/read/", mark_notification_read, name="mark-notification-read"),
]
