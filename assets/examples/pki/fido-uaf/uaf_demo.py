"""FIDO UAF 1.2 흐름을 소프트웨어 인증기와 서버로 재현하는 학습용 예제.

TLV 태그 값과 구조는 FIDO UAF Authenticator Commands v1.2(2020-10-20)와
FIDO Registry of Predefined Values를 따른다. 단, 다음은 단순화했다.
- UAF 메시지 JSON(RegistrationRequest 등)은 필요한 필드만 쓴다.
- ASM·클라이언트·인증기를 한 프로세스의 함수로 합쳤다.
- Trusted Facet List는 HTTPS로 가져오지 않고 메모리의 JSON을 쓴다.
- 메타데이터는 MDS BLOB 대신 AAID별 루트 인증서 사전이다.
실제 서비스에서는 인증받은 UAF 서버·클라이언트 구현을 쓴다.
"""
import base64
import datetime
import hashlib
import json
import os
import struct

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import (
    decode_dss_signature, encode_dss_signature)
from cryptography.x509.oid import NameOID

# --- 태그 (UAF Registry v1.2 4.1절, Authenticator Commands v1.2) ---
TAG_UAFV1_REG_ASSERTION = 0x3E01
TAG_UAFV1_AUTH_ASSERTION = 0x3E02
TAG_UAFV1_KRD = 0x3E03
TAG_UAFV1_SIGNED_DATA = 0x3E04
TAG_ATTESTATION_BASIC_FULL = 0x3E07
TAG_ATTESTATION_BASIC_SURROGATE = 0x3E08
TAG_ATTESTATION_CERT = 0x2E05
TAG_SIGNATURE = 0x2E06
TAG_KEYID = 0x2E09
TAG_FINAL_CHALLENGE_HASH = 0x2E0A
TAG_AAID = 0x2E0B
TAG_PUB_KEY = 0x2E0C
TAG_COUNTERS = 0x2E0D
TAG_ASSERTION_INFO = 0x2E0E
TAG_AUTHENTICATOR_NONCE = 0x2E0F
TAG_TRANSACTION_CONTENT_HASH = 0x2E10
TAG_NAMES = {v: k for k, v in globals().items() if k.startswith("TAG_") and isinstance(v, int)}

# --- FIDO Registry of Predefined Values ---
ALG_SIGN_SECP256R1_ECDSA_SHA256_RAW = 0x0001  # r||s 64바이트
ALG_KEY_ECC_X962_RAW = 0x0100                 # 0x04||x||y 65바이트


class UafError(Exception):
    pass


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64u(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


# ---------------- TLV ----------------
def tlv(tag: int, value: bytes) -> bytes:
    """태그 2바이트, 길이 2바이트, 모두 little-endian."""
    return struct.pack("<HH", tag, len(value)) + value


def parse_tlv(data: bytes) -> list:
    """(tag, value, 원본바이트) 목록. 원본바이트는 서명 검증에 쓴다."""
    items, i = [], 0
    while i < len(data):
        if i + 4 > len(data):
            raise UafError("TLV 헤더가 잘렸다")
        tag, length = struct.unpack_from("<HH", data, i)
        end = i + 4 + length
        if end > len(data):
            raise UafError(f"TLV 길이 초과: tag=0x{tag:04X}")
        items.append((tag, data[i + 4:end], data[i:end]))
        i = end
    return items


def tlv_map(data: bytes) -> dict:
    out = {}
    for tag, value, raw in parse_tlv(data):
        out.setdefault(tag, []).append((value, raw))
    return out


def dump_tlv(data: bytes, depth: int = 0) -> None:
    for tag, value, _ in parse_tlv(data):
        name = TAG_NAMES.get(tag, f"0x{tag:04X}")
        print(f"{'  ' * depth}{name} (0x{tag:04X}) {len(value)}바이트")
        if tag in (TAG_UAFV1_REG_ASSERTION, TAG_UAFV1_KRD, TAG_UAFV1_AUTH_ASSERTION,
                   TAG_UAFV1_SIGNED_DATA, TAG_ATTESTATION_BASIC_FULL,
                   TAG_ATTESTATION_BASIC_SURROGATE):
            dump_tlv(value, depth + 1)


# ------------- 서명 인코딩 -------------
def sign_raw(key: ec.EllipticCurvePrivateKey, data: bytes) -> bytes:
    r, s = decode_dss_signature(key.sign(data, ec.ECDSA(hashes.SHA256())))
    return r.to_bytes(32, "big") + s.to_bytes(32, "big")


def verify_raw(pub: ec.EllipticCurvePublicKey, sig: bytes, data: bytes) -> None:
    if len(sig) != 64:
        raise UafError("RAW 서명 길이가 64가 아니다")
    der = encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big"))
    pub.verify(der, data, ec.ECDSA(hashes.SHA256()))


def pub_raw(key) -> bytes:
    return key.public_key().public_bytes(serialization.Encoding.X962,
                                         serialization.PublicFormat.UncompressedPoint)


# ------------- 시험용 증명(attestation) PKI -------------
def make_cert(subject_cn, subject_key, issuer_cn, issuer_key, ca: bool):
    now = datetime.datetime.now(datetime.timezone.utc)
    return (x509.CertificateBuilder()
            .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, subject_cn)]))
            .issuer_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, issuer_cn)]))
            .public_key(subject_key.public_key())
            .serial_number(1)  # 길이를 일정하게 하려고 고정. 실제 CA는 난수를 쓴다
            .not_valid_before(now - datetime.timedelta(minutes=1))
            .not_valid_after(now + datetime.timedelta(days=1))
            .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
            .sign(issuer_key, hashes.SHA256()))


# ---------------- 인증기 (ASM 포함) ----------------
class SoftAuthenticator:
    """UAF 인증기 흉내. 실제로는 TEE·보안 요소 안에서 돈다."""

    def __init__(self, aaid: str, att_key, att_cert_der: bytes):
        self.aaid = aaid
        self.att_key = att_key
        self.att_cert_der = att_cert_der
        self.sign_counter = 0
        self.reg_counter = 0
        self.keys = {}  # (appID, keyID) -> 개인 키

    def _info(self, mode: int) -> bytes:
        # authenticatorVersion 2, authenticationMode 1, sigAlg 2, pubKeyAlg 2 (little-endian)
        return struct.pack("<HBHH", 1, mode, ALG_SIGN_SECP256R1_ECDSA_SHA256_RAW,
                           ALG_KEY_ECC_X962_RAW)

    def register(self, app_id: str, fch: bytes) -> bytes:
        ukey = ec.generate_private_key(ec.SECP256R1())
        key_id = os.urandom(32)
        self.keys[(app_id, key_id)] = ukey
        self.reg_counter += 1
        krd_body = (tlv(TAG_AAID, self.aaid.encode())
                    + tlv(TAG_ASSERTION_INFO, self._info(0x01))
                    + tlv(TAG_FINAL_CHALLENGE_HASH, fch)
                    + tlv(TAG_KEYID, key_id)
                    + tlv(TAG_COUNTERS, struct.pack("<II", self.sign_counter, self.reg_counter))
                    + tlv(TAG_PUB_KEY, pub_raw(ukey)))
        krd = tlv(TAG_UAFV1_KRD, krd_body)
        # Basic Full: 증명 개인 키로 KRD 전체(태그·길이 포함)에 서명
        att = tlv(TAG_ATTESTATION_BASIC_FULL,
                  tlv(TAG_SIGNATURE, sign_raw(self.att_key, krd))
                  + tlv(TAG_ATTESTATION_CERT, self.att_cert_der))
        return tlv(TAG_UAFV1_REG_ASSERTION, krd + att)

    def sign(self, app_id: str, key_id: bytes, fch: bytes, transaction: bytes | None = None) -> bytes:
        ukey = self.keys.get((app_id, key_id))
        if ukey is None:
            raise UafError("인증기 거부: 해당 appID·keyID 등록이 없다")
        self.sign_counter += 1
        mode = 0x02 if transaction is not None else 0x01
        tc_hash = hashlib.sha256(transaction).digest() if transaction is not None else b""
        signed = tlv(TAG_UAFV1_SIGNED_DATA,
                     tlv(TAG_AAID, self.aaid.encode())
                     + tlv(TAG_ASSERTION_INFO, self._info(mode))
                     + tlv(TAG_AUTHENTICATOR_NONCE, os.urandom(8))
                     + tlv(TAG_FINAL_CHALLENGE_HASH, fch)
                     + tlv(TAG_TRANSACTION_CONTENT_HASH, tc_hash)
                     + tlv(TAG_KEYID, key_id)
                     + tlv(TAG_COUNTERS, struct.pack("<I", self.sign_counter)))
        return tlv(TAG_UAFV1_AUTH_ASSERTION, signed + tlv(TAG_SIGNATURE, sign_raw(ukey, signed)))

    def deregister(self, app_id: str, key_id: bytes) -> None:
        self.keys.pop((app_id, key_id), None)


# ---------------- FIDO 클라이언트 ----------------
class FidoClient:
    def __init__(self, facet_id: str, authenticator: SoftAuthenticator, trusted_facets_json: str):
        self.facet_id = facet_id
        self.authnr = authenticator
        self.trusted_facets_json = trusted_facets_json  # 실제로는 AppID URL에서 HTTPS로 받는다

    def _check_facet(self, app_id: str) -> None:
        doc = json.loads(self.trusted_facets_json)
        ids = [i for entry in doc["trustedFacets"] if entry["version"]["major"] == 1
               for i in entry["ids"]]
        if self.facet_id not in ids:
            raise UafError(f"클라이언트 거부: FacetID {self.facet_id} 가 AppID의 신뢰 목록에 없다")

    def _fc_params(self, app_id: str, challenge: str) -> tuple[str, bytes]:
        fcp = {"appID": app_id, "challenge": challenge, "facetID": self.facet_id,
               "channelBinding": {}}
        fc_params = b64u(json.dumps(fcp, separators=(",", ":")).encode())
        return fc_params, hashlib.sha256(fc_params.encode()).digest()

    def register(self, req: dict) -> dict:
        app_id = req["header"]["appID"]
        self._check_facet(app_id)
        fc_params, fch = self._fc_params(app_id, req["challenge"])
        assertion = self.authnr.register(app_id, fch)
        return {"header": req["header"], "fcParams": fc_params,
                "assertions": [{"assertionScheme": "UAFV1TLV", "assertion": b64u(assertion)}]}

    def authenticate(self, req: dict, key_id: bytes, transaction: bytes | None = None) -> dict:
        app_id = req["header"]["appID"]
        self._check_facet(app_id)
        fc_params, fch = self._fc_params(app_id, req["challenge"])
        assertion = self.authnr.sign(app_id, key_id, fch, transaction)
        return {"header": req["header"], "fcParams": fc_params,
                "assertions": [{"assertionScheme": "UAFV1TLV", "assertion": b64u(assertion)}]}


# ---------------- FIDO 서버 ----------------
class UafServer:
    def __init__(self, app_id: str, trusted_facets: list[str], metadata_roots: dict, policy: dict):
        self.app_id = app_id
        self.trusted_facets = trusted_facets
        self.metadata_roots = metadata_roots  # AAID -> 루트 인증서
        self.policy = policy
        self.challenges = {}  # challenge -> 용도
        self.registrations = {}  # keyID -> {aaid, pub, signCounter}
        self.transactions = {}

    def _header(self, op: str) -> dict:
        return {"upv": {"major": 1, "minor": 2}, "op": op, "appID": self.app_id}

    def _new_challenge(self, purpose: str) -> str:
        c = b64u(os.urandom(32))
        self.challenges[c] = purpose
        return c

    def registration_request(self) -> dict:
        return {"header": self._header("Reg"), "challenge": self._new_challenge("Reg"),
                "username": "demo-user", "policy": self.policy}

    def authentication_request(self, transaction_text: str | None = None) -> dict:
        req = {"header": self._header("Auth"), "challenge": self._new_challenge("Auth")}
        if transaction_text is not None:
            req["transaction"] = [{"contentType": "text/plain",
                                   "content": b64u(transaction_text.encode())}]
            self.transactions[req["challenge"]] = transaction_text.encode()
        return req

    def deregistration_request(self, aaid: str, key_id: bytes) -> dict:
        self.registrations.pop(key_id, None)
        return {"header": self._header("Dereg"),
                "authenticators": [{"aaid": aaid, "keyID": b64u(key_id)}]}

    def _check_fc(self, resp: dict, purpose: str) -> tuple[dict, bytes]:
        fcp = json.loads(unb64u(resp["fcParams"]))
        if fcp["appID"] != self.app_id:
            raise UafError("서버 거부: appID 불일치")
        if fcp["facetID"] not in self.trusted_facets:
            raise UafError(f"서버 거부: 신뢰하지 않는 FacetID {fcp['facetID']}")
        if self.challenges.pop(fcp["challenge"], None) != purpose:
            raise UafError("서버 거부: 발급하지 않았거나 이미 쓴 챌린지")
        return fcp, hashlib.sha256(resp["fcParams"].encode()).digest()

    def _check_policy(self, aaid: str) -> None:
        if any(m.get("aaid") and aaid in m["aaid"] for m in self.policy.get("disallowed", [])):
            raise UafError(f"서버 거부: 정책이 금지한 AAID {aaid}")
        accepted = [aaid in m.get("aaid", []) for group in self.policy["accepted"] for m in group]
        if not any(accepted):
            raise UafError(f"서버 거부: 정책이 허용하지 않은 AAID {aaid}")

    def finish_registration(self, resp: dict) -> bytes:
        _, fch = self._check_fc(resp, "Reg")
        top = tlv_map(unb64u(resp["assertions"][0]["assertion"]))
        reg = tlv_map(top[TAG_UAFV1_REG_ASSERTION][0][0])
        krd_value, krd_raw = reg[TAG_UAFV1_KRD][0]
        krd = tlv_map(krd_value)
        aaid = krd[TAG_AAID][0][0].decode()
        self._check_policy(aaid)
        if krd[TAG_FINAL_CHALLENGE_HASH][0][0] != fch:
            raise UafError("서버 거부: FinalChallengeHash 불일치")
        att = tlv_map(reg[TAG_ATTESTATION_BASIC_FULL][0][0])
        cert = x509.load_der_x509_certificate(att[TAG_ATTESTATION_CERT][0][0])
        root = self.metadata_roots.get(aaid)
        if root is None:
            raise UafError("서버 거부: 메타데이터에 없는 AAID")
        try:
            cert.verify_directly_issued_by(root)  # 증명 인증서가 메타데이터 루트에서 나왔나
        except (InvalidSignature, ValueError, TypeError):
            raise UafError("서버 거부: 증명 인증서가 메타데이터의 루트로 이어지지 않는다")
        try:
            verify_raw(cert.public_key(), att[TAG_SIGNATURE][0][0], krd_raw)
        except InvalidSignature:
            raise UafError("서버 거부: KRD에 대한 증명 서명 검증 실패")
        sign_counter, reg_counter = struct.unpack("<II", krd[TAG_COUNTERS][0][0])
        key_id = krd[TAG_KEYID][0][0]
        pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), krd[TAG_PUB_KEY][0][0])
        self.registrations[key_id] = {"aaid": aaid, "pub": pub, "signCounter": sign_counter}
        print(f"  AAID={aaid} keyID={len(key_id)}바이트 signCounter={sign_counter} regCounter={reg_counter}")
        return key_id

    def finish_authentication(self, resp: dict) -> str:
        fcp, fch = self._check_fc(resp, "Auth")
        top = tlv_map(unb64u(resp["assertions"][0]["assertion"]))
        auth = tlv_map(top[TAG_UAFV1_AUTH_ASSERTION][0][0])
        sd_value, sd_raw = auth[TAG_UAFV1_SIGNED_DATA][0]
        sd = tlv_map(sd_value)
        key_id = sd[TAG_KEYID][0][0]
        reg = self.registrations.get(key_id)
        if reg is None:
            raise UafError("서버 거부: 등록되지 않은 keyID")
        if sd[TAG_FINAL_CHALLENGE_HASH][0][0] != fch:
            raise UafError("서버 거부: FinalChallengeHash 불일치")
        try:
            verify_raw(reg["pub"], auth[TAG_SIGNATURE][0][0], sd_raw)
        except InvalidSignature:
            raise UafError("서버 거부: 서명 검증 실패")
        _, mode, _, _ = struct.unpack("<HBHH", sd[TAG_ASSERTION_INFO][0][0])
        expected_tx = self.transactions.pop(fcp["challenge"], None)
        if expected_tx is not None:
            if mode != 0x02 or sd[TAG_TRANSACTION_CONTENT_HASH][0][0] != hashlib.sha256(expected_tx).digest():
                raise UafError("서버 거부: 거래 내용 해시 불일치")
        (counter,) = struct.unpack("<I", sd[TAG_COUNTERS][0][0])
        if counter <= reg["signCounter"]:
            raise UafError(f"서버 거부: 카운터 역행 {counter} <= {reg['signCounter']} (복제 의심)")
        reg["signCounter"] = counter
        return f"성공 mode=0x{mode:02X} signCounter={counter}"


def attempt(label: str, fn) -> None:
    try:
        print(f"{label}: {fn()}")
    except UafError as e:
        print(f"{label}: {e}")


def main() -> None:
    app_id = "https://login.example.com/trusted-facets.json"
    trusted_facets_json = json.dumps({"trustedFacets": [{
        "version": {"major": 1, "minor": 2},
        "ids": ["https://login.example.com",
                "ios:bundle-id:com.example.bank",
                "android:apk-key-hash-sha256:REPLACE_WITH_REAL_HASH"]}]})
    trusted = json.loads(trusted_facets_json)["trustedFacets"][0]["ids"]

    # 제조사 루트 -> 증명 인증서 (Basic Full)
    aaid = "FFFF#0001"
    root_key = ec.generate_private_key(ec.SECP256R1())
    root = make_cert("Demo Attestation Root", root_key, "Demo Attestation Root", root_key, True)
    att_key = ec.generate_private_key(ec.SECP256R1())
    att_cert = make_cert("Demo UAF Authenticator", att_key, "Demo Attestation Root", root_key, False)
    att_der = att_cert.public_bytes(serialization.Encoding.DER)

    policy = {"accepted": [[{"aaid": [aaid]}]], "disallowed": [{"aaid": ["FFFF#0BAD"]}]}
    server = UafServer(app_id, trusted, {aaid: root}, policy)
    authnr = SoftAuthenticator(aaid, att_key, att_der)
    client = FidoClient("ios:bundle-id:com.example.bank", authnr, trusted_facets_json)

    print("== 1. 등록 (Reg) ==")
    req = server.registration_request()
    print(f"header.op={req['header']['op']} upv={req['header']['upv']['major']}.{req['header']['upv']['minor']} 챌린지={len(unb64u(req['challenge']))}바이트")
    resp = client.register(req)
    raw = unb64u(resp["assertions"][0]["assertion"])
    print(f"등록 어서션 {len(raw)}바이트, TLV 구조:")
    dump_tlv(raw, 1)
    key_id = server.finish_registration(resp)
    print("등록 결과: 성공")

    print("\n== 2. 인증 (Auth) ==")
    attempt("정상 인증", lambda: server.finish_authentication(
        client.authenticate(server.authentication_request(), key_id)))
    attempt("두 번째 인증", lambda: server.finish_authentication(
        client.authenticate(server.authentication_request(), key_id)))

    print("\n== 3. 거래 확인 (Auth + transaction) ==")
    text = "받는 분: 홍길동, 금액: 100,000원"
    attempt("표시된 내용 그대로 서명", lambda: server.finish_authentication(
        client.authenticate(server.authentication_request(text), key_id, text.encode())))
    attempt("다른 내용에 서명", lambda: server.finish_authentication(
        client.authenticate(server.authentication_request(text), key_id,
                            "받는 분: 공격자, 금액: 9,000,000원".encode())))

    print("\n== 4. 실패 사례 ==")
    phishing = FidoClient("https://login.example.com.evil.test", authnr, trusted_facets_json)
    attempt("목록에 없는 FacetID (클라이언트 검사)", lambda: phishing.authenticate(
        server.authentication_request(), key_id))

    def forged_facet():
        req = server.authentication_request()
        resp = client.authenticate(req, key_id)
        fcp = json.loads(unb64u(resp["fcParams"]))
        fcp["facetID"] = "https://evil.test"
        resp["fcParams"] = b64u(json.dumps(fcp, separators=(",", ":")).encode())
        return server.finish_authentication(resp)
    attempt("fcParams의 FacetID 바꿔치기 (서버 검사)", forged_facet)

    def replay():
        req = server.authentication_request()
        resp = client.authenticate(req, key_id)
        server.finish_authentication(resp)
        return server.finish_authentication(resp)
    attempt("같은 응답 재전송", replay)

    def rollback():
        authnr.sign_counter -= 2  # 이전 상태로 복제된 인증기를 흉내
        return server.finish_authentication(client.authenticate(server.authentication_request(), key_id))
    attempt("카운터 역행", rollback)
    authnr.sign_counter += 10

    def bad_sig():
        resp = client.authenticate(server.authentication_request(), key_id)
        raw = bytearray(unb64u(resp["assertions"][0]["assertion"]))
        raw[-1] ^= 0x01  # 마지막 바이트 = TAG_SIGNATURE의 s 끝
        resp["assertions"][0]["assertion"] = b64u(bytes(raw))
        return server.finish_authentication(resp)
    attempt("서명 1비트 변조", bad_sig)

    def bad_policy():
        bad = SoftAuthenticator("FFFF#0BAD", att_key, att_der)
        return server.finish_registration(
            FidoClient("https://login.example.com", bad, trusted_facets_json).register(
                server.registration_request()))
    attempt("정책이 금지한 AAID 등록", bad_policy)

    def bad_attestation():
        rogue_root_key = ec.generate_private_key(ec.SECP256R1())
        rogue_key = ec.generate_private_key(ec.SECP256R1())
        rogue_cert = make_cert("Rogue", rogue_key, "Demo Attestation Root", rogue_root_key, False)
        rogue = SoftAuthenticator(aaid, rogue_key, rogue_cert.public_bytes(serialization.Encoding.DER))
        return server.finish_registration(
            FidoClient("https://login.example.com", rogue, trusted_facets_json).register(
                server.registration_request()))
    attempt("메타데이터 루트와 이어지지 않는 증명", bad_attestation)

    print("\n== 5. 등록 해제 (Dereg) ==")
    dereg = server.deregistration_request(aaid, key_id)
    print(f"header.op={dereg['header']['op']} 대상 AAID={dereg['authenticators'][0]['aaid']}")
    authnr.deregister(app_id, key_id)
    attempt("해제 후 인증", lambda: server.finish_authentication(
        client.authenticate(server.authentication_request(), key_id)))


if __name__ == "__main__":
    main()
