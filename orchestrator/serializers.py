from rest_framework import serializers

from django.conf import settings
class OrchestrationRequestSerializer(serializers.Serializer):
    """Validate incoming orchestration requests."""

    request_id = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=255,
    )

    intent = serializers.ChoiceField(
        choices=[
            "appointment",
            "symptom_question",
            "general_question",
            "unknown",
        ],
        required=True,
    )

    message = serializers.CharField(
        required=True,
        allow_blank=False,
        trim_whitespace=True,
        max_length=settings.MAX_MESSAGE_CHARS,
    )

    parameters = serializers.DictField(
        required=False,
        default=dict,
    )

    intent_confidence = serializers.FloatField(
        required=False,
        min_value=0,
        max_value=1,
    )

    diagnosis_state = serializers.CharField(
        required=False,
        allow_blank=False,
        max_length=settings.MAX_STATE_CHARS,
    )

    answer = serializers.DictField(
        required=False,
    )

    def validate(self, attrs):
        intent = attrs["intent"]

        if intent != "symptom_question":
            if "diagnosis_state" in attrs or "answer" in attrs:
                raise serializers.ValidationError(
                    "diagnosis_state and answer are allowed only "
                    "for symptom_question."
                )

        if intent == "symptom_question":
            has_state = "diagnosis_state" in attrs
            has_answer = "answer" in attrs

            if has_state != has_answer:
                raise serializers.ValidationError(
                    "diagnosis_state and answer must be provided together."
                )

            if has_answer:
                answer = attrs["answer"]

                if "question_id" not in answer or "value" not in answer:
                    raise serializers.ValidationError({
                        "answer": (
                            "answer must contain question_id and value."
                        )
                    })

                if (
                    not isinstance(answer["question_id"], str)
                    or not answer["question_id"].strip()
                ):
                    raise serializers.ValidationError({
                        "answer": {
                            "question_id": "A non-empty string is required."
                        }
                    })

        return attrs