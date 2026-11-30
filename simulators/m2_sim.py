
"""Simulateur de M2 pour tester l'orchestrateur M4."""

import json
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

HOST = "127.0.0.1"
PORT = 9002
TOKEN = os.getenv("M2_INTERNAL_TOKEN", "dev-m2-token")

STATE_1 = "SIMULATED-STATE-001"
STATE_2 = "SIMULATED-STATE-002"


class M2Handler(BaseHTTPRequestHandler):

    def do_POST(self):
        path = urlparse(self.path).path

        if path not in ("/v1/questions/general", "/v1/diagnosis/steps"):
            return self.respond(404, {"error": "NOT_FOUND"})

        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            return self.respond(401, {"error": "UNAUTHORIZED"})

        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("JSON body must be an object")
        except (ValueError, json.JSONDecodeError):
            return self.respond(400, {"error": "INVALID_JSON"})

        request_id = self.headers.get("X-Request-ID", "")
        scenario = self.headers.get("X-Simulator-Scenario", "")

        if scenario == "unavailable":
            return self.respond(503, {"error": "SIMULATED_UNAVAILABLE"})

        if scenario == "server_error":
            return self.respond(500, {"error": "SIMULATED_SERVER_ERROR"})

        if scenario == "invalid_json":
            return self.respond_raw(200, b"NOT-JSON")

        if scenario == "invalid_response":
            return self.respond(200, {}, request_id)

        if scenario == "timeout":
            delay = 22 if path == "/v1/questions/general" else 12
            time.sleep(delay)

        if path == "/v1/questions/general":
            return self.respond(200, {
                "answer": "Reponse generale simulee par M2.",
                "source": "simulator",
            }, request_id)

        return self.handle_diagnosis(payload, scenario, request_id)

    def handle_diagnosis(self, payload, scenario, request_id):
        symptom = str(
            payload.get("symptom", payload.get("message", ""))
        ).lower()

        # Scenario de test uniquement, sans decision medicale reelle.
        emergency_terms = (
            "chest pain",
            "douleur thoracique",
            "douleur a la poitrine",
            "douleur à la poitrine",
        )

        if scenario == "emergency" or any(
            term in symptom for term in emergency_terms
        ):
            return self.respond(200, {
                "state": "emergency",
                "diagnosis_state": payload.get(
                    "diagnosis_state",
                    "SIMULATED-EMERGENCY-STATE",
                ),
                "answer": "Scenario d'urgence simule pour les tests M4.",
            }, request_id)

        current_state = payload.get("diagnosis_state")

        if not current_state:
            data = {
                "state": "in_progress",
                "diagnosis_state": STATE_1,
                "answer": "Depuis quand ressentez-vous ces symptomes ?",
            }
        elif current_state == STATE_1:
            data = {
                "state": "in_progress",
                "diagnosis_state": STATE_2,
                "answer": "Les symptomes sont-ils continus ou intermittents ?",
            }
        elif current_state == STATE_2:
            data = {
                "state": "final",
                "diagnosis_state": STATE_2,
                "answer": "Fin du scenario de diagnostic simule.",
            }
        else:
            data = {
                "state": "final",
                "diagnosis_state": current_state,
                "answer": "Fin du scenario de diagnostic simule.",
            }

        return self.respond(200, data, request_id)

    def respond(self, status, data, request_id=""):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        return self.respond_raw(
            status,
            body,
            request_id,
            "application/json; charset=utf-8",
        )

    def respond_raw(
        self,
        status,
        body,
        request_id="",
        content_type="application/json; charset=utf-8",
    ):
        self.send_response(status)
        self.send_header("Content-Type", content_type)

        if request_id:
            self.send_header("X-Request-ID", request_id)

        self.send_header("Content-Length", str(len(body)))
        self.end_headers()

        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    print(f"Simulateur M2 demarre sur http://{HOST}:{PORT}")
    HTTPServer((HOST, PORT), M2Handler).serve_forever()
