
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)

    request = context.get("request")
    request_id = getattr(
        request,
        "request_id",
        request.headers.get("X-Request-ID", "unknown") if request else "unknown",
    )

    if response is None:
        response_status = status.HTTP_500_INTERNAL_SERVER_ERROR
        code = "INTERNAL_ERROR"
        message = "Internal server error"
        details = {"reason": "Request could not be processed"}

        return Response(
            {
                "status": "error",
                "request_id": request_id,
                "error": {
                    "code": code,
                    "message": message,
                    "retryable": False,
                    "details": details,
                },
            },
            status=response_status,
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

    details = response.data
    if not isinstance(details, dict):
        details = {"reason": "Request could not be processed"}

    response.data = {
        "status": "error",
        "request_id": request_id,
        "error": {
            "code": code,
            "message": message,
            "retryable": False,
            "details": details,
        },
    }

    return response
