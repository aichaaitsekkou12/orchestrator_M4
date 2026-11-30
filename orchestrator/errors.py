class ApiError(Exception):
    def __init__(
        self,
        code,
        message,
        status_code,
        request_id=None,
        details=None,
        retryable=False,
    ):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.request_id = request_id
        self.details = details
        self.retryable = retryable


ERROR_CATALOG = {
    "INVALID_REQUEST": (400, "Invalid request", False),
    "UNAUTHORIZED": (401, "Unauthorized", False),
    "INVALID_SERVICE_RESPONSE": (
        502, "Invalid response from service", False
    ),
    "SERVICE_UNAVAILABLE": (503, "Service unavailable", False),
    "SERVICE_TIMEOUT": (504, "Service timeout", False),
    "INTERNAL_ERROR": (500, "Internal server error", False),
    "BUSINESS_ERROR": (409, "Conflict", False),
    "INTENT_NOT_ROUTABLE": (422, "Intent is not routable", False),
}


def make_api_error(
    code,
    request_id=None,
    details=None,
    retryable=None,
):
    status_code, message, default_retryable = ERROR_CATALOG.get(
        code,
        ERROR_CATALOG["INTERNAL_ERROR"],
    )

    if code not in ERROR_CATALOG:
        code = "INTERNAL_ERROR"

    return ApiError(
        code=code,
        message=message,
        status_code=status_code,
        request_id=request_id,
        details=details,
        retryable=(
            default_retryable if retryable is None else retryable
        ),
    )
