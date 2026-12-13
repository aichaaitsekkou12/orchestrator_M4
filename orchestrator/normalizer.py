
"""Construction de la réponse normalisée."""

import time


def normalize_response(request_id, intent, service, data, start_time):
    response_type = "answer"

    if intent == "appointment":
        response_type = "appointment"

    elif intent == "symptom_question":
        diagnosis_data = (
            data.get("data", {})
            if isinstance(data, dict)
            else {}
        )

        diagnosis_state = (
            diagnosis_data.get("state")
            if isinstance(diagnosis_data, dict)
            else None
        )

        if diagnosis_state == "in_progress":
            response_type = "question"
        elif diagnosis_state in {"final", "emergency"}:
            response_type = "diagnosis"

    service_names = {
        "M1": "medical-appointment-service",
        "M2": "medical-knowledge-service",
    }

    return {
        "status": "success",
        "request_id": request_id,
        "intent": intent,
        "service": service_names.get(service, service),
        "type": response_type,
        "data": data,
        "duration_ms": round(
            (time.monotonic() - start_time) * 1000
        ),
    }
