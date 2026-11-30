
import json
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIRequestFactory

from orchestrator.routing import get_route
from orchestrator.views import OrchestrateView


class RoutingTests(SimpleTestCase):

    def test_appointment_routes_to_m1(self):
        route = get_route("appointment")
        self.assertEqual(route["service"], "M1")
        self.assertEqual(
            route["endpoint"],
            "/v1/appointments/requests",
        )

    def test_symptom_question_routes_to_m2_diagnosis(self):
        route = get_route("symptom_question")
        self.assertEqual(route["service"], "M2")
        self.assertEqual(
            route["endpoint"],
            "/v1/diagnosis/steps",
        )

    def test_general_question_routes_to_m2_general(self):
        route = get_route("general_question")
        self.assertEqual(route["service"], "M2")
        self.assertEqual(
            route["endpoint"],
            "/v1/questions/general",
        )

    def test_unknown_has_no_configured_route(self):
        self.assertIsNone(get_route("unknown"))

    def test_unsupported_intent_has_no_route(self):
        self.assertIsNone(get_route("something_else"))


@override_settings(
    INTERNAL_TOKEN="dev-internal-token",
    M1_TIMEOUT_S=5,
    M2_DIAGNOSIS_TIMEOUT_S=10,
    M2_GENERAL_TIMEOUT_S=5,
)
class RoutingDispatchTests(SimpleTestCase):

    def setUp(self):
        self.factory = APIRequestFactory()
        self.view = OrchestrateView.as_view()

    def send_request(self, intent, message="Test message"):
        payload = {
            "request_id": "routing-test-001",
            "intent": intent,
            "message": message,
            "parameters": {},
            "intent_confidence": 0.95,
        }

        request = self.factory.post(
            "/v1/orchestrate",
            payload,
            format="json",
            HTTP_X_INTERNAL_TOKEN="dev-internal-token",
            HTTP_X_REQUEST_ID="routing-test-001",
        )

        return self.view(request)

    @patch("orchestrator.views.call_service")
    def test_appointment_dispatches_to_m1(self, mock_call):
        mock_call.return_value = {
            "status": "pending",
            "message": "Demande reçue",
        }

        response = self.send_request("appointment")

        self.assertEqual(response.status_code, 200)
        mock_call.assert_called_once()

        kwargs = mock_call.call_args.kwargs
        self.assertEqual(
            kwargs["request_id"],
            "routing-test-001",
        )
        self.assertEqual(
            kwargs["payload"]["request_id"],
            "routing-test-001",
        )
        self.assertEqual(kwargs["service"], "M1")
        self.assertEqual(
            kwargs["endpoint"],
            "/v1/appointments/requests",
        )

    @patch("orchestrator.views.call_service")
    def test_symptom_question_dispatches_to_m2(self, mock_call):
        mock_call.return_value = {
            "state": "in_progress",
            "diagnosis_state": "STATE-001",
            "answer": "Depuis quand ?",
        }

        response = self.send_request(
            "symptom_question",
            "J'ai mal à la tête",
        )

        self.assertEqual(response.status_code, 200)
        mock_call.assert_called_once()

        kwargs = mock_call.call_args.kwargs
        self.assertEqual(kwargs["service"], "M2")
        self.assertEqual(
            kwargs["endpoint"],
            "/v1/diagnosis/steps",
        )
        self.assertEqual(
            kwargs["payload"]["symptom"],
            "J'ai mal à la tête",
        )

    @patch("orchestrator.views.call_service")
    def test_general_question_dispatches_to_m2(self, mock_call):
        mock_call.return_value = {
            "answer": "Réponse générale",
            "source": "simulator",
        }

        response = self.send_request("general_question")

        self.assertEqual(response.status_code, 200)
        mock_call.assert_called_once()

        kwargs = mock_call.call_args.kwargs
        self.assertEqual(kwargs["service"], "M2")
        self.assertEqual(
            kwargs["endpoint"],
            "/v1/questions/general",
        )

    @patch("orchestrator.views.call_service")
    def test_unknown_does_not_call_any_service(self, mock_call):
        response = self.send_request("unknown")

        self.assertEqual(response.status_code, 422)
        mock_call.assert_not_called()

        body = json.loads(response.content)
        self.assertEqual(
            body["error"]["code"],
            "INTENT_NOT_ROUTABLE",
        )
