
from rest_framework import serializers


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
        max_length=2000,
    )

    parameters = serializers.DictField(
        required=True,
    )

    intent_confidence = serializers.FloatField(
        required=True,
        min_value=0,
        max_value=1,
    )

    diagnosis_state = serializers.CharField(
        required=False,
        allow_blank=False,
        max_length=4096,
    )

    answer = serializers.CharField(
        required=False,
        allow_blank=False,
        max_length=2000,
    )

    def validate(self, attrs):
        intent = attrs["intent"]

        # diagnosis_state and answer are allowed only
        # for symptom_question.
        if intent != "symptom_question":
            if "diagnosis_state" in attrs:
                raise serializers.ValidationError({
                    "diagnosis_state":
                        "Allowed only for symptom_question."
                })

            if "answer" in attrs:
                raise serializers.ValidationError({
                    "answer":
                        "Allowed only for symptom_question."
                })

        # A continuation requires both fields.
        if intent == "symptom_question":
            has_state = "diagnosis_state" in attrs
            has_answer = "answer" in attrs

            if has_state != has_answer:
                raise serializers.ValidationError(
                    "diagnosis_state and answer must be provided together."
                )

        return attrs
