
from django.test import SimpleTestCase

from orchestrator.errors import ApiError
from orchestrator.validators import validate_service_response


class ServiceResponseConformityTests(SimpleTestCase):
    def assert_invalid(self, data, service, endpoint):
        with self.assertRaises(ApiError) as context:
            validate_service_response(
                data,
                request_id="conformity-test-001",
                service=service,
                endpoint=endpoint,
            )

        self.assertEqual(context.exception.code, "INVALID_SERVICE_RESPONSE")
        self.assertEqual(context.exception.status_code, 502)

    def test_valid_appointment_response(self):
        data = {
            "status": "success",
            "request_id": "test-001",
            "data": {"outcome": "confirmed"},
        }
        result = validate_service_response(
            data, "test-001", "M1", "/v1/appointments/requests"
        )
        self.assertEqual(result, data)

    def test_invalid_appointment_response_is_rejected(self):
        self.assert_invalid(
            {"status": "pending"},
            "M1",
            "/v1/appointments/requests",
        )

    def test_valid_general_question_response(self):
        data = {
            "status": "success",
            "request_id": "test-002",
            "data": {
                "answer": "Réponse simulée",
                "sources": [],
                "fallback": False,
                "disclaimer_required": True,
            },
        }
        result = validate_service_response(
            data, "test-002", "M2", "/v1/questions/general"
        )
        self.assertEqual(result, data)

    def test_general_question_missing_source_is_rejected(self):
        self.assert_invalid(
            {
                "status": "success",
                "request_id": "conformity-test-001",
                "data": {
                    "answer": "Réponse simulée",
                    "fallback": False,
                    "disclaimer_required": True,
                },
            },
            "M2",
            "/v1/questions/general",
        )

    def test_valid_diagnosis_response(self):
        data = {
            "status": "success",
            "request_id": "test-003",
            "data": {
                "state": "in_progress",
                "diagnosis_state": "STATE-001",
                "next_question": {"text": "Depuis quand ?"},
                "hypotheses": [],
                "probabilities_calibrated": False,
                "questions_asked": 1,
                "disclaimer_required": True,
            },
        }
        result = validate_service_response(
            data, "test-003", "M2", "/v1/diagnosis/steps"
        )
        self.assertEqual(result, data)

    def test_invalid_diagnosis_state_is_rejected(self):
        self.assert_invalid(
            {
                "status": "success",
                "request_id": "conformity-test-001",
                "data": {"state": "unexpected"},
            },
            "M2",
            "/v1/diagnosis/steps",
        )

    def test_empty_response_is_rejected(self):
        self.assert_invalid({}, "M2", "/v1/questions/general")

    def test_non_dictionary_response_is_rejected(self):
        self.assert_invalid(
            ["unexpected"], "M2", "/v1/questions/general"
        )
