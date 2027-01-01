from django.urls import path

from apps.users.api.views.reference_views import list_cities, list_interests, list_provinces


urlpatterns = [
    path("cities/", list_cities, name="reference-cities"),
    path("provinces/", list_provinces, name="reference-provinces"),
    path("interests/", list_interests, name="reference-interests"),
]
