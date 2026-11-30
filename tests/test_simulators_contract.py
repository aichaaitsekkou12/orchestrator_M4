
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from simulators.m1_sim import M1Handler
from simulators.m2_sim import M2Handler, STATE_1, STATE_2


class SimulatorContractTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.m1_server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            M1Handler,
        )
        cls.m2_server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            M2Handler,
        )

        cls.m1_server.daemon_threads = True
        cls.m2_server.daemon_threads = True

        cls.m1_thread = threading.Thread(
            target=cls.m1_server.serve_forever,
            daemon=True,
        )
        cls.m2_thread = threading.Thread(
            target=cls.m2_server.serve_forever,
            daemon=True,
        )

        cls.m1_thread.start()
        cls.m2_thread.start()

        cls.m1_url = f"http://127.0.0.1:{cls.m1_server.server_port}"
        cls.m2_url = f"http://127.0.0.1:{cls.m2_server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.m1_server.shutdown()
        cls.m2_server.shutdown()

        cls.m1_thread.join(timeout=2)
        cls.m2_thread.join(timeout=2)

        cls.m1_server.server_close()
        cls.m2_server.server_close()

    def send_request(
        self,
        url,
        payload,
        token,
        request_id="contract-test-001",
        scenario=None,
    ):
        body = json.dumps(payload).encode("utf-8")

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "X-Request-ID": request_id,
            "Connection": "close",
        }

        if scenario:
            headers["X-Simulator-Scenario"] = scenario

        request = Request(
            url,
            data=body,
            method="POST",
            headers=headers,
        )

        try:
            with urlopen(request, timeout=5) as response:
                response_body = response.read().decode("utf-8")

                try:
                    data = json.loads(response_body)
                except json.JSONDecodeError:
                    data = response_body

                return response.status, response.headers, data

        except HTTPError as error:
            with error:
                response_body = error.read().decode("utf-8")

                try:
                    data = json.loads(response_body)
                except json.JSONDecodeError:
                    data = response_body

                return error.code, error.headers, data

    def send_m1(self, scenario=None, path="/v1/appointments/requests"):
        return self.send_request(
            self.m1_url + path,
            {"message": "Je souhaite un rendez-vous"},
            "dev-m1-token",
            scenario=scenario,
        )

    def send_m2(self, scenario=None, path="/v1/questions/general"):
        return self.send_request(
            self.m2_url + path,
            {"message": "Question generale"},
            "dev-m2-token",
            scenario=scenario,
        )

    # Tests normaux M1 et M2

    def test_m1_accepts_appointment_contract(self):
        status, headers, data = self.send_m1()

        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "pending")
        self.assertEqual(
            headers.get("X-Request-ID"),
            "contract-test-001",
        )

    def test_m2_accepts_general_question_contract(self):
        status, headers, data = self.send_m2()

        self.assertEqual(status, 200)
        self.assertIn("answer", data)
        self.assertEqual(data["source"], "simulator")
        self.assertEqual(
            headers.get("X-Request-ID"),
            "contract-test-001",
        )

    # Tests du diagnostic multi-etapes

    def test_m2_diagnosis_first_step(self):
        status, _, data = self.send_request(
            self.m2_url + "/v1/diagnosis/steps",
            {"symptom": "Headache"},
            "dev-m2-token",
        )

        self.assertEqual(status, 200)
        self.assertEqual(data["state"], "in_progress")
        self.assertEqual(data["diagnosis_state"], STATE_1)
        self.assertIn("answer", data)

    def test_m2_diagnosis_second_step(self):
        status, _, data = self.send_request(
            self.m2_url + "/v1/diagnosis/steps",
            {
                "diagnosis_state": STATE_1,
                "answer": "Depuis deux jours",
            },
            "dev-m2-token",
        )

        self.assertEqual(status, 200)
        self.assertEqual(data["state"], "in_progress")
        self.assertEqual(data["diagnosis_state"], STATE_2)
        self.assertIn("answer", data)

    def test_m2_diagnosis_final_step(self):
        status, _, data = self.send_request(
            self.m2_url + "/v1/diagnosis/steps",
            {
                "diagnosis_state": STATE_2,
                "answer": "Les symptomes sont continus",
            },
            "dev-m2-token",
        )

        self.assertEqual(status, 200)
        self.assertEqual(data["state"], "final")
        self.assertEqual(data["diagnosis_state"], STATE_2)

    def test_m2_diagnosis_preserves_unknown_state(self):
        state_token = "OPAQUE-STATE-123"

        status, _, data = self.send_request(
            self.m2_url + "/v1/diagnosis/steps",
            {
                "diagnosis_state": state_token,
                "answer": "Reponse du patient",
            },
            "dev-m2-token",
        )

        self.assertEqual(status, 200)
        self.assertEqual(data["state"], "final")
        self.assertEqual(data["diagnosis_state"], state_token)

    def test_m2_simulates_emergency_scenario(self):
        status, _, data = self.send_request(
            self.m2_url + "/v1/diagnosis/steps",
            {"symptom": "Test symptom"},
            "dev-m2-token",
            scenario="emergency",
        )

        self.assertEqual(status, 200)
        self.assertEqual(data["state"], "emergency")
        self.assertIn("diagnosis_state", data)
        self.assertIn("answer", data)

    def test_m2_detects_simulated_chest_pain_scenario(self):
        status, _, data = self.send_request(
            self.m2_url + "/v1/diagnosis/steps",
            {"symptom": "I have chest pain"},
            "dev-m2-token",
        )

        self.assertEqual(status, 200)
        self.assertEqual(data["state"], "emergency")

    # Tests authentification et chemins

    def test_m1_rejects_invalid_token(self):
        status, _, data = self.send_request(
            self.m1_url + "/v1/appointments/requests",
            {"message": "Test"},
            "invalid-token",
        )

        self.assertEqual(status, 401)
        self.assertEqual(data["error"], "UNAUTHORIZED")

    def test_m2_rejects_invalid_token(self):
        status, _, data = self.send_request(
            self.m2_url + "/v1/questions/general",
            {"message": "Test"},
            "invalid-token",
        )

        self.assertEqual(status, 401)
        self.assertEqual(data["error"], "UNAUTHORIZED")

    def test_m1_rejects_unknown_path(self):
        status, _, data = self.send_m1(path="/invalid-path")

        self.assertEqual(status, 404)
        self.assertEqual(data["error"], "NOT_FOUND")

    def test_m2_rejects_unknown_path(self):
        status, _, data = self.send_m2(path="/invalid-path")

        self.assertEqual(status, 404)
        self.assertEqual(data["error"], "NOT_FOUND")

    # Tests des scenarios d'erreurs M1

    def test_m1_simulates_unavailable(self):
        status, _, data = self.send_m1("unavailable")

        self.assertEqual(status, 503)
        self.assertEqual(data["error"], "SIMULATED_UNAVAILABLE")

    def test_m1_simulates_server_error(self):
        status, _, data = self.send_m1("server_error")

        self.assertEqual(status, 500)
        self.assertEqual(data["error"], "SIMULATED_SERVER_ERROR")

    def test_m1_simulates_invalid_json(self):
        status, _, data = self.send_m1("invalid_json")

        self.assertEqual(status, 200)
        self.assertEqual(data, "NOT-JSON")

    def test_m1_simulates_invalid_response(self):
        status, _, data = self.send_m1("invalid_response")

        self.assertEqual(status, 200)
        self.assertEqual(data, {})

    # Tests des scenarios d'erreurs M2

    def test_m2_simulates_unavailable(self):
        status, _, data = self.send_m2("unavailable")

        self.assertEqual(status, 503)
        self.assertEqual(data["error"], "SIMULATED_UNAVAILABLE")

    def test_m2_simulates_server_error(self):
        status, _, data = self.send_m2("server_error")

        self.assertEqual(status, 500)
        self.assertEqual(data["error"], "SIMULATED_SERVER_ERROR")

    def test_m2_simulates_invalid_json(self):
        status, _, data = self.send_m2("invalid_json")

        self.assertEqual(status, 200)
        self.assertEqual(data, "NOT-JSON")

    def test_m2_simulates_invalid_response(self):
        status, _, data = self.send_m2("invalid_response")

        self.assertEqual(status, 200)
        self.assertEqual(data, {})


if __name__ == "__main__":
    unittest.main()
