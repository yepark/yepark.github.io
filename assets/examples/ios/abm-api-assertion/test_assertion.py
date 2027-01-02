import time
import unittest

from assertion import TOKEN_URL, decode, lint, make_assertion, new_key, verify_signature

CLIENT = "BUSINESSAPI.00000000-0000-0000-0000-000000000000"


class AssertionRules(unittest.TestCase):
    def setUp(self):
        self.key = new_key()
        self.now = int(time.time())

    def test_valid_assertion_passes(self):
        tok = make_assertion(self.key, CLIENT, "kid", self.now, 30 * 86400)
        self.assertEqual(lint(tok, CLIENT, self.now), [])
        self.assertTrue(verify_signature(tok, self.key.public_key()))

    def test_signature_fails_with_other_key(self):
        tok = make_assertion(self.key, CLIENT, "kid", self.now, 86400)
        self.assertFalse(verify_signature(tok, new_key().public_key()))

    def test_exactly_180_days_is_rejected(self):
        tok = make_assertion(self.key, CLIENT, "kid", self.now, 180 * 86400)
        self.assertTrue(any("180일" in p for p in lint(tok, CLIENT, self.now)))

    def test_expired(self):
        tok = make_assertion(self.key, CLIENT, "kid", self.now - 2 * 86400, 86400)
        self.assertIn("exp가 이미 지남", lint(tok, CLIENT, self.now))

    def test_wrong_client(self):
        tok = make_assertion(self.key, "BUSINESSAPI.other", "kid", self.now, 86400)
        self.assertTrue(any(p.startswith("sub가") for p in lint(tok, CLIENT, self.now)))

    def test_header_payload_shape(self):
        h, p, s = decode(make_assertion(self.key, CLIENT, "kid", self.now, 86400))
        self.assertEqual(h, {"alg": "ES256", "kid": "kid"})
        self.assertNotEqual(p["aud"], TOKEN_URL)
        self.assertEqual(len(s), 64)


if __name__ == "__main__":
    unittest.main(verbosity=2)
