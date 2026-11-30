"""Request context and safe technical logging middleware."""

import json
import logging
import time
import uuid

logger = logging.getLogger("m4")


class RequestContextMiddleware:
    """Attach a request ID and log technical metadata only."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = request.headers.get("X-Request-ID", "").strip()

        if not request_id:
            try:
                payload = json.loads(request.body or b"{}")
                if isinstance(payload, dict):
                    candidate = payload.get("request_id")
                    if isinstance(candidate, str):
                        request_id = candidate.strip()
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass

        if not request_id:
            request_id = str(uuid.uuid4())

        request.request_id = request_id
        request.META["HTTP_X_REQUEST_ID"] = request_id
        request._m4_start_time = time.monotonic()

        response = self.get_response(request)

        duration_ms = round(
            (time.monotonic() - request._m4_start_time) * 1000
        )

        response["X-Request-ID"] = request_id

        logger.info(json.dumps({
            "event": "http_request",
            "request_id": request_id,
            "method": request.method,
            "path": request.path,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
        }, ensure_ascii=False))

        return response

