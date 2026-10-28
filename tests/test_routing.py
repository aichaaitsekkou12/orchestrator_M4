
from django.test import SimpleTestCase

from orchestrator.routing import get_route


class RoutingTests(SimpleTestCase):
    def test_appointment_routes_to_m1(self):
        route = get_route("appointment")
        self.assertEqual(route["service"], "M1")
        self.assertEqual(route["endpoint"], "/v1/appointments/requests")

    def test_symptom_question_routes_to_m2_diagnosis(self):
        route = get_route("symptom_question")
        self.assertEqual(route["service"], "M2")
        self.assertEqual(route["endpoint"], "/v1/diagnosis/steps")

    def test_general_question_routes_to_m2_general(self):
        route = get_route("general_question")
        self.assertEqual(route["service"], "M2")
        self.assertEqual(route["endpoint"], "/v1/questions/general")

    def test_unknown_has_no_configured_route(self):
        self.assertIsNone(get_route("unknown"))

    def test_unsupported_intent_has_no_route(self):
        self.assertIsNone(get_route("something_else"))
