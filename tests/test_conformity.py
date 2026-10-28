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
            "status": "pending",
            "message": "Demande reçue",
        }
        result = validate_service_response(
            data,
            request_id="test-001",
            service="M1",
            endpoint="/v1/appointments/requests",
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
            "answer": "Réponse simulée",
            "source": "simulator",
        }
        result = validate_service_response(
            data,
            request_id="test-002",
            service="M2",
            endpoint="/v1/questions/general",
        )
        self.assertEqual(result, data)

    def test_general_question_missing_source_is_rejected(self):
        self.assert_invalid(
            {"answer": "Réponse simulée"},
            "M2",
            "/v1/questions/general",
        )

    def test_valid_diagnosis_response(self):
        data = {
            "state": "in_progress",
            "diagnosis_state": "STATE-001",
            "answer": "Depuis quand ?",
        }
        result = validate_service_response(
            data,
            request_id="test-003",
            service="M2",
            endpoint="/v1/diagnosis/steps",
        )
        self.assertEqual(result, data)

    def test_invalid_diagnosis_state_is_rejected(self):
        self.assert_invalid(
            {
                "state": "unexpected",
                "diagnosis_state": "STATE-001",
                "answer": "Question",
            },
            "M2",
            "/v1/diagnosis/steps",
        )

    def test_empty_response_is_rejected(self):
        self.assert_invalid(
            {},
            "M2",
            "/v1/questions/general",
        )

    def test_non_dictionary_response_is_rejected(self):
        self.assert_invalid(
            ["unexpected"],
            "M2",
            "/v1/questions/general",
        )
