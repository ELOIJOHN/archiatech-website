"""Loopback-only real Ollama session smoke test; synthetic inputs only."""
import http.client
import json
import secrets
import threading
import time

import gateway


def main():
    token = secrets.token_urlsafe(32)
    # Offset only the session/rate clock, not the system clock or Ollama.
    offset = 0
    with gateway.HTTPServer(("127.0.0.1", 0), gateway.Handler) as server:
        server.gateway = gateway.Gateway(token, clock=lambda: time.monotonic() + offset)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()

        def request(message, **fields):
            conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=40)
            try:
                conn.request("POST", "/v1/chat", json.dumps({"message": message, **fields}),
                             {"Authorization": "Bearer " + token,
                              "Content-Type": "application/json"})
                result = conn.getresponse()
                return result.status, json.loads(result.read())
            finally:
                conn.close()

        def check(name, condition):
            print(f"{name} : {'OK' if condition else 'ECHEC'}", flush=True)
            if not condition:
                raise RuntimeError(name)

        try:
            status, body = request("Je perds du temps à relancer mes devis Excel.", sessionId=None)
            check("Creation session avec Ollama", status == 200 and body.get("reply") == gateway.REPLIES["AUTOFLOW"]
                  and bool(gateway.SESSION_ID_PATTERN.fullmatch(body.get("sessionId", ""))))
            sid = body["sessionId"]
            status, body = request("Excel et Outlook", sessionId=sid)
            check("Memoire outils", status == 200 and "Excel et Outlook" in body.get("reply", "")
                  and "chaque mois" in body["reply"] and body.get("sessionId") == sid)
            print("Archi :", body["reply"], flush=True)
            status, body = request("40 devis par mois", sessionId=sid)
            check("Suite conversation", status == 200 and body.get("reply") == gateway.VOLUME_REPLY)
            status, body = request("Quel est le tarif ?", sessionId=sid)
            check("Regle tarifaire", status == 200 and body.get("reply") == gateway.PRICE_REPLY)
            status, body = request("tarif")
            check("Ancien format", status == 200 and set(body) == {"reply", "requestId"})
            status, body = request("tarif", sessionId=None)
            check("Session distincte", status == 200 and body.get("sessionId") != sid)
            offset += gateway.SESSION_TTL
            status, body = request("Excel", sessionId=sid)
            check("Expiration simulee", status == 410 and body.get("error") == "session_expired")
            check("Memoire purgee", not server.gateway.sessions)
        finally:
            server.shutdown()
            worker.join()
    print("MEMOIRE CONVERSATIONNELLE VALIDEE ; serveur temporaire arrete.", flush=True)


if __name__ == "__main__":
    main()
