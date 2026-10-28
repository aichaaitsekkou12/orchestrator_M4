
"""Routes HTTP de l'orchestrateur."""

from django.urls import path

from orchestrator.views import (
    HealthView,
    OrchestrateView,
    RoutesView,
)

urlpatterns = [
    path("health", HealthView.as_view(), name="health"),
    path("v1/orchestrate", OrchestrateView.as_view(), name="orchestrate"),
    path("v1/routes", RoutesView.as_view(), name="routes"),
]
