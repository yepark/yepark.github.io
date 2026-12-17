"""MDM 푸시 인증서 요청(서명된 CSR plist)과 ADE 서버 토큰 흐름을 로컬에서 흉내 내는 예제.

주의
- 벤더 인증서, WWDR 중간 인증서, Apple 루트, Apple이 발급한 푸시 인증서, ABM 서버 토큰은
  모두 이 스크립트가 직접 만든 '모형(stand-in)'이다. 진짜 Apple 인증서가 아니다.
- 아무것도 Apple로 보내지 않는다. 네트워크를 쓰지 않는다.
- plist 형식과 서명 절차는 Apple 문서
  "Setting up push notifications for your device management customers"를,
  서버 토큰 형식은 "Examining server tokens"를 따랐다.
"""
from __future__ import annotations

import base64
import datetime as dt
import json
import os
import plistlib
import sys

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import pkcs7
from cryptography.x509.oid import NameOID

OUT = sys.argv[1] if len(sys.argv) > 1 else "out"
NOW = dt.datetime(2026, 12, 17, tzinfo=dt.timezone.utc)  # 출력이 매번 같도록 고정한 '오늘'


def save(name: str, data: bytes) -> None:
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "wb") as f:
        f.write(data)


def new_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def name(cn: str, uid: str | None = None) -> x509.Name:
    attrs = [x509.NameAttribute(NameOID.COMMON_NAME, cn)]
    if uid:
        attrs.insert(0, x509.NameAttribute(NameOID.USER_ID, uid))
    return x509.Name(attrs)


def make_cert(subject, subject_key, issuer, issuer_key, *, ca: bool, days: int = 365):
    b = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(subject_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(NOW)
        .not_valid_after(NOW + dt.timedelta(days=days))
        .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
    )
    return b.sign(issuer_key, hashes.SHA256())


def pem(cert: x509.Certificate) -> bytes:
    return cert.public_bytes(serialization.Encoding.PEM)


def same_key(a, b) -> bool:
    f = serialization.PublicFormat.SubjectPublicKeyInfo
    e = serialization.Encoding.DER
    return a.public_bytes(e, f) == b.public_bytes(e, f)


def topic_of(cert: x509.Certificate) -> str:
    return cert.subject.get_attributes_for_oid(NameOID.USER_ID)[0].value


# ---------------------------------------------------------------- 1. 고객
print("== 1. 고객: 키와 CSR 만들기 (고객 MDM 인스턴스 안에서) ==")
customer_key = new_key()
csr = (
    x509.CertificateSigningRequestBuilder()
    .subject_name(name("Example Org MDM Push"))
    .sign(customer_key, hashes.SHA256())
)
csr_der = csr.public_bytes(serialization.Encoding.DER)
save("customer_push.key", customer_key.private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption()))
save("customer.csr.der", csr_der)
print("CSR DER 길이:", len(csr_der), "바이트")
print("CSR 서명 해시:", csr.signature_hash_algorithm.name)
print("CSR 자체 서명 유효:", csr.is_signature_valid)
print("개인 키는 고객 쪽에만 저장: customer_push.key")

# ---------------------------------------------------------------- 2. 벤더
print("\n== 2. 벤더: CSR에 서명하고 요청 plist 만들기 (모형 인증서 사용) ==")
root_key, wwdr_key, vendor_key = new_key(), new_key(), new_key()
root = make_cert(name("STAND-IN Apple Root CA"), root_key,
                 name("STAND-IN Apple Root CA"), root_key, ca=True, days=3650)
wwdr = make_cert(name("STAND-IN WWDR CA G3"), wwdr_key,
                 root.subject, root_key, ca=True, days=1825)
vendor = make_cert(name("STAND-IN MDM Vendor: Example Vendor"), vendor_key,
                   wwdr.subject, wwdr_key, ca=False)

# Apple 문서 1~4단계: DER CSR을 SHA256WithRSA로 서명하고, 서명과 CSR을 각각 Base64로
signature = vendor_key.sign(csr_der, padding.PKCS1v15(), hashes.SHA256())
chain_pem = pem(vendor) + pem(wwdr) + pem(root)  # 벤더 → WWDR → 루트, 루트까지 포함
request = {
    "PushCertRequestCSR": base64.b64encode(csr_der).decode(),
    "PushCertCertificateChain": chain_pem.decode(),
    "PushCertSignature": base64.b64encode(signature).decode(),
}
# 5단계: plist를 만들고 다시 Base64로
plist_xml = plistlib.dumps(request, fmt=plistlib.FMT_XML)
upload = base64.b64encode(plist_xml)
save("push_cert_request.plist", plist_xml)
save("push_cert_request.b64", upload)
print("서명 길이:", len(signature), "바이트 (RSA-2048)")
print("체인 인증서 수:", chain_pem.count(b"BEGIN CERTIFICATE"))
print("plist 키:", list(request))
print("plist XML 길이:", len(plist_xml), "바이트, Base64 업로드 파일 길이:", len(upload), "바이트")
print("업로드 파일 앞부분:", upload[:24].decode(), "...")


# ---------------------------------------------------------------- 3. 포털 쪽 검사
def portal_check(blob: bytes) -> list[tuple[str, bool]]:
    """포털이 할 법한 검사를 순서대로. 실제 포털의 내부 동작은 공개돼 있지 않다."""
    results = []
    req = plistlib.loads(base64.b64decode(blob))
    results.append(("세 키가 모두 있다", set(req) == {
        "PushCertRequestCSR", "PushCertCertificateChain", "PushCertSignature"}))
    der = base64.b64decode(req["PushCertRequestCSR"])
    c = x509.load_der_x509_csr(der)
    results.append(("CSR 자체 서명이 유효하다", c.is_signature_valid))
    results.append(("CSR 서명이 SHA-2 계열이다 (SHA-1은 거부)",
                    c.signature_hash_algorithm.name.startswith("sha") and
                    c.signature_hash_algorithm.name != "sha1"))
    blocks = req["PushCertCertificateChain"].encode()
    lines_ok = all(len(l) <= 64 for l in blocks.splitlines())
    results.append(("체인 PEM 줄이 모두 64자 이하다", lines_ok))
    certs = x509.load_pem_x509_certificates(blocks)
    link_ok = True
    for child, parent in zip(certs, certs[1:]):
        try:
            child.verify_directly_issued_by(parent)
        except (ValueError, InvalidSignature):
            link_ok = False
    try:
        certs[-1].verify_directly_issued_by(certs[-1])
        root_self = True
    except (ValueError, InvalidSignature):
        root_self = False
    results.append(("체인이 벤더→중간→루트로 이어지고 루트가 자체 서명이다", link_ok and root_self))
    try:
        certs[0].public_key().verify(base64.b64decode(req["PushCertSignature"]),
                                     der, padding.PKCS1v15(), hashes.SHA256())
        sig_ok = True
    except InvalidSignature:
        sig_ok = False
    results.append(("PushCertSignature가 벤더 공개 키로 검증된다", sig_ok))
    return results


def show(results):
    for label, ok in results:
        print(f"  [{'통과' if ok else '실패'}] {label}")
    print("  => 결과:", "받아들임" if all(ok for _, ok in results) else "거부")


print("\n== 3. 포털처럼 검사하기 (정상 요청) ==")
show(portal_check(upload))

print("\n== 3-1. 변조: CSR 한 바이트를 바꾼 요청 ==")
bad = dict(request)
tampered = bytearray(csr_der)
tampered[-1] ^= 0x01  # CSR 끝(서명 부분) 한 비트 뒤집기
bad["PushCertRequestCSR"] = base64.b64encode(bytes(tampered)).decode()
show(portal_check(base64.b64encode(plistlib.dumps(bad))))

print("\n== 3-2. SHA-1로 서명한 CSR ==")
try:
    sha1_csr = (x509.CertificateSigningRequestBuilder()
                .subject_name(name("Example Org MDM Push"))
                .sign(customer_key, hashes.SHA1()))
    der1 = sha1_csr.public_bytes(serialization.Encoding.DER)
    r1 = dict(request,
              PushCertRequestCSR=base64.b64encode(der1).decode(),
              PushCertSignature=base64.b64encode(
                  vendor_key.sign(der1, padding.PKCS1v15(), hashes.SHA256())).decode())
    show(portal_check(base64.b64encode(plistlib.dumps(r1))))
except Exception as e:  # cryptography가 SHA-1 CSR 서명 자체를 막는 경우
    print("  이 라이브러리에서 SHA-1 CSR을 만들 수 없음:", type(e).__name__)

print("\n== 3-3. 체인에서 루트를 뺀 요청 ==")
r2 = dict(request, PushCertCertificateChain=(pem(vendor) + pem(wwdr)).decode())
show(portal_check(base64.b64encode(plistlib.dumps(r2))))

# ---------------------------------------------------------------- 4. 발급된 인증서 받기
print("\n== 4. 고객: 발급된 푸시 인증서 확인 (Apple 발급 인증서의 모형) ==")
apple_ca_key = new_key()
apple_ca = make_cert(name("STAND-IN Apple Application Integration CA"), apple_ca_key,
                     name("STAND-IN Apple Application Integration CA"), apple_ca_key,
                     ca=True, days=3650)
TOPIC = "com.apple.mgmt.External.00000000-1111-2222-3333-444444444444"
push_cert = make_cert(name("STAND-IN MDM Push Certificate", uid=TOPIC),
                      customer_key, apple_ca.subject, apple_ca_key, ca=False)
save("MDM_Example_Certificate.pem", pem(push_cert))
print("인증서 공개 키 == 고객 CSR 키:", same_key(push_cert.public_key(), customer_key.public_key()))
print("subject UID(토픽):", topic_of(push_cert))
print("토픽 접두사 com.apple.mgmt. 확인:", topic_of(push_cert).startswith("com.apple.mgmt."))
print("만료일:", push_cert.not_valid_after_utc.date(),
      "남은 날:", (push_cert.not_valid_after_utc - NOW).days)

# ---------------------------------------------------------------- 5. 갱신 판단
print("\n== 5. 1년 뒤: 갱신(Renew)과 새로 만들기(Create)의 차이 ==")
enrolled_topic = topic_of(push_cert)  # 기기들의 MDM 프로파일 Topic에 이미 들어간 값
renew_key = new_key()
renewed = make_cert(name("STAND-IN MDM Push Certificate", uid=TOPIC),
                    renew_key, apple_ca.subject, apple_ca_key, ca=False)
created = make_cert(name("STAND-IN MDM Push Certificate",
                         uid="com.apple.mgmt.External.55555555-6666-7777-8888-999999999999"),
                    renew_key, apple_ca.subject, apple_ca_key, ca=False)
for label, c in (("Renew로 받은 인증서", renewed), ("Create로 받은 인증서", created)):
    same = topic_of(c) == enrolled_topic
    print(f"  {label}: 토픽 {'같음' if same else '다름'} ->",
          "교체해도 기존 기기에 푸시가 간다" if same else "교체하면 기존 기기에 푸시가 안 간다. 올리지 말 것")

# ---------------------------------------------------------------- 6. ABM 서버 토큰
print("\n== 6. ABM: 서버 공개 키 올리기와 서버 토큰(.p7m) 열기 (토큰은 모형) ==")
server_key = new_key()
server_cert = make_cert(name("Example MDM DEP"), server_key,
                        name("Example MDM DEP"), server_key, ca=False)
save("dep_public_key.pem", pem(server_cert))
print("ABM에 올릴 파일: dep_public_key.pem (", len(pem(server_cert)), "바이트, 개인 키는 서버에만 )")

fake_token = json.dumps({
    "consumer_key": "CK_stand-in",
    "consumer_secret": "CS_stand-in",
    "access_token": "AT_stand-in",
    "access_secret": "AS_stand-in",
    "access_token_expiry": "2027-12-17T00:00:00Z",
}, separators=(",", ":")).encode()
smime = (pkcs7.PKCS7EnvelopeBuilder().set_data(fake_token)
         .add_recipient(server_cert)
         .encrypt(serialization.Encoding.SMIME, []))
save("server_token.p7m", smime)
print("토큰 파일 첫 줄:", smime.splitlines()[0].decode())

plain = pkcs7.pkcs7_decrypt_smime(smime, server_cert, server_key, [])
body = plain.split(b"\r\n\r\n", 1)[-1] if b"\r\n\r\n" in plain else plain
token = json.loads(body)
print("복호화한 토큰 키:", list(token))
exp = dt.datetime.fromisoformat(token["access_token_expiry"].replace("Z", "+00:00"))
print("토큰 만료:", exp.date(), "남은 날:", (exp - NOW).days)

other_key = new_key()
other_cert = make_cert(name("Other server"), other_key, name("Other server"), other_key, ca=False)
try:
    pkcs7.pkcs7_decrypt_smime(smime, other_cert, other_key, [])
    print("다른 서버 키로 열기: 성공(예상 밖)")
except ValueError as e:
    print("다른 서버 키로 열기: 실패 ->", type(e).__name__)
