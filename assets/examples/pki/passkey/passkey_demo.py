"""패스키(WebAuthn) 등록과 로그인을 한 파일에서 재현한다.

- SoftAuthenticator: 브라우저(클라이언트)와 인증기 역할을 함께 흉내 낸다.
  P-256 키를 만들고 clientDataJSON, authenticatorData, 서명을 규격 형식대로 만든다.
- RelyingParty: 최소한의 서버(RP) 검증기. challenge 발급, 등록 검증, 로그인 검증.
- 같은 데이터를 py_webauthn(webauthn 패키지)에도 넣어 결과를 비교한다.

학습용 예제다. 실제 서비스에서는 검증된 라이브러리를 쓰고,
challenge 저장·폐기와 계정 연결은 서버가 직접 책임진다.
"""
import base64
import hashlib
import io
import json
from importlib.metadata import version
import secrets

import cbor2
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

import webauthn
from webauthn.helpers.exceptions import (
    InvalidAuthenticationResponse,
    InvalidBackupFlags,
    InvalidRegistrationResponse,
)

RP_ID = "example.com"
ORIGIN = "https://example.com"
PHISHING_ORIGIN = "https://examp1e.com"  # l 대신 숫자 1

# authenticatorData flags 비트 (비트 0이 가장 낮은 비트)
UP, UV, BE, BS, AT, ED = 0x01, 0x04, 0x08, 0x10, 0x40, 0x80
FLAG_NAMES = [(UP, "UP"), (UV, "UV"), (BE, "BE"), (BS, "BS"), (AT, "AT"), (ED, "ED")]


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64u(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def flag_text(flags: int) -> str:
    on = [name for bit, name in FLAG_NAMES if flags & bit]
    return f"0x{flags:02x} ({' '.join(on)})"


def sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


# ---------------------------------------------------------------------------
# 클라이언트 + 인증기
# ---------------------------------------------------------------------------
class SoftAuthenticator:
    """synced=True면 동기화 패스키(BE·BS 켬, 카운터 0 고정),
    synced=False면 기기에 묶인 키(BE·BS 끔, 카운터 증가)처럼 동작한다."""

    def __init__(self, synced: bool = True, bad_backup_flags: bool = False):
        self.synced = synced
        self.bad_backup_flags = bad_backup_flags  # BS만 켜는 잘못된 인증기
        self.store = {}  # credential id -> 비밀 키와 메타데이터

    def _flags(self, uv: bool, extra: int = 0) -> int:
        flags = UP | extra
        if uv:
            flags |= UV
        if self.bad_backup_flags:
            flags |= BS
        elif self.synced:
            flags |= BE | BS
        return flags

    def create(self, options: dict, origin: str, rp_id_used: str | None = None,
               uv: bool = True) -> dict:
        # 1) 클라이언트가 clientDataJSON을 만든다. origin은 브라우저가 채운다.
        client_data = json.dumps({
            "type": "webauthn.create",
            "challenge": options["challenge"],
            "origin": origin,
            "crossOrigin": False,
        }, separators=(",", ":")).encode()

        # 2) 인증기가 키를 만들고 authenticatorData를 만든다.
        rp_id = rp_id_used or options["rp"]["id"]
        key = ec.generate_private_key(ec.SECP256R1())
        nums = key.public_key().public_numbers()
        cose_key = cbor2.dumps({1: 2, 3: -7, -1: 1,
                                -2: nums.x.to_bytes(32, "big"),
                                -3: nums.y.to_bytes(32, "big")})
        cred_id = secrets.token_bytes(16)
        attested = bytes(16) + len(cred_id).to_bytes(2, "big") + cred_id + cose_key
        auth_data = (sha256(rp_id.encode()) + bytes([self._flags(uv, AT)])
                     + (0).to_bytes(4, "big") + attested)

        # 3) attestation "none": 증명 서명 없이 authData만 담는다.
        att_obj = cbor2.dumps({"fmt": "none", "attStmt": {}, "authData": auth_data})

        self.store[cred_id] = {"key": key, "rp_id": rp_id, "counter": 0,
                               "user_id": unb64u(options["user"]["id"])}
        return {
            "id": b64u(cred_id), "rawId": b64u(cred_id), "type": "public-key",
            "response": {"clientDataJSON": b64u(client_data),
                         "attestationObject": b64u(att_obj)},
            "clientExtensionResults": {}, "authenticatorAttachment": "platform",
        }

    def get(self, options: dict, origin: str, uv: bool = True,
            rp_id_used: str | None = None) -> dict:
        # allowCredentials가 비어 있으면 인증기가 rpId로 자기 자격 증명을 찾는다(discoverable).
        rp_id = rp_id_used or options["rpId"]
        cred_id, entry = next((cid, e) for cid, e in self.store.items()
                              if e["rp_id"] in (rp_id, options["rpId"]))
        if not self.synced:
            entry["counter"] += 1
        client_data = json.dumps({
            "type": "webauthn.get",
            "challenge": options["challenge"],
            "origin": origin,
            "crossOrigin": False,
        }, separators=(",", ":")).encode()
        auth_data = (sha256(rp_id.encode()) + bytes([self._flags(uv)])
                     + entry["counter"].to_bytes(4, "big"))
        signature = entry["key"].sign(auth_data + sha256(client_data),
                                      ec.ECDSA(hashes.SHA256()))
        return {
            "id": b64u(cred_id), "rawId": b64u(cred_id), "type": "public-key",
            "response": {"clientDataJSON": b64u(client_data),
                         "authenticatorData": b64u(auth_data),
                         "signature": b64u(signature),
                         "userHandle": b64u(entry["user_id"])},
            "clientExtensionResults": {}, "authenticatorAttachment": "platform",
        }


# ---------------------------------------------------------------------------
# 서버(RP) 검증기
# ---------------------------------------------------------------------------
class VerifyError(Exception):
    pass


def parse_auth_data(data: bytes) -> dict:
    if len(data) < 37:
        raise VerifyError("authenticatorData가 37바이트보다 짧다")
    out = {"rp_id_hash": data[:32], "flags": data[32],
           "sign_count": int.from_bytes(data[33:37], "big")}
    if out["flags"] & AT:
        out["aaguid"] = data[37:53]
        n = int.from_bytes(data[53:55], "big")
        out["cred_id"] = data[55:55 + n]
        # COSE 키는 길이 필드가 없다. CBOR 객체 하나만 읽고 몇 바이트였는지 잰다.
        stream = io.BytesIO(data[55 + n:])
        out["cose_key"] = cbor2.CBORDecoder(stream).decode()
        out["cose_key_bytes"] = data[55 + n:55 + n + stream.tell()]
    return out


class RelyingParty:
    def __init__(self, rp_id: str, origin: str, require_uv: bool = True):
        self.rp_id, self.origin, self.require_uv = rp_id, origin, require_uv
        self.pending = {}      # challenge -> 용도 ("create" 또는 "get")
        self.credentials = {}  # credential id -> 저장 레코드

    # --- challenge는 한 번만 쓴다 ---
    def _new_challenge(self, purpose: str) -> str:
        challenge = b64u(secrets.token_bytes(32))
        self.pending[challenge] = purpose
        return challenge

    def _consume_challenge(self, client: dict, purpose: str) -> None:
        if self.pending.pop(client["challenge"], None) != purpose:
            raise VerifyError("발급하지 않았거나 이미 쓴 challenge")

    def _check_client_data(self, raw: bytes, expected_type: str) -> dict:
        client = json.loads(raw)
        if client.get("type") != expected_type:
            raise VerifyError(f"type이 {expected_type}가 아니다")
        self._consume_challenge(client, expected_type)
        if client.get("origin") != self.origin:
            raise VerifyError(f"origin 불일치: {client.get('origin')}")
        return client

    def _check_flags_and_rp(self, ad: dict) -> None:
        if ad["rp_id_hash"] != sha256(self.rp_id.encode()):
            raise VerifyError("rpIdHash 불일치")
        if not ad["flags"] & UP:
            raise VerifyError("UP(사용자 존재) 플래그 없음")
        if self.require_uv and not ad["flags"] & UV:
            raise VerifyError("UV(사용자 검증) 플래그 없음")
        if ad["flags"] & BS and not ad["flags"] & BE:
            raise VerifyError("BE 없이 BS만 켜짐")

    def start_registration(self, user_name: str) -> dict:
        return {
            "challenge": self._new_challenge("webauthn.create"),
            "rp": {"id": self.rp_id, "name": "Example"},
            "user": {"id": b64u(secrets.token_bytes(16)), "name": user_name,
                     "displayName": user_name},
            "pubKeyCredParams": [{"type": "public-key", "alg": -7},
                                 {"type": "public-key", "alg": -257}],
            "authenticatorSelection": {"residentKey": "required",
                                       "userVerification": "required"},
            "attestation": "none",
            "excludeCredentials": [],
        }

    def finish_registration(self, cred: dict) -> dict:
        raw_client = unb64u(cred["response"]["clientDataJSON"])
        self._check_client_data(raw_client, "webauthn.create")
        att = cbor2.loads(unb64u(cred["response"]["attestationObject"]))
        if att["fmt"] != "none" or att["attStmt"] != {}:
            raise VerifyError(f"지원하지 않는 attestation 형식: {att['fmt']}")
        ad = parse_auth_data(att["authData"])
        self._check_flags_and_rp(ad)
        if not ad["flags"] & AT:
            raise VerifyError("AT 플래그 없음: 공개 키가 없다")
        if ad["cose_key"].get(3) != -7:
            raise VerifyError("허용하지 않은 알고리즘")
        if ad["cred_id"] in self.credentials:
            raise VerifyError("이미 등록된 credential id")
        record = {"cose_key_bytes": ad["cose_key_bytes"], "cose_key": ad["cose_key"],
                  "sign_count": ad["sign_count"],
                  "be": bool(ad["flags"] & BE), "bs": bool(ad["flags"] & BS)}
        self.credentials[ad["cred_id"]] = record
        return record

    def start_authentication(self) -> dict:
        return {"challenge": self._new_challenge("webauthn.get"), "rpId": self.rp_id,
                "allowCredentials": [], "userVerification": "required"}

    def finish_authentication(self, cred: dict, user_id: bytes) -> dict:
        record = self.credentials.get(unb64u(cred["rawId"]))
        if record is None:
            raise VerifyError("모르는 credential id")
        if unb64u(cred["response"]["userHandle"]) != user_id:
            raise VerifyError("userHandle이 계정과 다르다")
        raw_client = unb64u(cred["response"]["clientDataJSON"])
        self._check_client_data(raw_client, "webauthn.get")
        raw_ad = unb64u(cred["response"]["authenticatorData"])
        ad = parse_auth_data(raw_ad)
        self._check_flags_and_rp(ad)
        if bool(ad["flags"] & BE) != record["be"]:
            raise VerifyError("BE 값이 등록 때와 다르다")
        key = record["cose_key"]
        pub = ec.EllipticCurvePublicNumbers(
            int.from_bytes(key[-2], "big"), int.from_bytes(key[-3], "big"),
            ec.SECP256R1()).public_key()
        try:
            pub.verify(unb64u(cred["response"]["signature"]),
                       raw_ad + sha256(raw_client), ec.ECDSA(hashes.SHA256()))
        except InvalidSignature:
            raise VerifyError("서명 검증 실패") from None
        new, old = ad["sign_count"], record["sign_count"]
        if (new or old) and new <= old:
            raise VerifyError(f"signCount가 늘지 않았다: 저장 {old}, 받은 값 {new} (복제 의심)")
        record["sign_count"] = new
        record["bs"] = bool(ad["flags"] & BS)
        return record


# ---------------------------------------------------------------------------
# 실행
# ---------------------------------------------------------------------------
def lib_register(cred, challenge, origin=ORIGIN):
    try:
        v = webauthn.verify_registration_response(
            credential=cred, expected_challenge=unb64u(challenge),
            expected_rp_id=RP_ID, expected_origin=origin,
            require_user_verification=True)
        return f"통과 (device_type={v.credential_device_type.value}, backed_up={v.credential_backed_up})"
    except (InvalidRegistrationResponse, InvalidBackupFlags) as e:
        return f"거부({type(e).__name__}): {e}"


def lib_login(cred, challenge, record, current_count=None):
    try:
        v = webauthn.verify_authentication_response(
            credential=cred, expected_challenge=unb64u(challenge),
            expected_rp_id=RP_ID, expected_origin=ORIGIN,
            credential_public_key=record["cose_key_bytes"],
            credential_current_sign_count=(record["sign_count"] if current_count is None
                                           else current_count),
            require_user_verification=True)
        return f"통과 (new_sign_count={v.new_sign_count})"
    except InvalidAuthenticationResponse as e:
        return f"거부: {e}"


def mine(fn, *args):
    try:
        fn(*args)
        return "통과"
    except VerifyError as e:
        return f"거부: {e}"


def main():
    print("webauthn(py_webauthn)", version("webauthn"), "/ cryptography", version("cryptography"),
          "/ cbor2", version("cbor2"))

    print("\n== 1. 등록 옵션 (서버 -> 브라우저) ==")
    rp = RelyingParty(RP_ID, ORIGIN)
    phone = SoftAuthenticator(synced=True)
    opts = rp.start_registration("yep@example.com")
    print("challenge 길이:", len(unb64u(opts["challenge"])), "바이트 (무작위)")
    print("user.id 길이:", len(unb64u(opts["user"]["id"])), "바이트 (무작위)")
    print("pubKeyCredParams:", [p["alg"] for p in opts["pubKeyCredParams"]])
    print("authenticatorSelection:", opts["authenticatorSelection"])
    print("attestation:", opts["attestation"])

    print("\n== 2. 인증기가 돌려준 등록 응답 ==")
    reg = phone.create(opts, ORIGIN)
    client = json.loads(unb64u(reg["response"]["clientDataJSON"]))
    print("clientDataJSON 키:", list(client))
    print("clientDataJSON type/origin:", client["type"], client["origin"])
    att = cbor2.loads(unb64u(reg["response"]["attestationObject"]))
    print("attestationObject 키:", list(att), "fmt =", att["fmt"], "attStmt =", att["attStmt"])
    ad = parse_auth_data(att["authData"])
    print("authData 길이:", len(att["authData"]), "바이트")
    print("  rpIdHash == SHA-256('example.com'):", ad["rp_id_hash"] == sha256(RP_ID.encode()))
    print("  flags:", flag_text(ad["flags"]))
    print("  signCount:", ad["sign_count"])
    print("  aaguid:", ad["aaguid"].hex())
    print("  credentialId 길이:", len(ad["cred_id"]), "바이트")
    k = ad["cose_key"]
    print(f"  COSE 공개 키: {len(ad['cose_key_bytes'])}바이트, kty={k[1]} alg={k[3]} crv={k[-1]}")

    print("\n== 3. 등록 검증 ==")
    user_id = unb64u(opts["user"]["id"])
    print("직접 만든 검증기:", mine(rp.finish_registration, reg))
    print("py_webauthn:", lib_register(reg, opts["challenge"]))
    record = next(iter(rp.credentials.values()))
    print("저장한 값: BE =", record["be"], "BS =", record["bs"], "signCount =", record["sign_count"])

    print("\n== 4. 로그인 (assertion) ==")
    a_opts = rp.start_authentication()
    print("allowCredentials:", a_opts["allowCredentials"], "(비어 있음: discoverable credential)")
    login = phone.get(a_opts, ORIGIN)
    raw_ad = unb64u(login["response"]["authenticatorData"])
    raw_cd = unb64u(login["response"]["clientDataJSON"])
    print("authData 길이:", len(raw_ad), "바이트, flags:", flag_text(raw_ad[32]),
          "signCount:", int.from_bytes(raw_ad[33:37], "big"))
    print("서명 입력 = authData(", len(raw_ad), ") + SHA-256(clientDataJSON)(32) =",
          len(raw_ad) + 32, "바이트")
    print("서명(DER) 길이:", len(unb64u(login["response"]["signature"])), "바이트 (매번 다름)")
    print("userHandle == 등록 때 user.id:", unb64u(login["response"]["userHandle"]) == user_id)
    lib_result = lib_login(login, a_opts["challenge"], record)
    print("직접 만든 검증기:", mine(rp.finish_authentication, login, user_id))
    print("py_webauthn:", lib_result)

    print("\n== 5. 실패 사례 ==")
    # 5-1 피싱 출처: 브라우저는 실제 주소를 origin에 적는다
    o = rp.start_authentication()
    bad = phone.get(o, PHISHING_ORIGIN)
    print("[출처가 다름]  직접:", mine(rp.finish_authentication, bad, user_id))
    print("               py_webauthn:", lib_login(bad, o["challenge"], record))

    # 5-2 다른 rpId로 서명
    o = rp.start_authentication()
    bad = phone.get(o, ORIGIN, rp_id_used="examp1e.com")
    print("[rpId가 다름]  직접:", mine(rp.finish_authentication, bad, user_id))
    print("               py_webauthn:", lib_login(bad, o["challenge"], record))

    # 5-3 이미 성공한 로그인 응답을 다시 보냄
    print("[응답 재전송]  직접:", mine(rp.finish_authentication, login, user_id))
    print("               py_webauthn(같은 expected_challenge를 다시 넘김):",
          lib_login(login, a_opts["challenge"], record))

    # 5-4 UV 없이 (지문·Face ID·PIN 없이 터치만)
    o = rp.start_authentication()
    bad = phone.get(o, ORIGIN, uv=False)
    print("[UV 없음]      직접:", mine(rp.finish_authentication, bad, user_id))
    print("               py_webauthn:", lib_login(bad, o["challenge"], record))

    # 5-5 서명 마지막 바이트 변조
    o = rp.start_authentication()
    bad = phone.get(o, ORIGIN)
    sig = bytearray(unb64u(bad["response"]["signature"]))
    sig[-1] ^= 0x01
    bad["response"]["signature"] = b64u(bytes(sig))
    print("[서명 변조]    직접:", mine(rp.finish_authentication, bad, user_id))
    print("               py_webauthn:", lib_login(bad, o["challenge"], record))

    # 5-6 서명 뒤에 UV 비트를 켜서 '검증한 척'
    o = rp.start_authentication()
    bad = phone.get(o, ORIGIN, uv=False)
    ad_bytes = bytearray(unb64u(bad["response"]["authenticatorData"]))
    ad_bytes[32] |= UV
    bad["response"]["authenticatorData"] = b64u(bytes(ad_bytes))
    print("[UV 비트 조작] 직접:", mine(rp.finish_authentication, bad, user_id))
    print("               py_webauthn:", lib_login(bad, o["challenge"], record))

    # 5-7 BE 없이 BS만 켠 잘못된 인증기
    rp2 = RelyingParty(RP_ID, ORIGIN)
    o = rp2.start_registration("bad@example.com")
    bad = SoftAuthenticator(bad_backup_flags=True).create(o, ORIGIN)
    print("[BS만 켜짐]    직접:", mine(rp2.finish_registration, bad))
    print("               py_webauthn:", lib_register(bad, o["challenge"]))

    print("\n== 6. signCount ==")
    # 6-1 동기화 패스키: 계속 0
    counts = []
    for _ in range(3):
        o = rp.start_authentication()
        r = phone.get(o, ORIGIN)
        rp.finish_authentication(r, user_id)
        counts.append(int.from_bytes(unb64u(r["response"]["authenticatorData"])[33:37], "big"))
    print("동기화 패스키 로그인 3번의 signCount:", counts, "-> 모두 통과, 저장값", record["sign_count"])

    # 6-2 기기에 묶인 키: 늘어나는 카운터와 복제
    rp3 = RelyingParty(RP_ID, ORIGIN)
    key = SoftAuthenticator(synced=False)
    o = rp3.start_registration("hw@example.com")
    reg3 = key.create(o, ORIGIN)
    rec3 = rp3.finish_registration(reg3)
    uid3 = unb64u(o["user"]["id"])
    seen = []
    for _ in range(2):
        o = rp3.start_authentication()
        r = key.get(o, ORIGIN)
        rp3.finish_authentication(r, uid3)
        seen.append(rec3["sign_count"])
    print("기기 결합 키 로그인 2번 후 저장된 signCount:", seen)
    clone_entry = next(iter(key.store.values()))
    clone_entry["counter"] = 1  # 복제본은 카운터 1에서 멈춰 있었다고 가정
    o = rp3.start_authentication()
    r = key.get(o, ORIGIN)  # 복제본이 2를 보낸다
    print("복제본이 보낸 signCount:",
          int.from_bytes(unb64u(r["response"]["authenticatorData"])[33:37], "big"))
    print("  직접:", mine(rp3.finish_authentication, r, uid3))
    print("  py_webauthn:", lib_login(r, o["challenge"], rec3, current_count=2))


if __name__ == "__main__":
    main()
