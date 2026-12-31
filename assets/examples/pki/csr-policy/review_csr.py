"""CA 쪽에서 CSR을 받았을 때 요청 내용을 정책과 비교한다.

정책(예시): 서버 인증서만 발급, 허용 도메인은 example.com과 www.example.com,
CA 권한·인증서 서명 용도는 거부, 모르는 확장은 거부.
python3 review_csr.py 파일.csr [...]
"""
import sys

import cryptography
from cryptography import x509
from cryptography.x509.oid import AttributeOID, ExtendedKeyUsageOID, ExtensionOID

ALLOWED_DNS = {"example.com", "www.example.com"}
KNOWN = {ExtensionOID.SUBJECT_ALTERNATIVE_NAME, ExtensionOID.BASIC_CONSTRAINTS,
         ExtensionOID.KEY_USAGE, ExtensionOID.EXTENDED_KEY_USAGE}


def review(path):
    csr = x509.load_pem_x509_csr(open(path, "rb").read())
    problems = []
    if not csr.is_signature_valid:
        problems.append("CSR 서명이 맞지 않음")
    for ext in csr.extensions:
        v = ext.value
        if ext.oid not in KNOWN:
            problems.append(f"모르는 확장 {ext.oid.dotted_string}")
        elif ext.oid == ExtensionOID.SUBJECT_ALTERNATIVE_NAME:
            for name in v.get_values_for_type(x509.DNSName):
                if name not in ALLOWED_DNS:
                    problems.append(f"SAN {name}: 검토하지 않은 도메인")
        elif ext.oid == ExtensionOID.BASIC_CONSTRAINTS and v.ca:
            problems.append("basicConstraints CA:TRUE 요청")
        elif ext.oid == ExtensionOID.KEY_USAGE and (v.key_cert_sign or v.crl_sign):
            problems.append("keyUsage에 keyCertSign/cRLSign 요청")
        elif ext.oid == ExtensionOID.EXTENDED_KEY_USAGE and list(v) != [ExtendedKeyUsageOID.SERVER_AUTH]:
            problems.append(f"EKU {[o._name for o in v]}")
    try:
        pw = csr.attributes.get_attribute_for_oid(AttributeOID.CHALLENGE_PASSWORD).value
        problems.append(f"challengePassword가 평문으로 들어 있음: {pw.decode() if isinstance(pw, bytes) else pw}")
    except x509.AttributeNotFound:
        pass
    print(f"== {path}  ({csr.subject.rfc4514_string()})")
    print("   " + ("발급 가능" if not problems else "거부"))
    for p in problems:
        print("   - " + p)


if __name__ == "__main__":
    print(f"cryptography {cryptography.__version__}")
    for f in sys.argv[1:]:
        review(f)
