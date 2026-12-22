"""python3 -m unittest -v : RFC 4226 부록 D와 RFC 6238 부록 B의 시험 벡터로 확인한다."""
import unittest

from otp import Verifier, hotp, provisioning_uri, totp

SEED20 = b"12345678901234567890"
SEED32 = b"12345678901234567890123456789012"
SEED64 = b"1234567890123456789012345678901234567890123456789012345678901234"


class RfcVectors(unittest.TestCase):
    def test_rfc4226_appendix_d(self):
        expected = ["755224", "287082", "359152", "969429", "338314",
                    "254676", "287922", "162583", "399871", "520489"]
        self.assertEqual([hotp(SEED20, c) for c in range(10)], expected)

    def test_rfc6238_appendix_b(self):
        table = [
            (59, "94287082", "46119246", "90693936"),
            (1111111109, "07081804", "68084774", "25091201"),
            (1111111111, "14050471", "67062674", "99943326"),
            (1234567890, "89005924", "91819424", "93441116"),
            (2000000000, "69279037", "90698825", "38618901"),
            (20000000000, "65353130", "77737706", "47863826"),
        ]
        for t, sha1, sha256, sha512 in table:
            with self.subTest(t=t):
                self.assertEqual(totp(SEED20, t, 8, algorithm="SHA1"), sha1)
                self.assertEqual(totp(SEED32, t, 8, algorithm="SHA256"), sha256)
                self.assertEqual(totp(SEED64, t, 8, algorithm="SHA512"), sha512)


class VerifierTest(unittest.TestCase):
    def test_accepts_one_step_back_and_rejects_two(self):
        v = Verifier(SEED20)
        self.assertTrue(v.verify(totp(SEED20, 1000 - 30), 1000)[0])
        v = Verifier(SEED20)
        self.assertFalse(v.verify(totp(SEED20, 1000 - 60), 1000)[0])

    def test_rejects_reuse_and_older_steps(self):
        v = Verifier(SEED20)
        code = totp(SEED20, 1000)
        self.assertTrue(v.verify(code, 1000)[0])
        self.assertFalse(v.verify(code, 1005)[0])
        self.assertFalse(v.verify(totp(SEED20, 1000 - 30), 1005)[0])

    def test_rejects_bad_format(self):
        self.assertEqual(Verifier(SEED20).verify("12345", 1000), (False, "형식 오류"))

    def test_uri(self):
        uri = provisioning_uri(SEED20, "yep@example.com", "Example")
        self.assertTrue(uri.startswith("otpauth://totp/Example%3Ayep%40example.com?secret="))
        self.assertIn("issuer=Example", uri)


if __name__ == "__main__":
    unittest.main()
