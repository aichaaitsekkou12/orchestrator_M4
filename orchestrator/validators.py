
"""Validation des réponses des simulateurs M1 et M2."""

from orchestrator.errors import make_api_error


def invalid_response(request_id):
    raise make_api_error(
        "INVALID_SERVICE_RESPONSE",
        request_id=request_id,
    )


def validate_service_response(
    data,
    request_id=None,
    service=None,
    endpoint=None,
):
    if not isinstance(data, dict) or not data:
        invalid_response(request_id)

    if service == "M1" and endpoint == "/v1/images/requests":
        # M1 image response schema must be confirmed from its contract.
        # Until then, preserve any non-empty JSON object unchanged.
        pass

    elif service == "M1":
        if not isinstance(data.get("status"), str):
            invalid_response(request_id)
        if not isinstance(data.get("message"), str):
            invalid_response(request_id)

    elif service == "M2" and endpoint == "/v1/questions/general":
        if not isinstance(data.get("answer"), str):
            invalid_response(request_id)
        if not isinstance(data.get("source"), str):
            invalid_response(request_id)

    elif service == "M2" and endpoint == "/v1/diagnosis/steps":
        if data.get("state") not in {"in_progress", "final", "emergency"}:
            invalid_response(request_id)
        if not isinstance(data.get("diagnosis_state"), str):
            invalid_response(request_id)
        if not isinstance(data.get("answer"), str):
            invalid_response(request_id)

    else:
        invalid_response(request_id)

    return data
