from pathlib import Path
import subprocess
import sys
import unittest


class InteroperabilityTests(unittest.TestCase):
    def run_lab(self, filename):
        result = subprocess.run(
            [sys.executable, str(Path(__file__).with_name(filename))],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(result.stdout.strip())

    def test_key_formats(self):
        self.run_lab("key_formats.py")

    def test_cms_signatures(self):
        self.run_lab("cms_signatures.py")

    def test_certificate_policy(self):
        self.run_lab("certificate_policy.py")

    def test_pkcs12_identity(self):
        self.run_lab("pkcs12_identity.py")

    def test_dh_agreement(self):
        self.run_lab("dh_agreement.py")


if __name__ == "__main__":
    unittest.main(verbosity=2)
