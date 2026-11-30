
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from simulators.m1_sim import M1Handler
from simulators.m2_sim import M2Handler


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

        cls.m1_url = (
            f"http://127.0.0.1:{cls.m1_server.server_port}"
        )
        cls.m2_url = (
            f"http://127.0.0.1:{cls.m2_server.server_port}"
        )

    @classmethod
    def tearDownClass(cls):
        cls.m1_server.shutdown()
        cls.m2_server.shutdown()

        cls.m1_thread.join(timeout=2)
        cls.m2_thread.join(timeout=2)

        cls.m1_server.server_close()
        cls.m2_server.server_close()

    def send_json(
        self,
        url,
        payload,
        token,
        request_id="contract-test-001",
    ):
        body = json.dumps(payload).encode("utf-8")

        request = Request(
            url,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {token}",
                "X-Request-ID": request_id,
                "Connection": "close",
            },
        )

        try:
            with urlopen(request, timeout=5) as response:
                response_body = response.read().decode("utf-8")

                return (
                    response.status,
                    response.headers,
                    json.loads(response_body),
                )

        except HTTPError as error:
            with error:
                response_body = error.read().decode("utf-8")

                return (
                    error.code,
                    error.headers,
                    json.loads(response_body),
                )

    def test_m1_accepts_appointment_contract(self):
        status, headers, data = self.send_json(
            self.m1_url + "/v1/appointments/requests",
            {"message": "Je souhaite un rendez-vous"},
            "dev-m1-token",
        )

        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "pending")
        self.assertEqual(
            headers.get("X-Request-ID"),
            "contract-test-001",
        )

    def test_m1_rejects_invalid_token(self):
        status, _, data = self.send_json(
            self.m1_url + "/v1/appointments/requests",
            {"message": "Test"},
            "invalid-token",
        )

        self.assertEqual(status, 401)
        self.assertEqual(data["error"], "UNAUTHORIZED")

    def test_m1_rejects_unknown_path(self):
        status, _, data = self.send_json(
            self.m1_url + "/invalid-path",
            {"message": "Test"},
            "dev-m1-token",
        )

        self.assertEqual(status, 404)
        self.assertEqual(data["error"], "NOT_FOUND")

    def test_m2_accepts_general_question_contract(self):
        status, headers, data = self.send_json(
            self.m2_url + "/v1/questions/general",
            {"message": "Question generale"},
            "dev-m2-token",
        )

        self.assertEqual(status, 200)
        self.assertIn("answer", data)
        self.assertEqual(data["source"], "simulator")
        self.assertEqual(
            headers.get("X-Request-ID"),
            "contract-test-001",
        )

    def test_m2_preserves_diagnosis_state(self):
        state_token = "OPAQUE-STATE-123"

        status, _, data = self.send_json(
            self.m2_url + "/v1/diagnosis/steps",
            {
                "message": "Reponse du patient",
                "diagnosis_state": state_token,
            },
            "dev-m2-token",
        )

        self.assertEqual(status, 200)
        self.assertEqual(data["state"], "final")
        self.assertEqual(data["diagnosis_state"], state_token)

    def test_m2_rejects_invalid_token(self):
        status, _, data = self.send_json(
            self.m2_url + "/v1/questions/general",
            {"message": "Test"},
            "invalid-token",
        )

        self.assertEqual(status, 401)
        self.assertEqual(data["error"], "UNAUTHORIZED")


if __name__ == "__main__":
    unittest.main()
