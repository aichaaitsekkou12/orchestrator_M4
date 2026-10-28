
"""Simulateur de M2 pour tester l'orchestrateur M4."""

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

HOST = "127.0.0.1"
PORT = 9002
TOKEN = os.getenv("M2_INTERNAL_TOKEN", "dev-m2-token")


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
        except (ValueError, json.JSONDecodeError):
            return self.respond(400, {"error": "INVALID_JSON"})

        request_id = self.headers.get("X-Request-ID", "")

        if path == "/v1/questions/general":
            data = {
                "answer": "Réponse générale simulée par M2.",
                "source": "simulator"
            }
            return self.respond(200, data, request_id)

        # Diagnostic : l'état est opaque et n'est pas interprété.
        if "diagnosis_state" in payload:
            data = {
                "state": "final",
                "diagnosis_state": payload["diagnosis_state"],
                "answer": "Étape de diagnostic simulée terminée."
            }
        else:
            data = {
                "state": "in_progress",
                "diagnosis_state": "SIMULATED-STATE-001",
                "answer": "Depuis quand ressentez-vous ces symptômes ?"
            }

        return self.respond(200, data, request_id)

    def respond(self, status, data, request_id=""):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        if request_id:
            self.send_header("X-Request-ID", request_id)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        # Ne pas journaliser le contenu des requêtes.
        pass


if __name__ == "__main__":
    print(f"Simulateur M2 démarré sur http://{HOST}:{PORT}")
    HTTPServer((HOST, PORT), M2Handler).serve_forever()
