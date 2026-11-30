from rest_framework.views import exception_handler
from rest_framework import status


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if response is None:
        return None

    request = context.get("request")
    request_id = getattr(
        request,
        "request_id",
        request.headers.get("X-Request-ID", "unknown") if request else "unknown",
    )

    if response.status_code == status.HTTP_400_BAD_REQUEST:
        code = "INVALID_REQUEST"
        message = "Invalid request"
    elif response.status_code in (
        status.HTTP_401_UNAUTHORIZED,
        status.HTTP_403_FORBIDDEN,
    ):
        code = "UNAUTHORIZED"
        message = "Unauthorized"
    else:
        code = "INTERNAL_ERROR"
        message = "Request could not be processed"

    response.data = {
        "status": "error",
        "request_id": request_id,
        "error": {
            "code": code,
            "message": message,
            "details": response.data,
        },
    }

    return response

