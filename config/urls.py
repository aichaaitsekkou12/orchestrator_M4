
"""Routes racine du service M4."""

from django.urls import include, path

urlpatterns = [
    path("", include("orchestrator.urls")),
]
