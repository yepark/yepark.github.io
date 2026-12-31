"""run.sh 를 먼저 실행해 work/ 에 인증서와 응답을 만든 뒤 실행한다."""
import datetime
import os
import unittest

from cryptography.x509 import ocsp

from check_ocsp import Rejected, check, load_cert

W = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work")


def rd(name):
    with open(os.path.join(W, name), "rb") as f:
        return f.read()


CA = load_cert(os.path.join(W, "ca.crt"))
GOOD = load_cert(os.path.join(W, "good.crt"))
REVOKED = load_cert(os.path.join(W, "revoked.crt"))
GHOST = load_cert(os.path.join(W, "ghost.crt"))


def issued_at(der):
    return ocsp.load_der_ocsp_response(der).this_update_utc


class CheckOCSP(unittest.TestCase):
    def test_good(self):
        der = rd("good.der")
        self.assertEqual(check(der, GOOD, CA, issued_at(der)), ("GOOD", None))

    def test_revoked(self):
        der = rd("revoked.der")
        self.assertEqual(check(der, REVOKED, CA, issued_at(der)), ("REVOKED", "key_compromise"))

    def test_unknown_is_not_good(self):
        der = rd("ghost.der")
        self.assertEqual(check(der, GHOST, CA, issued_at(der))[0], "UNKNOWN")

    def test_signer_without_ocsp_signing_eku(self):
        der = rd("noeku.der")
        with self.assertRaisesRegex(Rejected, "OCSPSigning"):
            check(der, REVOKED, CA, issued_at(der))

    def test_answer_for_another_certificate(self):
        der = rd("good.der")
        with self.assertRaisesRegex(Rejected, "묻지 않은"):
            check(der, REVOKED, CA, issued_at(der))

    def test_stale_after_next_update(self):
        der = rd("good.der")
        later = issued_at(der) + datetime.timedelta(hours=1)
        with self.assertRaisesRegex(Rejected, "nextUpdate가 지난"):
            check(der, GOOD, CA, later)

    def test_replayed_response_with_other_nonce(self):
        der = rd("nonce.der")
        with self.assertRaisesRegex(Rejected, "nonce"):
            check(der, GOOD, CA, issued_at(der), nonce=b"\x00" * 16)

    def test_tampered_signature(self):
        der = bytearray(rd("good.der"))
        resp = ocsp.load_der_ocsp_response(bytes(der))
        i = bytes(der).find(resp.signature)
        der[i + len(resp.signature) - 1] ^= 1
        with self.assertRaisesRegex(Rejected, "서명"):
            check(bytes(der), GOOD, CA, issued_at(bytes(der)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
