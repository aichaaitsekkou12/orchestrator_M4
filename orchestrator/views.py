
"""Vues HTTP de l'orchestrateur."""

import time

import requests
from django.conf import settings
from django.http import JsonResponse
from rest_framework.views import APIView

from orchestrator.clients import call_service
from orchestrator.errors import ApiError, make_api_error
from orchestrator.normalizer import normalize_response
from orchestrator.routing import (
    ROUTING_TABLE_VERSION,
    get_route,
    public_routes,
)
from orchestrator.serializers import OrchestrationRequestSerializer


def get_request_id(request, payload=None):
    """Récupère le request_id sans journaliser le contenu métier."""
    if payload and payload.get("request_id"):
        return payload["request_id"]
    return request.headers.get("X-Request-ID", "unknown")


def api_error_response(error, request_id):
    """Retourne une réponse d'erreur normalisée."""
    body = {
        "status": "error",
        "request_id": error.request_id or request_id,
        "error": {
            "code": error.code,
            "message": error.message,
        },
    }

    if error.details:
        body["error"]["details"] = error.details

    response = JsonResponse(body, status=error.status_code)
    response["X-Request-ID"] = body["request_id"]
    return response


def is_authorized(request):
    """Vérifie le jeton interne X-Internal-Token."""
    expected_token = getattr(settings, "INTERNAL_TOKEN", "")
    supplied_token = request.headers.get("X-Internal-Token", "")
    return bool(expected_token) and supplied_token == expected_token


class OrchestrateView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        request_id = request.headers.get("X-Request-ID", "unknown")

        if not is_authorized(request):
            return api_error_response(
                make_api_error("UNAUTHORIZED", request_id=request_id),
                request_id,
            )

        start_time = time.monotonic()
        serializer = OrchestrationRequestSerializer(data=request.data)

        if not serializer.is_valid():
            return api_error_response(
                make_api_error(
                    "INVALID_REQUEST",
                    request_id=request_id,
                    details=serializer.errors,
                ),
                request_id,
            )

        payload = serializer.validated_data
        request_id = get_request_id(request, payload)
        intent = payload["intent"]
        route = get_route(intent)

        if route is None:
            return api_error_response(
                make_api_error(
                    "INTENT_NOT_ROUTABLE",
                    request_id=request_id,
                ),
                request_id,
            )

        service = route["service"]
        timeout = getattr(settings, route["timeout_setting"])

        downstream_payload = {
            "request_id": request_id,
            "message": payload["message"],
            "parameters": payload["parameters"],
        }

        if intent == "symptom_question":
            if "diagnosis_state" in payload:
                # Transmettre l'état sans le lire ni le modifier.
                downstream_payload["diagnosis_state"] = payload["diagnosis_state"]
                downstream_payload["answer"] = payload["answer"]
            else:
                downstream_payload["symptom"] = payload["message"]

        try:
            data = call_service(
                service=service,
                endpoint=route["endpoint"],
                payload=downstream_payload,
                request_id=request_id,
                timeout=timeout,
            )
        except ApiError as error:
            return api_error_response(error, request_id)
        except Exception:
            return api_error_response(
                make_api_error("INTERNAL_ERROR", request_id=request_id),
                request_id,
            )

        result = normalize_response(
            request_id=request_id,
            intent=intent,
            service=service,
            data=data,
            start_time=start_time,
        )

        response = JsonResponse(result, status=200)
        response["X-Request-ID"] = request_id
        return response


class RoutesView(APIView):
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        request_id = request.headers.get("X-Request-ID", "unknown")

        if not is_authorized(request):
            return api_error_response(
                make_api_error("UNAUTHORIZED", request_id=request_id),
                request_id,
            )

        return JsonResponse({
            "version": ROUTING_TABLE_VERSION,
            "routes": public_routes(),
        })


class HealthView(APIView):
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        services = {}

        health_checks = (
            (
                "m1",
                "M1_BASE_URL",
                "M1_INTERNAL_TOKEN",
                "/v1/appointments/requests",
            ),
            (
                "m2",
                "M2_BASE_URL",
                "M2_INTERNAL_TOKEN",
                "/v1/questions/general",
            ),
        )

        for service_name, url_setting, token_setting, endpoint in health_checks:
            base_url = getattr(settings, url_setting, "").rstrip("/")
            token = getattr(settings, token_setting, "")

            if not base_url or not token:
                services[service_name] = "unknown"
                continue

            payload = {
                "request_id": "health-check",
                "message": "Health check",
                "parameters": {},
            }

            try:
                response = requests.post(
                    f"{base_url}{endpoint}",
                    json=payload,
                    headers={
                        "Authorization": f"Bearer {token}",
                        "X-Request-ID": "health-check",
                    },
                    timeout=2,
                )

                services[service_name] = (
                    "up" if response.status_code < 500 else "down"
                )

            except requests.RequestException:
                services[service_name] = "down"

        status = (
            "ok"
            if all(value == "up" for value in services.values())
            else "degraded"
        )

        return JsonResponse({
            "status": status,
            "services": services,
            "routing_table_version": ROUTING_TABLE_VERSION,
        })
