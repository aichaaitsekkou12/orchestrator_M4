
from django.test import SimpleTestCase
from orchestrator.serializers import OrchestrationRequestSerializer


class OrchestrationRequestSerializerTests(SimpleTestCase):

    def setUp(self):
        self.valid_data = {
            "request_id": "req-test-001",
            "intent": "general_question",
            "message": "What is a healthy diet?",
            "parameters": {},
            "intent_confidence": 0.95,
        }

    def test_valid_request(self):
        serializer = OrchestrationRequestSerializer(
            data=self.valid_data
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_missing_request_id(self):
        data = self.valid_data.copy()
        del data["request_id"]

        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("request_id", serializer.errors)

    def test_invalid_intent(self):
        data = {
            **self.valid_data,
            "intent": "invalid_intent",
        }

        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("intent", serializer.errors)

    def test_blank_message(self):
        data = {**self.valid_data, "message": "   "}

        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("message", serializer.errors)

    def test_message_too_long(self):
        data = {
            **self.valid_data,
            "message": "a" * 2001,
        }

        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("message", serializer.errors)

    def test_confidence_below_zero(self):
        data = {
            **self.valid_data,
            "intent_confidence": -0.1,
        }

        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("intent_confidence", serializer.errors)

    def test_confidence_above_one(self):
        data = {
            **self.valid_data,
            "intent_confidence": 1.1,
        }

        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("intent_confidence", serializer.errors)

    def test_parameters_must_be_dictionary(self):
        data = {
            **self.valid_data,
            "parameters": [],
        }

        serializer = OrchestrationRequestSerializer(data=data)

        self.assertFalse(serializer.is_valid())
        self.assertIn("parameters", serializer.errors)

    def test_unknown_is_accepted_by_serializer(self):
        # The final behavior of "unknown" depends on team decision DV-05.
        data = {**self.valid_data, "intent": "unknown"}

        serializer = OrchestrationRequestSerializer(data=data)

        self.assertTrue(serializer.is_valid(), serializer.errors)
