"""폐기 항목 수에 따라 CRL 크기가 얼마나 커지는지 잰다. P-256 CA, SHA-256 서명."""
import datetime
import os

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

key = ec.generate_private_key(ec.SECP256R1())
name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Study Revocation CA")])
now = datetime.datetime.now(datetime.timezone.utc)


def build(n, with_reason):
    b = (x509.CertificateRevocationListBuilder()
         .issuer_name(name).last_update(now).next_update(now + datetime.timedelta(days=7))
         .add_extension(x509.CRLNumber(1), critical=False))
    for i in range(n):
        e = (x509.RevokedCertificateBuilder()
             .serial_number(int.from_bytes(os.urandom(16), "big") >> 1)  # 공개 CA처럼 무작위 일련번호
             .revocation_date(now))
        if with_reason:
            e = e.add_extension(x509.CRLReason(x509.ReasonFlags.key_compromise), critical=False)
        b = b.add_revoked_certificate(e.build())
    return b.sign(key, hashes.SHA256())


base = len(build(0, False).public_bytes(serialization.Encoding.DER))
print(f"{'폐기 수':>8} {'사유 없음(B)':>12} {'사유 포함(B)':>12} {'항목당 증가(없음/포함)':>22}")
for n in (0, 1, 100, 1000, 10000, 100000):
    plain = len(build(n, False).public_bytes(serialization.Encoding.DER))
    full = len(build(n, True).public_bytes(serialization.Encoding.DER))
    per = f"{(plain - base) / n:.1f} / {(full - base) / n:.1f}" if n else "-"
    print(f"{n:>8} {plain:>12} {full:>12} {per:>22}")
