
"""Simulateur de M1 pour tester l'orchestrateur M4."""

import json
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

HOST = "127.0.0.1"
PORT = 9001
TOKEN = os.getenv("M1_INTERNAL_TOKEN", "dev-m1-token")


class M1Handler(BaseHTTPRequestHandler):

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length)
        except (ValueError, OSError):
            return self.respond(400, {"error": "INVALID_JSON"})

        if self.path != "/v1/appointments/requests":
            return self.respond(404, {"error": "NOT_FOUND"})

        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            return self.respond(401, {"error": "UNAUTHORIZED"})

        try:
            payload = json.loads(raw_body)
        except (ValueError, json.JSONDecodeError):
            return self.respond(400, {"error": "INVALID_JSON"})

        if not isinstance(payload, dict):
            return self.respond(400, {"error": "INVALID_REQUEST"})

        # L'en-tête X-Request-ID est prioritaire sur le body.
        request_id = (
            self.headers.get("X-Request-ID")
            or payload.get("request_id")
            or ""
        )

        scenario = self.headers.get("X-Simulator-Scenario", "")

        # Scénarios d'erreurs réservés aux tests.
        if scenario == "unavailable":
            return self.respond(503, {"error": "SIMULATED_UNAVAILABLE"})

        if scenario == "server_error":
            return self.respond(500, {"error": "SIMULATED_SERVER_ERROR"})

        if scenario == "invalid_json":
            return self.respond_raw(200, b"NOT-JSON", request_id)

        if scenario == "invalid_response":
            return self.respond(200, {}, request_id)

        if scenario == "timeout":
            time.sleep(6)

        # Simulation des trois résultats métier autorisés par le contrat M1.
        message = str(payload.get("message", "")).lower()

        if "confirm" in message:
            outcome = "confirmed"
            description = "Rendez-vous simulé confirmé."

        elif "unavailable" in message or "indisponible" in message:
            outcome = "slot_unavailable"
            description = "Aucun créneau disponible."

        else:
            outcome = "needs_information"
            description = "Des informations supplémentaires sont nécessaires."

        response = {
            "status": "success",
            "request_id": request_id,
            "data": {
                "outcome": outcome,
                "message": description,
            },
        }

        return self.respond(200, response, request_id)

    def respond(self, status, data, request_id=""):
        body = json.dumps(
            data,
            ensure_ascii=False,
        ).encode("utf-8")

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
            # Le client peut fermer la connexion après un timeout.
            pass

    def log_message(self, format, *args):
        # Ne pas journaliser le contenu des requêtes.
        pass


if __name__ == "__main__":
    print(f"Simulateur M1 démarré sur http://{HOST}:{PORT}")
    HTTPServer((HOST, PORT), M1Handler).serve_forever()
