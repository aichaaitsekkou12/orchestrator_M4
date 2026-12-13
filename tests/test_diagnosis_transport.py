
import json
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIRequestFactory

from orchestrator.views import OrchestrateView


@override_settings(
    INTERNAL_TOKEN="dev-internal-token",
    M2_DIAGNOSIS_TIMEOUT_S=10,
)
class DiagnosisTransportTests(SimpleTestCase):

    def setUp(self):
        self.factory = APIRequestFactory()
        self.view = OrchestrateView.as_view()

    def send_request(self, payload):
        request = self.factory.post(
            "/v1/orchestrate",
            payload,
            format="json",
            HTTP_X_INTERNAL_TOKEN="dev-internal-token",
            HTTP_X_REQUEST_ID=payload["request_id"],
        )
        return self.view(request)

    def make_diagnosis_response(
        self,
        request_id,
        state,
        diagnosis_state=None,
    ):
        data = {
            "state": state,
            "hypotheses": [],
            "probabilities_calibrated": False,
            "questions_asked": 1,
            "disclaimer_required": True,
        }

        if state == "in_progress":
            data["diagnosis_state"] = diagnosis_state
            data["next_question"] = {
                "text": "Quelle est la durée de vos symptômes ?"
            }

        elif state == "final":
            data["stop_reason"] = "completed"

        elif state == "emergency":
            data["emergency_message"] = "Une prise en charge urgente est nécessaire."

        return {
            "status": "success",
            "request_id": request_id,
            "data": data,
        }

    @patch("orchestrator.views.call_service")
    def test_initial_symptom_is_forwarded_to_m2(self, mock_call):
        mock_call.return_value = self.make_diagnosis_response(
            request_id="transport-test-001",
            state="in_progress",
            diagnosis_state="STATE-001",
        )

        response = self.send_request({
            "request_id": "transport-test-001",
            "intent": "symptom_question",
            "message": "J'ai mal à la tête",
            "parameters": {},
            "intent_confidence": 0.9,
        })

        self.assertEqual(response.status_code, 200)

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
        self.assertNotIn(
            "diagnosis_state",
            kwargs["payload"],
        )

    @patch("orchestrator.views.call_service")
    def test_followup_state_and_answer_are_forwarded_unchanged(
        self,
        mock_call,
    ):
        original_state = (
            '{"step": 2, "nested": [1, 2], "token": "ABC"}'
        )

        original_answer = {
            "question_id": "Q-002",
            "value": "Depuis trois jours.",
        }

        mock_call.return_value = self.make_diagnosis_response(
            request_id="transport-test-002",
            state="final",
        )

        response = self.send_request({
            "request_id": "transport-test-002",
            "intent": "symptom_question",
            "message": "Question de suivi",
            "parameters": {},
            "intent_confidence": 0.95,
            "diagnosis_state": original_state,
            "answer": original_answer,
        })

        self.assertEqual(response.status_code, 200)

        forwarded = mock_call.call_args.kwargs["payload"]

        self.assertEqual(
            forwarded["diagnosis_state"],
            original_state,
        )
        self.assertEqual(
            forwarded["answer"],
            original_answer,
        )

        self.assertEqual(
            json.loads(response.content)["type"],
            "diagnosis",
        )

    @patch("orchestrator.views.call_service")
    def test_in_progress_response_is_normalized_as_question(
        self,
        mock_call,
    ):
        mock_call.return_value = self.make_diagnosis_response(
            request_id="transport-test-003",
            state="in_progress",
            diagnosis_state="STATE-002",
        )

        response = self.send_request({
            "request_id": "transport-test-003",
            "intent": "symptom_question",
            "message": "J'ai de la fièvre",
            "parameters": {},
            "intent_confidence": 0.9,
        })

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            json.loads(response.content)["type"],
            "question",
        )
