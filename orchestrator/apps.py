
from django.apps import AppConfig


class OrchestratorConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "orchestrator"

    def ready(self):
        # Le routage est défini dans orchestrator.routing.
        from orchestrator import routing  # noqa: F401
