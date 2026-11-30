
from unittest.mock import Mock, patch

import requests
from django.test import SimpleTestCase, override_settings

from orchestrator.clients import call_service
from orchestrator.errors import ApiError


@override_settings(
    M1_BASE_URL="http://m1:8001",
    M1_INTERNAL_TOKEN="m1-token",
    M2_BASE_URL="http://m2:8002",
    M2_INTERNAL_TOKEN="m2-token",
)
class ResilienceTests(SimpleTestCase):

    def response(self, status_code, data=None):
        response = Mock()
        response.status_code = status_code
        response.json.return_value = data if data is not None else {}
        return response

    def general_question_response(self):
        return self.response(200, {
            "answer": "Test answer",
            "source": "simulator",
        })

    def call_m2(self, request_id, idempotent=True):
        return call_service(
            service="M2",
            endpoint="/v1/questions/general",
            payload={"message": "Test"},
            request_id=request_id,
            timeout=20,
            idempotent=idempotent,
        )

    def call_m1(self, request_id, idempotent=False):
        return call_service(
            service="M1",
            endpoint="/v1/appointments/requests",
            payload={"message": "Test"},
            request_id=request_id,
            timeout=5,
            idempotent=idempotent,
        )

    # Timeout and retry

    @patch("orchestrator.clients.requests.post")
    def test_non_idempotent_m1_does_not_retry_timeout(self, mock_post):
        mock_post.side_effect = requests.Timeout()

        with self.assertRaises(ApiError) as context:
            self.call_m1("resilience-001")

        self.assertEqual(context.exception.code, "SERVICE_TIMEOUT")
        self.assertFalse(context.exception.retryable)
        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_idempotent_m2_retries_timeout_once(self, mock_post):
        mock_post.side_effect = [
            requests.Timeout(),
            self.general_question_response(),
        ]

        result = self.call_m2("resilience-002")

        self.assertEqual(result["answer"], "Test answer")
        self.assertEqual(mock_post.call_count, 2)

    @patch("orchestrator.clients.requests.post")
    def test_idempotent_m2_retries_server_error_once(self, mock_post):
        mock_post.side_effect = [
            self.response(503),
            self.general_question_response(),
        ]

        result = self.call_m2("resilience-003")

        self.assertEqual(result["answer"], "Test answer")
        self.assertEqual(mock_post.call_count, 2)

    @patch("orchestrator.clients.requests.post")
    def test_exhausted_idempotent_timeout_is_retryable(self, mock_post):
        mock_post.side_effect = requests.Timeout()

        with self.assertRaises(ApiError) as context:
            self.call_m2("resilience-004")

        self.assertEqual(context.exception.code, "SERVICE_TIMEOUT")
        self.assertTrue(context.exception.retryable)
        self.assertEqual(mock_post.call_count, 2)

    @patch("orchestrator.clients.requests.post")
    def test_non_idempotent_m1_does_not_retry_server_error(self, mock_post):
        mock_post.return_value = self.response(500)

        with self.assertRaises(ApiError):
            self.call_m1("resilience-005")

        self.assertEqual(mock_post.call_count, 1)

    # HTTP errors

    @patch("orchestrator.clients.requests.post")
    def test_downstream_400_returns_invalid_request(self, mock_post):
        mock_post.return_value = self.response(400)

        with self.assertRaises(ApiError) as context:
            self.call_m2("resilience-006")

        self.assertEqual(context.exception.code, "INVALID_REQUEST")
        self.assertEqual(context.exception.status_code, 400)
        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_downstream_409_returns_conflict(self, mock_post):
        mock_post.return_value = self.response(409)

        with self.assertRaises(ApiError) as context:
            self.call_m1("resilience-007")

        self.assertEqual(context.exception.code, "BUSINESS_ERROR")
        self.assertEqual(context.exception.status_code, 409)
        self.assertEqual(mock_post.call_count, 1)

    # Invalid downstream responses

    @patch("orchestrator.clients.requests.post")
    def test_invalid_json_returns_502(self, mock_post):
        response = self.response(200)
        response.json.side_effect = ValueError("Invalid JSON")
        mock_post.return_value = response

        with self.assertRaises(ApiError) as context:
            self.call_m2("resilience-008")

        self.assertEqual(
            context.exception.code,
            "INVALID_SERVICE_RESPONSE",
        )
        self.assertEqual(context.exception.status_code, 502)
        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_invalid_general_question_response_returns_502(self, mock_post):
        mock_post.return_value = self.response(200, {
            "answer": "Missing source field",
        })

        with self.assertRaises(ApiError) as context:
            self.call_m2("resilience-009")

        self.assertEqual(
            context.exception.code,
            "INVALID_SERVICE_RESPONSE",
        )
        self.assertEqual(context.exception.status_code, 502)
        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_empty_response_returns_502(self, mock_post):
        mock_post.return_value = self.response(200, {})

        with self.assertRaises(ApiError) as context:
            self.call_m2("resilience-010")

        self.assertEqual(
            context.exception.code,
            "INVALID_SERVICE_RESPONSE",
        )
        self.assertEqual(context.exception.status_code, 502)
        self.assertEqual(mock_post.call_count, 1)

    # Connection errors

    @patch("orchestrator.clients.requests.post")
    def test_m1_connection_error_is_not_retried(self, mock_post):
        mock_post.side_effect = requests.ConnectionError()

        with self.assertRaises(ApiError) as context:
            self.call_m1("resilience-011")

        self.assertEqual(
            context.exception.code,
            "SERVICE_UNAVAILABLE",
        )
        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_m2_connection_error_retries_once(self, mock_post):
        mock_post.side_effect = [
            requests.ConnectionError(),
            self.general_question_response(),
        ]

        result = self.call_m2("resilience-012")

        self.assertEqual(result["answer"], "Test answer")
        self.assertEqual(mock_post.call_count, 2)
