
"""Simulateur de M1 pour tester l'orchestrateur M4."""

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

HOST = "127.0.0.1"
PORT = 9001
TOKEN = os.getenv("M1_INTERNAL_TOKEN", "dev-m1-token")


class M1Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/v1/appointments/requests":
            return self.respond(404, {"error": "NOT_FOUND"})

        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            return self.respond(401, {"error": "UNAUTHORIZED"})

        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length))
        except (ValueError, json.JSONDecodeError):
            return self.respond(400, {"error": "INVALID_JSON"})

        request_id = self.headers.get("X-Request-ID", "")
        message = str(payload.get("message", "")).lower()

        if "annul" in message:
            result = {
                "status": "cancelled",
                "message": "Demande de rendez-vous simulée annulée."
            }
        elif "confirm" in message:
            result = {
                "status": "confirmed",
                "message": "Rendez-vous simulé confirmé."
            }
        else:
            result = {
                "status": "pending",
                "message": "Demande de rendez-vous simulée reçue."
            }

        return self.respond(200, result, request_id)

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
    print(f"Simulateur M1 démarré sur http://{HOST}:{PORT}")
    HTTPServer((HOST, PORT), M1Handler).serve_forever()
