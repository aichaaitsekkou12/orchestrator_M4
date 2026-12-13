
import json

from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIRequestFactory

from orchestrator.routing import (
    DEFAULT_ROUTES,
    get_route,
    load_configured_routes,
    validate_routing_config,
)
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

    def test_routing_config_accepts_valid_routes(self):
        self.assertTrue(validate_routing_config(DEFAULT_ROUTES))

    def test_routing_rejects_different_path_and_endpoint(self):
        routes = {
            key: value.copy()
            for key, value in DEFAULT_ROUTES.items()
        }
        routes["appointment"]["endpoint"] = "/v1/questions/general"

        with self.assertRaises(ValueError):
            validate_routing_config(routes)

    def test_routing_rejects_timeout_mismatch(self):
        routes = {
            key: value.copy()
            for key, value in DEFAULT_ROUTES.items()
        }
        routes["appointment"]["timeout_s"] = 99

        with self.assertRaises(ValueError):
            validate_routing_config(routes)

    def test_additional_intent_preserves_default_routes(self):
        config = {
            "medical_faq": {
                "service": "M2",
                "path": "/v1/questions/general",
                "timeout_setting": "M2_GENERAL_TIMEOUT_S",
                "idempotent": True,
            }
        }

        with override_settings(
            ROUTING_TABLE_JSON=json.dumps(config),
            M2_GENERAL_TIMEOUT_S=5,
        ):
            routes = load_configured_routes()

        self.assertTrue(set(DEFAULT_ROUTES).issubset(routes))
        self.assertIn("medical_faq", routes)

        self.assertEqual(
            routes["medical_faq"]["endpoint"],
            "/v1/questions/general",
        )
        self.assertEqual(routes["medical_faq"]["service"], "M2")
        self.assertTrue(routes["medical_faq"]["idempotent"])

    def test_empty_configuration_keeps_default_routes(self):
        with override_settings(ROUTING_TABLE_JSON="{}"):
            routes = load_configured_routes()

        self.assertEqual(set(routes), set(DEFAULT_ROUTES))

        for intent, default_route in DEFAULT_ROUTES.items():
            self.assertEqual(routes[intent], default_route)

    def test_invalid_json_configuration_is_rejected(self):
        with override_settings(ROUTING_TABLE_JSON="{invalid-json"):
            with self.assertRaises(ValueError):
                load_configured_routes()

    def test_additional_intent_cannot_use_unknown_endpoint(self):
        config = {
            "medical_faq": {
                "service": "M2",
                "path": "/v1/new-endpoint",
                "timeout_setting": "M2_GENERAL_TIMEOUT_S",
                "idempotent": True,
            }
        }

        with override_settings(ROUTING_TABLE_JSON=json.dumps(config)):
            with self.assertRaises(ValueError):
                load_configured_routes()

    def test_additional_intent_cannot_override_default_route(self):
        config = {
            "general_question": {
                "service": "M2",
                "path": "/v1/questions/general",
                "timeout_setting": "M2_GENERAL_TIMEOUT_S",
                "idempotent": True,
            }
        }

        with override_settings(ROUTING_TABLE_JSON=json.dumps(config)):
            with self.assertRaises(ValueError):
                load_configured_routes()

    def test_additional_intent_cannot_use_m1(self):
        config = {
            "medical_faq": {
                "service": "M1",
                "path": "/v1/appointments/requests",
                "timeout_setting": "M1_TIMEOUT_S",
                "idempotent": True,
            }
        }

        with override_settings(ROUTING_TABLE_JSON=json.dumps(config)):
            with self.assertRaises(ValueError):
                load_configured_routes()


@override_settings(
    INTERNAL_TOKEN="dev-internal-token",
    M1_TIMEOUT_S=5,
    M2_DIAGNOSIS_TIMEOUT_S=10,
    M2_GENERAL_TIMEOUT_S=20,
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
            "status": "success",
            "request_id": "routing-test-001",
            "data": {
                "outcome": "confirmed",
            },
        }

        response = self.send_request("appointment")

        self.assertEqual(response.status_code, 200)
        mock_call.assert_called_once()

        kwargs = mock_call.call_args.kwargs
        self.assertEqual(kwargs["request_id"], "routing-test-001")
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
            "status": "success",
            "request_id": "routing-test-001",
            "data": {
                "state": "in_progress",
                "diagnosis_state": "STATE-001",
                "next_question": {
                    "text": "Depuis quand ?",
                },
                "hypotheses": [],
                "probabilities_calibrated": False,
                "questions_asked": 1,
                "disclaimer_required": True,
            },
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
            "status": "success",
            "request_id": "routing-test-001",
            "data": {
                "answer": "Réponse générale",
                "sources": [],
                "fallback": False,
                "disclaimer_required": True,
            },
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

    @patch("orchestrator.views.call_service")
    def test_unconfigured_intent_returns_422(self, mock_call):
        response = self.send_request("image_generation")

        self.assertEqual(response.status_code, 422)
        mock_call.assert_not_called()

        body = json.loads(response.content)
        self.assertEqual(
            body["error"]["code"],
            "INTENT_NOT_ROUTABLE",
        )

    @patch("orchestrator.views.call_service")
    def test_header_request_id_overrides_body(self, mock_call):
        mock_call.return_value = {
            "status": "success",
            "request_id": "header-request-001",
            "data": {
                "answer": "Réponse générale",
                "sources": [],
                "fallback": False,
                "disclaimer_required": True,
            },
        }

        payload = {
            "request_id": "body-request-001",
            "intent": "general_question",
            "message": "Test message",
            "parameters": {},
        }

        request = self.factory.post(
            "/v1/orchestrate",
            payload,
            format="json",
            HTTP_X_INTERNAL_TOKEN="dev-internal-token",
            HTTP_X_REQUEST_ID="header-request-001",
        )

        response = self.view(request)

        self.assertEqual(response.status_code, 200)

        kwargs = mock_call.call_args.kwargs
        self.assertEqual(
            kwargs["request_id"],
            "header-request-001",
        )
        self.assertEqual(
            kwargs["payload"]["request_id"],
            "header-request-001",
        )

        body = json.loads(response.content)
        self.assertEqual(body["request_id"], "header-request-001")


class DynamicIntentSerializerTests(SimpleTestCase):

    def test_configured_intent_is_accepted(self):
        from orchestrator.serializers import (
            OrchestrationRequestSerializer,
        )

        payload = {
            "request_id": "dynamic-001",
            "intent": "medical_faq",
            "message": "What is a medical FAQ?",
        }

        serializer = OrchestrationRequestSerializer(data=payload)
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_unconfigured_intent_is_accepted_by_serializer(self):
        from orchestrator.serializers import (
            OrchestrationRequestSerializer,
        )

        payload = {
            "request_id": "dynamic-002",
            "intent": "not_configured",
            "message": "Test message",
        }

        serializer = OrchestrationRequestSerializer(data=payload)
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_unknown_intent_is_accepted_by_serializer(self):
        from orchestrator.serializers import (
            OrchestrationRequestSerializer,
        )

        payload = {
            "request_id": "dynamic-003",
            "intent": "unknown",
            "message": "Unclassified request",
        }

        serializer = OrchestrationRequestSerializer(data=payload)
        self.assertTrue(serializer.is_valid(), serializer.errors)
