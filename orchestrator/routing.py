
"""Versioned routing table with configurable additional intents."""

import json
import re
from numbers import Real

from django.conf import settings


ROUTING_TABLE_VERSION = settings.ROUTING_TABLE_VERSION

DEFAULT_ROUTES = {
    "appointment": {
        "intent": "appointment",
        "service": "M1",
        "path": "/v1/appointments/requests",
        "endpoint": "/v1/appointments/requests",
        "timeout_setting": "M1_TIMEOUT_S",
        "timeout_s": settings.M1_TIMEOUT_S,
        "idempotent": False,
    },
    "symptom_question": {
        "intent": "symptom_question",
        "service": "M2",
        "path": "/v1/diagnosis/steps",
        "endpoint": "/v1/diagnosis/steps",
        "timeout_setting": "M2_DIAGNOSIS_TIMEOUT_S",
        "timeout_s": settings.M2_DIAGNOSIS_TIMEOUT_S,
        "idempotent": True,
    },
    "general_question": {
        "intent": "general_question",
        "service": "M2",
        "path": "/v1/questions/general",
        "endpoint": "/v1/questions/general",
        "timeout_setting": "M2_GENERAL_TIMEOUT_S",
        "timeout_s": settings.M2_GENERAL_TIMEOUT_S,
        "idempotent": True,
    },
}

ALLOWED_NEW_INTENT_ENDPOINT = "/v1/questions/general"


def load_configured_routes():
    """Load additional intents without replacing default routes."""
    raw_config = settings.ROUTING_TABLE_JSON

    try:
        additional_routes = json.loads(raw_config)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError(
            "ROUTING_TABLE_JSON must contain valid JSON."
        ) from exc

    if not isinstance(additional_routes, dict):
        raise ValueError("ROUTING_TABLE_JSON must be a JSON object.")

    routes = {
        intent: route.copy()
        for intent, route in DEFAULT_ROUTES.items()
    }

    for intent, config in additional_routes.items():
        if intent in DEFAULT_ROUTES:
            raise ValueError(
                f"Cannot override the default intent '{intent}'."
            )

        if not isinstance(intent, str) or not re.fullmatch(
            r"[a-z][a-z0-9_]{1,63}", intent
        ):
            raise ValueError(
                f"Invalid additional intent name: {intent!r}."
            )

        if not isinstance(config, dict):
            raise ValueError(
                f"Invalid configuration for intent '{intent}'."
            )

        required_fields = {
            "service",
            "path",
            "timeout_setting",
            "idempotent",
        }

        if set(config) != required_fields:
            raise ValueError(
                f"Intent '{intent}' must contain exactly: "
                "service, path, timeout_setting, idempotent."
            )

        if config["service"] != "M2":
            raise ValueError(
                f"Additional intent '{intent}' must use service M2."
            )

        if config["path"] != ALLOWED_NEW_INTENT_ENDPOINT:
            raise ValueError(
                f"Additional intent '{intent}' must use "
                f"{ALLOWED_NEW_INTENT_ENDPOINT}."
            )

        if config["timeout_setting"] != "M2_GENERAL_TIMEOUT_S":
            raise ValueError(
                f"Additional intent '{intent}' must use "
                "M2_GENERAL_TIMEOUT_S."
            )

        if config["idempotent"] is not True:
            raise ValueError(
                f"Additional intent '{intent}' must be idempotent."
            )

        routes[intent] = {
            "intent": intent,
            "service": "M2",
            "path": ALLOWED_NEW_INTENT_ENDPOINT,
            "endpoint": ALLOWED_NEW_INTENT_ENDPOINT,
            "timeout_setting": "M2_GENERAL_TIMEOUT_S",
            "timeout_s": settings.M2_GENERAL_TIMEOUT_S,
            "idempotent": True,
        }

    return routes


ROUTES = load_configured_routes()


def validate_routing_config(routes=None):
    """Validate the complete routing table."""
    routes = ROUTES if routes is None else routes

    if not isinstance(routes, dict) or not routes:
        raise ValueError(
            "Routing configuration must be a non-empty dictionary."
        )

    required_fields = {
        "intent",
        "service",
        "path",
        "endpoint",
        "timeout_setting",
        "timeout_s",
        "idempotent",
    }

    allowed_endpoints = {
        "M1": {
            "/v1/appointments/requests",
        },
        "M2": {
            "/v1/questions/general",
            "/v1/diagnosis/steps",
        },
    }

    for intent, route in routes.items():
        if not isinstance(route, dict):
            raise ValueError(
                f"Invalid route configuration for '{intent}'."
            )

        missing = required_fields - route.keys()
        if missing:
            raise ValueError(
                f"Route '{intent}' is missing fields: "
                f"{', '.join(sorted(missing))}."
            )

        if route["intent"] != intent:
            raise ValueError(
                f"Route intent mismatch for '{intent}'."
            )

        service = route["service"]
        if service not in allowed_endpoints:
            raise ValueError(
                f"Invalid service for route '{intent}'."
            )

        for field in ("path", "endpoint"):
            value = route[field]
            if (
                not isinstance(value, str)
                or value not in allowed_endpoints[service]
                or not value.startswith("/")
            ):
                raise ValueError(
                    f"Invalid {field} for route '{intent}'."
                )

        if route["path"] != route["endpoint"]:
            raise ValueError(
                f"Route path and endpoint must match for '{intent}'."
            )

        timeout_setting = route["timeout_setting"]
        if not isinstance(timeout_setting, str) or not hasattr(
            settings, timeout_setting
        ):
            raise ValueError(
                f"Unknown timeout setting for route '{intent}'."
            )

        configured_timeout = getattr(settings, timeout_setting)

        if (
            isinstance(configured_timeout, bool)
            or not isinstance(configured_timeout, Real)
            or configured_timeout <= 0
        ):
            raise ValueError(
                f"Invalid configured timeout for route '{intent}'."
            )

        timeout_s = route["timeout_s"]
        if (
            isinstance(timeout_s, bool)
            or not isinstance(timeout_s, Real)
            or timeout_s <= 0
        ):
            raise ValueError(
                f"Invalid timeout_s for route '{intent}'."
            )

        if timeout_s != configured_timeout:
            raise ValueError(
                f"Route timeout_s does not match setting "
                f"'{timeout_setting}' for '{intent}'."
            )

        if not isinstance(route["idempotent"], bool):
            raise ValueError(
                f"Invalid idempotent value for route '{intent}'."
            )

    return True


def get_route(intent):
    return ROUTES.get(intent)


def public_routes():
    """Expose routing information with effective timeouts."""
    validate_routing_config()

    return [
        {
            "intent": route["intent"],
            "service": route["service"],
            "path": route["path"],
            "timeout_s": getattr(
                settings, route["timeout_setting"]
            ),
            "idempotent": route["idempotent"],
        }
        for route in ROUTES.values()
    ]


validate_routing_config()
