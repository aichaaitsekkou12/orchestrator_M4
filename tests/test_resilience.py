from unittest.mock import Mock, patch

import requests
from django.test import SimpleTestCase, override_settings

from orchestrator.clients import call_service
from orchestrator.errors import ApiError


@override_settings(
    M1_BASE_URL="http://m1.test",
    M1_INTERNAL_TOKEN="m1-token",
    M2_BASE_URL="http://m2.test",
    M2_INTERNAL_TOKEN="m2-token",
)
class ResilienceTests(SimpleTestCase):
    def setUp(self):
        self.payload = {"request_id": "resilience-001", "message": "Test"}
        self.request_id = "resilience-001"

    def response(self, status_code, data=None):
        result = Mock()
        result.status_code = status_code
        result.json.return_value = data or {
            "answer": "Réponse simulée",
            "source": "simulator",
        }
        return result

    @patch("orchestrator.clients.requests.post")
    def test_m1_timeout_is_not_retried(self, mock_post):
        mock_post.side_effect = requests.Timeout()

        with self.assertRaises(ApiError) as context:
            call_service(
                "M1", "/v1/appointments/requests",
                self.payload, self.request_id, 5,
            )

        self.assertEqual(context.exception.code, "SERVICE_TIMEOUT")
        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_m2_timeout_is_retried_once(self, mock_post):
        mock_post.side_effect = [
            requests.Timeout(),
            self.response(200),
        ]

        result = call_service(
            "M2", "/v1/questions/general",
            self.payload, self.request_id, 5,
        )

        self.assertEqual(result["answer"], "Réponse simulée")
        self.assertEqual(mock_post.call_count, 2)

    @patch("orchestrator.clients.requests.post")
    def test_m2_unavailable_is_retried_once(self, mock_post):
        mock_post.side_effect = [
            self.response(503),
            self.response(200),
        ]

        result = call_service(
            "M2", "/v1/questions/general",
            self.payload, self.request_id, 5,
        )

        self.assertEqual(result["source"], "simulator")
        self.assertEqual(mock_post.call_count, 2)

    @patch("orchestrator.clients.requests.post")
    def test_m2_repeated_timeout_returns_504(self, mock_post):
        mock_post.side_effect = [
            requests.Timeout(),
            requests.Timeout(),
        ]

        with self.assertRaises(ApiError) as context:
            call_service(
                "M2", "/v1/questions/general",
                self.payload, self.request_id, 5,
            )

        self.assertEqual(context.exception.code, "SERVICE_TIMEOUT")
        self.assertEqual(context.exception.status_code, 504)
        self.assertEqual(mock_post.call_count, 2)

    @patch("orchestrator.clients.requests.post")
    def test_m1_server_error_is_not_retried(self, mock_post):
        mock_post.return_value = self.response(500)

        with self.assertRaises(ApiError) as context:
            call_service(
                "M1", "/v1/appointments/requests",
                self.payload, self.request_id, 5,
            )

        self.assertEqual(context.exception.code, "SERVICE_UNAVAILABLE")
        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_downstream_request_contains_request_id_and_token(self, mock_post):
        mock_post.return_value = self.response(200)

        call_service(
            "M2", "/v1/questions/general",
            self.payload, self.request_id, 5,
        )

        kwargs = mock_post.call_args.kwargs
        self.assertEqual(kwargs["headers"]["X-Request-ID"], self.request_id)
        self.assertEqual(
            kwargs["headers"]["Authorization"],
            "Bearer m2-token",
        )
        self.assertEqual(kwargs["timeout"], 5)
