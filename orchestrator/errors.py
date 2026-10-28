
"""Erreurs API normalisées pour l'orchestrateur."""


class ApiError(Exception):
    def __init__(
        self,
        code,
        message,
        status_code,
        request_id=None,
        details=None,
    ):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.request_id = request_id
        self.details = details


ERROR_CATALOG = {
    "INVALID_REQUEST": (400, "Invalid request"),
    "UNAUTHORIZED": (401, "Unauthorized"),
    "INVALID_SERVICE_RESPONSE": (
        502,
        "Invalid response from service",
    ),
    "SERVICE_UNAVAILABLE": (503, "Service unavailable"),
    "SERVICE_TIMEOUT": (504, "Service timeout"),
    "INTERNAL_ERROR": (500, "Internal server error"),
    "CONFLICT": (409, "Conflict"),
    "INTENT_NOT_ROUTABLE": (422, "Intent is not routable"),
}


def make_api_error(code, request_id=None, details=None):
    status_code, message = ERROR_CATALOG.get(
        code,
        ERROR_CATALOG["INTERNAL_ERROR"],
    )

    return ApiError(
        code=code if code in ERROR_CATALOG else "INTERNAL_ERROR",
        message=message,
        status_code=status_code,
        request_id=request_id,
        details=details,
    )
