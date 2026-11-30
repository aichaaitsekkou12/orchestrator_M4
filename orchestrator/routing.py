
"""Table de routage versionnÃ©e des intentions autorisÃ©es."""

from django.conf import settings

ROUTING_TABLE_VERSION = settings.ROUTING_TABLE_VERSION

ROUTES = {
    "appointment": {
        "intent": "appointment",
        "service": "M1",
        "path": "/v1/appointments/requests",
        "endpoint": "/v1/appointments/requests",
        "timeout_setting": "M1_TIMEOUT_S",
        "timeout_s": 5,
        "idempotent": False,
    },
    "symptom_question": {
        "intent": "symptom_question",
        "service": "M2",
        "path": "/v1/diagnosis/steps",
        "endpoint": "/v1/diagnosis/steps",
        "timeout_setting": "M2_DIAGNOSIS_TIMEOUT_S",
        "timeout_s": 10,
        "idempotent": True,
    },
    "general_question": {
        "intent": "general_question",
        "service": "M2",
        "path": "/v1/questions/general",
        "endpoint": "/v1/questions/general",
        "timeout_setting": "M2_GENERAL_TIMEOUT_S",
        "timeout_s": 20,
        "idempotent": True,
    },
}


def get_route(intent):
    return ROUTES.get(intent)


def public_routes():
    """Expose les informations publiques avec les timeouts effectifs."""
    return [
        {
            "intent": route["intent"],
            "service": route["service"],
            "path": route["path"],
            "timeout_s": getattr(settings, route["timeout_setting"]),
            "idempotent": route["idempotent"],
        }
        for route in ROUTES.values()
    ]

