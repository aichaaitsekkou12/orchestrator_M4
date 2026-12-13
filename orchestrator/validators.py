
"""Validation des réponses conformes aux contrats M1 et M2."""

from orchestrator.errors import make_api_error


def invalid_response(request_id):
    raise make_api_error(
        "INVALID_SERVICE_RESPONSE",
        request_id=request_id,
    )


def validate_common_fields(data, request_id):
    if data.get("status") != "success":
        invalid_response(request_id)

    if not isinstance(data.get("request_id"), str):
        invalid_response(request_id)

    if request_id is not None and data["request_id"] != request_id:
        invalid_response(request_id)

    if not isinstance(data.get("data"), dict):
        invalid_response(request_id)

    return data["data"]


def validate_service_response(
    data,
    request_id=None,
    service=None,
    endpoint=None,
):
    if not isinstance(data, dict) or not data:
        invalid_response(request_id)

    if service == "M1" and endpoint == "/v1/appointments/requests":
        result = validate_common_fields(data, request_id)

        if result.get("outcome") not in {
            "confirmed",
            "needs_information",
            "slot_unavailable",
        }:
            invalid_response(request_id)

    elif service == "M2" and endpoint == "/v1/questions/general":
        result = validate_common_fields(data, request_id)

        if not isinstance(result.get("answer"), str):
            invalid_response(request_id)

        if not isinstance(result.get("sources"), list):
            invalid_response(request_id)

        if not isinstance(result.get("fallback"), bool):
            invalid_response(request_id)

        if not isinstance(result.get("disclaimer_required"), bool):
            invalid_response(request_id)

    elif service == "M2" and endpoint == "/v1/diagnosis/steps":
        result = validate_common_fields(data, request_id)

        state = result.get("state")

        if state not in {"in_progress", "final", "emergency"}:
            invalid_response(request_id)

        if not isinstance(result.get("hypotheses"), list):
            invalid_response(request_id)

        if not isinstance(result.get("probabilities_calibrated"), bool):
            invalid_response(request_id)

        questions_asked = result.get("questions_asked")
        if (
            isinstance(questions_asked, bool)
            or not isinstance(questions_asked, int)
        ):
            invalid_response(request_id)

        if result.get("disclaimer_required") is not True:
            invalid_response(request_id)

        if state == "in_progress":
            if not isinstance(result.get("diagnosis_state"), str):
                invalid_response(request_id)

            if not isinstance(result.get("next_question"), dict):
                invalid_response(request_id)

        elif state == "final":
            if not isinstance(result.get("stop_reason"), str):
                invalid_response(request_id)

        elif state == "emergency":
            if not isinstance(result.get("emergency_message"), str):
                invalid_response(request_id)

    else:
        invalid_response(request_id)

    return data
