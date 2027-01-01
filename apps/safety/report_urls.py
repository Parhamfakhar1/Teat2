from django.urls import path

from apps.safety.api.views.report_views import create_report


urlpatterns = [path("", create_report, name="create-report")]
