
from django.test import SimpleTestCase
from orchestrator.serializers import OrchestrationRequestSerializer


class OrchestrationRequestSerializerTests(SimpleTestCase):

    def setUp(self):
        self.valid_data = {
            "request_id": "req-test-001",
            "intent": "general_question",
            "message": "What is a healthy diet?",
        }

    def test_valid_request(self):
        serializer = OrchestrationRequestSerializer(data=self.valid_data)
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_optional_fields_default_values(self):
        serializer = OrchestrationRequestSerializer(data=self.valid_data)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["parameters"], {})
        self.assertNotIn("intent_confidence", serializer.validated_data)

    def test_missing_request_id(self):
        data = self.valid_data.copy()
        del data["request_id"]

        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("request_id", serializer.errors)

    def test_unconfigured_intent_is_accepted_by_serializer(self):
        data = {**self.valid_data, "intent": "invalid_intent"}
        serializer = OrchestrationRequestSerializer(data=data)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(
            serializer.validated_data["intent"],
            "invalid_intent",
        )

    def test_blank_intent_is_rejected(self):
        data = {**self.valid_data, "intent": ""}
        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("intent", serializer.errors)

    def test_blank_message(self):
        data = {**self.valid_data, "message": "   "}
        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("message", serializer.errors)

    def test_message_too_long(self):
        data = {**self.valid_data, "message": "a" * 2001}
        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("message", serializer.errors)

    def test_confidence_below_zero(self):
        data = {**self.valid_data, "intent_confidence": -0.1}
        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("intent_confidence", serializer.errors)

    def test_confidence_above_one(self):
        data = {**self.valid_data, "intent_confidence": 1.1}
        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("intent_confidence", serializer.errors)

    def test_parameters_must_be_dictionary(self):
        data = {**self.valid_data, "parameters": []}
        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("parameters", serializer.errors)

    def test_answer_must_be_dictionary(self):
        data = {
            **self.valid_data,
            "intent": "symptom_question",
            "diagnosis_state": "STATE-001",
            "answer": "yes",
        }
        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("answer", serializer.errors)

    def test_continuation_requires_both_fields(self):
        data = {
            **self.valid_data,
            "intent": "symptom_question",
            "diagnosis_state": "STATE-001",
        }
        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())

    def test_answer_requires_question_id_and_value(self):
        data = {
            **self.valid_data,
            "intent": "symptom_question",
            "diagnosis_state": "STATE-001",
            "answer": {"question_id": "Q1"},
        }
        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("answer", serializer.errors)

    def test_answer_requires_non_empty_question_id(self):
        data = {
            **self.valid_data,
            "intent": "symptom_question",
            "diagnosis_state": "STATE-001",
            "answer": {"question_id": " ", "value": "yes"},
        }
        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("answer", serializer.errors)

    def test_valid_continuation_preserves_answer(self):
        answer = {"question_id": "Q1", "value": True}
        data = {
            **self.valid_data,
            "intent": "symptom_question",
            "diagnosis_state": "STATE-001",
            "answer": answer,
        }
        serializer = OrchestrationRequestSerializer(data=data)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["answer"], answer)

    def test_diagnosis_fields_not_allowed_for_other_intents(self):
        data = {
            **self.valid_data,
            "diagnosis_state": "STATE-001",
            "answer": {"question_id": "Q1", "value": "yes"},
        }
        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())

    def test_unknown_is_accepted_by_serializer(self):
        data = {**self.valid_data, "intent": "unknown"}
        serializer = OrchestrationRequestSerializer(data=data)

        self.assertTrue(serializer.is_valid(), serializer.errors)
