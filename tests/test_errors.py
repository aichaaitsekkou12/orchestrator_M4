import json
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIRequestFactory

from orchestrator.errors import make_api_error
from orchestrator.views import OrchestrateView, RoutesView


@override_settings(
    INTERNAL_TOKEN="dev-internal-token",
    M1_TIMEOUT_S=5,
    M2_DIAGNOSIS_TIMEOUT_S=10,
    M2_GENERAL_TIMEOUT_S=5,
)
class APIErrorTests(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()

    def post_orchestrate(self, payload, token="dev-internal-token"):
        request = self.factory.post(
            "/v1/orchestrate",
            payload,
            format="json",
            HTTP_X_INTERNAL_TOKEN=token,
            HTTP_X_REQUEST_ID="error-test-001",
        )
        return OrchestrateView.as_view()(request)

    def test_missing_token_returns_401(self):
        response = self.post_orchestrate({
            "request_id": "error-001",
            "intent": "general_question",
            "message": "Test",
            "parameters": {},
            "intent_confidence": 0.9,
        }, token="")

        self.assertEqual(response.status_code, 401)
        body = json.loads(response.content)
        self.assertEqual(body["error"]["code"], "UNAUTHORIZED")

    def test_unknown_intent_returns_422(self):
        response = self.post_orchestrate({
            "request_id": "error-002",
            "intent": "unknown",
            "message": "Test",
            "parameters": {},
            "intent_confidence": 0.9,
        })

        self.assertEqual(response.status_code, 422)
        body = json.loads(response.content)
        self.assertEqual(body["error"]["code"], "INTENT_NOT_ROUTABLE")

    def test_invalid_request_returns_400(self):
        response = self.post_orchestrate({
            "request_id": "error-003",
            "intent": "general_question",
            "parameters": {},
            "intent_confidence": 0.9,
        })

        self.assertEqual(response.status_code, 400)
        body = json.loads(response.content)
        self.assertEqual(body["error"]["code"], "INVALID_REQUEST")

    @patch("orchestrator.views.call_service")
    def test_downstream_api_error_is_normalized(self, mock_call):
        mock_call.side_effect = make_api_error(
            "SERVICE_TIMEOUT",
            request_id="error-004",
        )

        response = self.post_orchestrate({
            "request_id": "error-004",
            "intent": "general_question",
            "message": "Test",
            "parameters": {},
            "intent_confidence": 0.9,
        })

        self.assertEqual(response.status_code, 504)
        body = json.loads(response.content)
        self.assertEqual(body["error"]["code"], "SERVICE_TIMEOUT")
        self.assertNotIn("data", body)

    def test_routes_endpoint_requires_authentication(self):
        request = self.factory.get("/v1/routes")
        response = RoutesView.as_view()(request)

        self.assertEqual(response.status_code, 401)
        body = json.loads(response.content)
        self.assertEqual(body["error"]["code"], "UNAUTHORIZED")
