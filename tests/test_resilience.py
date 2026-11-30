from unittest.mock import Mock, patch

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
        response.json.return_value = data or {}
        return response

    @patch("orchestrator.clients.requests.post")
    def test_non_idempotent_m1_does_not_retry_timeout(self, mock_post):
        import requests
        mock_post.side_effect = requests.Timeout()

        with self.assertRaises(ApiError) as context:
            call_service(
                service="M1",
                endpoint="/v1/appointments/requests",
                payload={},
                request_id="resilience-001",
                timeout=5,
                idempotent=False,
            )

        self.assertEqual(context.exception.code, "SERVICE_TIMEOUT")
        self.assertFalse(context.exception.retryable)
        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_idempotent_m2_retries_timeout_once(self, mock_post):
        import requests
        mock_post.side_effect = [
            requests.Timeout(),
            self.response(200, {
                "answer": "Réponse test",
                "source": "simulator",
            }),
        ]

        result = call_service(
            service="M2",
            endpoint="/v1/questions/general",
            payload={},
            request_id="resilience-002",
            timeout=20,
            idempotent=True,
        )

        self.assertEqual(result["answer"], "Réponse test")
        self.assertEqual(mock_post.call_count, 2)

    @patch("orchestrator.clients.requests.post")
    def test_idempotent_m2_retries_server_error_once(self, mock_post):
        mock_post.side_effect = [
            self.response(503),
            self.response(200, {
                "answer": "Réponse test",
                "source": "simulator",
            }),
        ]

        result = call_service(
            service="M2",
            endpoint="/v1/questions/general",
            payload={},
            request_id="resilience-003",
            timeout=20,
            idempotent=True,
        )

        self.assertEqual(result["answer"], "Réponse test")
        self.assertEqual(mock_post.call_count, 2)

    @patch("orchestrator.clients.requests.post")
    def test_exhausted_idempotent_timeout_is_retryable(self, mock_post):
        import requests
        mock_post.side_effect = requests.Timeout()

        with self.assertRaises(ApiError) as context:
            call_service(
                service="M2",
                endpoint="/v1/questions/general",
                payload={},
                request_id="resilience-004",
                timeout=20,
                idempotent=True,
            )

        self.assertEqual(context.exception.code, "SERVICE_TIMEOUT")
        self.assertTrue(context.exception.retryable)
        self.assertEqual(mock_post.call_count, 2)

    @patch("orchestrator.clients.requests.post")
    def test_downstream_400_returns_invalid_request(self, mock_post):
        mock_post.return_value = self.response(400)

        with self.assertRaises(ApiError) as context:
            call_service(
                service="M2",
                endpoint="/v1/questions/general",
                payload={},
                request_id="resilience-005",
                timeout=20,
                idempotent=True,
            )

        self.assertEqual(context.exception.code, "INVALID_REQUEST")
        self.assertEqual(context.exception.status_code, 400)
        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_downstream_409_returns_conflict(self, mock_post):
        mock_post.return_value = self.response(409)

        with self.assertRaises(ApiError) as context:
            call_service(
                service="M1",
                endpoint="/v1/appointments/requests",
                payload={},
                request_id="resilience-006",
                timeout=5,
                idempotent=False,
            )

        self.assertEqual(context.exception.code, "CONFLICT")
        self.assertEqual(context.exception.status_code, 409)
        self.assertEqual(mock_post.call_count, 1)
