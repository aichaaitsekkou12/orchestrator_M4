
"""Tests de résilience du client HTTP M1/M2."""

import requests
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from orchestrator.clients import call_service


class ResilienceTests(SimpleTestCase):

    def response(self, status_code, data=None):
        mock_response = Mock()
        mock_response.status_code = status_code
        mock_response.json.return_value = data or {}
        return mock_response

    def m2_success_response(self, request_id):
        return self.response(200, {
            "status": "success",
            "request_id": request_id,
            "data": {
                "answer": "Test answer",
                "sources": [],
                "fallback": False,
                "disclaimer_required": True,
            },
        })

    def m1_success_response(self, request_id):
        return self.response(200, {
            "status": "success",
            "request_id": request_id,
            "data": {
                "outcome": "confirmed",
            },
        })

    @patch("orchestrator.clients.requests.post")
    def test_m2_success(self, mock_post):
        mock_post.return_value = self.m2_success_response("resilience-001")

        result = call_service(
            service="M2",
            endpoint="/v1/questions/general",
            payload={"question": "Test"},
            request_id="resilience-001",
            timeout=20,
            idempotent=True,
        )

        self.assertEqual(result["data"]["answer"], "Test answer")
        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_m1_success(self, mock_post):
        mock_post.return_value = self.m1_success_response("resilience-002")

        result = call_service(
            service="M1",
            endpoint="/v1/appointments/requests",
            payload={"message": "Test"},
            request_id="resilience-002",
            timeout=5,
            idempotent=False,
        )

        self.assertEqual(result["data"]["outcome"], "confirmed")
        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_idempotent_m2_retries_timeout_once(self, mock_post):
        mock_post.side_effect = [
            requests.Timeout(),
            self.m2_success_response("resilience-003"),
        ]

        result = call_service(
            service="M2",
            endpoint="/v1/questions/general",
            payload={"question": "Test"},
            request_id="resilience-003",
            timeout=20,
            idempotent=True,
        )

        self.assertEqual(mock_post.call_count, 2)
        self.assertEqual(result["data"]["answer"], "Test answer")

    @patch("orchestrator.clients.requests.post")
    def test_idempotent_m2_retries_server_error_once(self, mock_post):
        mock_post.side_effect = [
            self.response(500),
            self.m2_success_response("resilience-004"),
        ]

        result = call_service(
            service="M2",
            endpoint="/v1/questions/general",
            payload={"question": "Test"},
            request_id="resilience-004",
            timeout=20,
            idempotent=True,
        )

        self.assertEqual(mock_post.call_count, 2)
        self.assertEqual(result["data"]["answer"], "Test answer")

    @patch("orchestrator.clients.requests.post")
    def test_idempotent_m2_retries_connection_error_once(self, mock_post):
        mock_post.side_effect = [
            requests.ConnectionError(),
            self.m2_success_response("resilience-005"),
        ]

        result = call_service(
            service="M2",
            endpoint="/v1/questions/general",
            payload={"question": "Test"},
            request_id="resilience-005",
            timeout=20,
            idempotent=True,
        )

        self.assertEqual(mock_post.call_count, 2)
        self.assertEqual(result["data"]["answer"], "Test answer")

    @patch("orchestrator.clients.requests.post")
    def test_non_idempotent_m1_does_not_retry_timeout(self, mock_post):
        mock_post.side_effect = requests.Timeout()

        with self.assertRaises(Exception):
            call_service(
                service="M1",
                endpoint="/v1/appointments/requests",
                payload={"message": "Test"},
                request_id="resilience-006",
                timeout=5,
                idempotent=False,
            )

        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_non_idempotent_m1_does_not_retry_server_error(self, mock_post):
        mock_post.return_value = self.response(500)

        with self.assertRaises(Exception):
            call_service(
                service="M1",
                endpoint="/v1/appointments/requests",
                payload={"message": "Test"},
                request_id="resilience-007",
                timeout=5,
                idempotent=False,
            )

        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_unauthorized_response(self, mock_post):
        mock_post.return_value = self.response(401)

        with self.assertRaises(Exception):
            call_service(
                service="M2",
                endpoint="/v1/questions/general",
                payload={"question": "Test"},
                request_id="resilience-008",
                timeout=20,
                idempotent=True,
            )

        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_business_error_response(self, mock_post):
        mock_post.return_value = self.response(409)

        with self.assertRaises(Exception):
            call_service(
                service="M1",
                endpoint="/v1/appointments/requests",
                payload={"message": "Test"},
                request_id="resilience-009",
                timeout=5,
                idempotent=False,
            )

        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_invalid_request_response(self, mock_post):
        mock_post.return_value = self.response(400)

        with self.assertRaises(Exception):
            call_service(
                service="M2",
                endpoint="/v1/questions/general",
                payload={"question": "Test"},
                request_id="resilience-010",
                timeout=20,
                idempotent=True,
            )

        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_invalid_json_response(self, mock_post):
        invalid_response = self.response(200)
        invalid_response.json.side_effect = ValueError("Invalid JSON")
        mock_post.return_value = invalid_response

        with self.assertRaises(Exception):
            call_service(
                service="M2",
                endpoint="/v1/questions/general",
                payload={"question": "Test"},
                request_id="resilience-011",
                timeout=20,
                idempotent=True,
            )

        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_invalid_service_response(self, mock_post):
        mock_post.return_value = self.response(200, {
            "status": "success",
            "request_id": "resilience-012",
            "data": {
                "answer": "Test answer",
                "fallback": False,
                "disclaimer_required": True,
            },
        })

        with self.assertRaises(Exception):
            call_service(
                service="M2",
                endpoint="/v1/questions/general",
                payload={"question": "Test"},
                request_id="resilience-012",
                timeout=20,
                idempotent=True,
            )

        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_request_headers_payload_and_timeout(self, mock_post):
        mock_post.return_value = self.m2_success_response("resilience-013")

        call_service(
            service="M2",
            endpoint="/v1/questions/general",
            payload={"question": "Test"},
            request_id="resilience-013",
            timeout=20,
            idempotent=True,
        )

        kwargs = mock_post.call_args.kwargs

        self.assertEqual(kwargs["json"], {"question": "Test"})
        self.assertEqual(kwargs["timeout"], 20)
        self.assertEqual(
            kwargs["headers"]["X-Request-ID"],
            "resilience-013",
        )
        self.assertEqual(
            kwargs["headers"]["Authorization"],
            "Bearer dev-m2-token",
        )

    @patch("orchestrator.clients.requests.post")
    def test_business_error_returns_409(self, mock_post):
        mock_post.return_value = self.response(409)

        with self.assertRaises(Exception) as context:
            call_service(
                service="M1",
                endpoint="/v1/appointments/requests",
                payload={"message": "Test"},
                request_id="resilience-014",
                timeout=5,
                idempotent=False,
            )

        self.assertEqual(context.exception.code, "BUSINESS_ERROR")
        self.assertEqual(context.exception.status_code, 409)
        self.assertEqual(mock_post.call_count, 1)

    @patch("orchestrator.clients.requests.post")
    def test_exhausted_m2_timeouts_returns_504(self, mock_post):
        mock_post.side_effect = [
            requests.Timeout(),
            requests.Timeout(),
        ]

        with self.assertRaises(Exception) as context:
            call_service(
                service="M2",
                endpoint="/v1/questions/general",
                payload={"question": "Test"},
                request_id="resilience-015",
                timeout=20,
                idempotent=True,
            )

        self.assertEqual(context.exception.code, "SERVICE_TIMEOUT")
        self.assertEqual(context.exception.status_code, 504)
        self.assertEqual(mock_post.call_count, 2)
