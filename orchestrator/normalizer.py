
"""Construction de la réponse normalisée."""

import time


def normalize_response(request_id, intent, service, data, start_time):
    if intent == "appointment":
        response_type = "appointment"
    elif intent == "image_generation":
        response_type = "image"
    elif isinstance(data, dict) and data.get("state") == "in_progress":
        response_type = "question"
    elif (
        isinstance(data, dict)
        and data.get("state") in {"final", "emergency"}
    ):
        response_type = "diagnosis"
    else:
        response_type = "answer"

    service_names = {
        "M1": "medical-appointment-image-service",
        "M2": "medical-knowledge-service",
    }

    return {
        "status": "success",
        "request_id": request_id,
        "intent": intent,
        "service": service_names.get(service, service),
        "type": response_type,
        "data": data,
        "duration_ms": round((time.monotonic() - start_time) * 1000),
    }
