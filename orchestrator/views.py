
"""Vues HTTP de l'orchestrateur."""

import json
import logging
import socket
import time
from urllib.parse import urlsplit

from django.conf import settings
from django.http import JsonResponse
from rest_framework.views import APIView

from orchestrator.clients import call_service
from orchestrator.errors import ApiError, make_api_error
from orchestrator.normalizer import normalize_response
from orchestrator.permissions import InternalTokenPermission
from orchestrator.routing import (
    ROUTING_TABLE_VERSION,
    get_route,
    public_routes,
)
from orchestrator.serializers import OrchestrationRequestSerializer


logger = logging.getLogger("m4")


def get_request_id(request, payload=None):
    """Priorité au header X-Request-ID, puis au body."""
    header_request_id = request.headers.get("X-Request-ID", "").strip()

    if header_request_id:
        return header_request_id

    if payload and payload.get("request_id"):
        return payload["request_id"]

    return "unknown"


def api_error_response(error, request_id):
    """Retourne une réponse d'erreur normalisée."""
    body = {
        "status": "error",
        "request_id": error.request_id or request_id,
        "error": {
            "code": error.code,
            "message": error.message,
            "retryable": error.retryable,
            "details": error.details,
        },
    }

    response = JsonResponse(body, status=error.status_code)
    response["X-Request-ID"] = body["request_id"]
    return response


def log_orchestration(
    request_id,
    intent,
    service,
    route,
    duration_ms,
    status_code,
):
    """Journalise uniquement les métadonnées techniques."""
    logger.info(json.dumps({
        "event": "orchestration",
        "request_id": request_id,
        "intent": intent,
        "service": service,
        "route": route,
        "routing_table_version": ROUTING_TABLE_VERSION,
        "duration_ms": duration_ms,
        "status_code": status_code,
    }, ensure_ascii=False))


def build_downstream_payload(intent, payload, request_id):
    """Construit la requête selon le contrat du service destinataire."""

    if intent == "appointment":
        return {
            "request_id": request_id,
            "message": payload["message"],
            "parameters": payload["parameters"],
        }

    if intent == "symptom_question":
        if payload.get("diagnosis_state") is not None:
            return {
                "request_id": request_id,
                "diagnosis_state": payload["diagnosis_state"],
                "answer": payload["answer"],
            }

        return {
            "request_id": request_id,
            "symptom": payload["message"],
        }

    if intent == "general_question":
        return {
            "request_id": request_id,
            "question": payload["message"],
        }

    raise ValueError("Unsupported orchestration intent")


class OrchestrateView(APIView):
    authentication_classes = []
    permission_classes = [InternalTokenPermission]

    def post(self, request):
        request_payload = (
            request.data if isinstance(request.data, dict) else None
        )

        request_id = get_request_id(request, request_payload)

        header_request_id = request.headers.get(
            "X-Request-ID", ""
        ).strip()

        body_request_id = (
            request_payload.get("request_id")
            if request_payload else None
        )

        if (
            header_request_id
            and body_request_id
            and header_request_id != body_request_id
        ):
            return api_error_response(
                make_api_error(
                    "INVALID_REQUEST",
                    request_id=header_request_id,
                ),
                header_request_id,
            )

        start_time = time.monotonic()

        serializer = OrchestrationRequestSerializer(
            data=request.data
        )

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

        try:
            downstream_payload = build_downstream_payload(
                intent=intent,
                payload=payload,
                request_id=request_id,
            )
        except (KeyError, ValueError):
            return api_error_response(
                make_api_error(
                    "INVALID_REQUEST",
                    request_id=request_id,
                ),
                request_id,
            )

        service_start = time.monotonic()

        try:
            data = call_service(
                service=service,
                endpoint=route["endpoint"],
                payload=downstream_payload,
                request_id=request_id,
                timeout=timeout,
                idempotent=route["idempotent"],
            )

        except ApiError as error:
            service_duration_ms = round(
                (time.monotonic() - service_start) * 1000
            )

            log_orchestration(
                request_id=request_id,
                intent=intent,
                service=service,
                route=route["endpoint"],
                duration_ms=service_duration_ms,
                status_code=error.status_code,
            )

            return api_error_response(error, request_id)

        except Exception:
            service_duration_ms = round(
                (time.monotonic() - service_start) * 1000
            )

            log_orchestration(
                request_id=request_id,
                intent=intent,
                service=service,
                route=route["endpoint"],
                duration_ms=service_duration_ms,
                status_code=500,
            )

            return api_error_response(
                make_api_error(
                    "INTERNAL_ERROR",
                    request_id=request_id,
                ),
                request_id,
            )

        service_duration_ms = round(
            (time.monotonic() - service_start) * 1000
        )

        log_orchestration(
            request_id=request_id,
            intent=intent,
            service=service,
            route=route["endpoint"],
            duration_ms=service_duration_ms,
            status_code=200,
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
    permission_classes = [InternalTokenPermission]

    def get(self, request):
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
            ("m1", settings.M1_BASE_URL),
            ("m2", settings.M2_BASE_URL),
        )

        for service_name, base_url in health_checks:
            if not base_url:
                services[service_name] = "unknown"
                continue

            try:
                parsed_url = urlsplit(base_url)

                if (
                    parsed_url.scheme not in {"http", "https"}
                    or not parsed_url.hostname
                ):
                    services[service_name] = "unknown"
                    continue

                port = parsed_url.port

                if port is None:
                    port = (
                        443
                        if parsed_url.scheme == "https"
                        else 80
                    )

                with socket.create_connection(
                    (parsed_url.hostname, port),
                    timeout=2,
                ):
                    services[service_name] = "up"

            except ValueError:
                services[service_name] = "unknown"

            except OSError:
                services[service_name] = "down"

        status = (
            "ok"
            if all(
                value == "up"
                for value in services.values()
            )
            else "degraded"
        )

        return JsonResponse({
            "status": status,
            "services": services,
            "routing_table_version": ROUTING_TABLE_VERSION,
        })
