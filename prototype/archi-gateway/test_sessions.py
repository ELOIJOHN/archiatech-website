import json
import unittest
from unittest.mock import patch

import gateway


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.calls = []
        def classify(message):
            self.calls.append(message)
            return "AUTOFLOW" if "relances" in message else "AUTRE"
        self.app = gateway.Gateway("a" * 48, classify, lambda: self.now)

    def send(self, message, **fields):
        return self.app.handle("/v1/chat", "Bearer " + "a" * 48,
                               "application/json",
                               json.dumps({"message": message, **fields}).encode())

    def start(self):
        status, body = self.send("Automatiser mes relances", sessionId=None)
        self.assertEqual(status, 200)
        return body["sessionId"]

    def test_legacy_is_stateless(self):
        status, body = self.send("Automatiser mes relances")
        self.assertEqual(status, 200)
        self.assertEqual(set(body), {"requestId", "reply"})
        self.assertFalse(self.app.sessions)

    def test_conversation(self):
        sid = self.start()
        self.assertRegex(sid, r"^[A-Za-z0-9_-]{32}$")
        status, body = self.send("Excel et Outlook", sessionId=sid)
        self.assertEqual(status, 200)
        self.assertEqual(body["sessionId"], sid)
        self.assertIn("Excel et Outlook", body["reply"])
        self.assertIn("chaque mois", body["reply"])
        status, body = self.send("40 devis par mois", sessionId=sid)
        self.assertEqual(status, 200)
        self.assertEqual(body["reply"], gateway.VOLUME_REPLY)
        self.assertEqual(self.app.sessions[sid].stage, "AUDIT")
        self.assertNotIn("40", repr(self.app.sessions[sid]))
        self.assertEqual(self.calls, ["Automatiser mes relances"])

    def test_isolation(self):
        a = self.start()
        status, body = self.send("Bonjour", sessionId=None)
        self.assertEqual(status, 200)
        b = body["sessionId"]
        self.assertNotEqual(a, b)
        self.assertEqual(self.send("Excel et Outlook", sessionId=b)[1]["reply"],
                         gateway.FALLBACK_REPLY)
        self.assertIn("chaque mois", self.send("Excel et Outlook", sessionId=a)[1]["reply"])
        self.assertEqual(self.app.sessions[b].stage, "NONE")

    def test_expiry(self):
        sid = self.start()
        self.now += gateway.SESSION_TTL
        status, body = self.send("Excel", sessionId=sid)
        self.assertEqual(status, 410)
        self.assertEqual(body["error"], "session_expired")
        self.assertNotIn("sessionId", body)
        self.assertFalse(self.app.sessions)

    def test_sliding_expiry(self):
        sid = self.start()
        self.now += gateway.SESSION_TTL - 1
        self.assertEqual(self.send("Excel", sessionId=sid)[0], 200)
        self.now += 60
        self.assertEqual(self.send("20", sessionId=sid)[0], 200)

    def test_invalid_or_unknown_session(self):
        for sid in ("short", 42, [], "a" * 32 + "\n"):
            self.assertEqual(self.send("Excel", sessionId=sid)[0], 400)
        self.assertEqual(self.send("Excel", sessionId="a"*32)[0], 410)
        self.assertFalse(self.app.sessions)
        self.assertFalse(self.calls)

    def test_bounded_sessions(self):
        with patch.object(gateway, "MAX_SESSIONS", 1):
            sid = self.start()
            self.assertEqual(self.send("bonjour", sessionId=None)[0], 429)
            self.assertEqual(self.send("Excel", sessionId=sid)[0], 200)
            self.now += gateway.SESSION_TTL
            self.start()
            self.assertEqual(len(self.app.sessions), 1)

    def test_priority_during_conversation(self):
        sid = self.start()
        self.assertEqual(self.send("Excel est gratuit ?", sessionId=sid)[1]["reply"],
                         gateway.PRICE_REPLY)
        self.assertEqual(self.send("Mes données sensibles", sessionId=sid)[1]["reply"],
                         gateway.PRIVACY_REPLY)
        self.assertEqual(self.app.sessions[sid].stage, "TOOLS")
        self.assertEqual(len(self.calls), 1)

    def test_no_raw_state_or_output(self):
        sid = self.start()
        private = "Excel et Outlook ; jean@example.test"
        self.app.upstream = lambda _: "AUTOFLOW\n" + private
        status, body = self.send(private, sessionId=sid)
        self.assertEqual(status, 200)
        self.assertEqual(body["reply"], gateway.FALLBACK_REPLY)
        self.assertNotIn(private, repr(self.app.sessions))
        self.assertEqual(self.app.sessions[sid].tools, "NONE")

    def test_no_session_created_on_failure(self):
        def fail(_):
            raise RuntimeError("redacted")
        self.app.upstream = fail
        self.assertEqual(self.send("question", sessionId=None)[0], 503)
        self.assertFalse(self.app.sessions)

    def test_rate_limit_shared(self):
        sid = self.start()
        for _ in range(gateway.MAX_PER_MINUTE - 1):
            self.assertEqual(self.send("tarif", sessionId=sid)[0], 200)
        self.assertEqual(self.send("tarif")[0], 429)

    def test_offer_switch(self):
        sid = self.start()
        self.app.upstream = lambda _: "DASHBOARD"
        self.send("Je veux suivre mes indicateurs", sessionId=sid)
        self.assertEqual(self.app.sessions[sid].offer, "DASHBOARD")
        self.assertEqual(self.app.sessions[sid].tools, "NONE")
        self.assertEqual(self.app.sessions[sid].stage, "NONE")


if __name__ == "__main__":
    unittest.main()
