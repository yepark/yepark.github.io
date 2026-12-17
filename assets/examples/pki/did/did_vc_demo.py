"""DID와 VC를 처음부터 끝까지 직접 만들어 보는 예제.

- did:key 생성과 로컬 해석 (Multikey, 0xed01 + base58btc 'z')
- did:web 식별자를 HTTPS URL로 바꾸는 규칙과 문서 해석 (네트워크 대신 메모리 사전 사용)
- VC를 JWT(vc+jwt)로 발급, 보유자가 VP(vp+jwt)로 감싸 nonce·aud를 넣어 제출
- 검증자가 DID를 해석해 서명·검증 관계·유효 기간·nonce·상태 목록을 확인
- 변조, 다른 키, 만료, nonce 재사용, 폐지를 하나씩 실패시켜 본다

외부 패키지: cryptography 하나. base58, base64url, JWT는 표준 라이브러리로 직접 구현한다.
"""
import base64
import gzip
import json
import secrets
from datetime import datetime, timedelta, timezone

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

NOW = datetime(2026, 12, 17, 0, 0, 0, tzinfo=timezone.utc)  # 결과를 고정하려고 시각을 고정한다

# ---------------------------------------------------------------- 인코딩 도구
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58encode(data: bytes) -> str:
    n = int.from_bytes(data, "big")
    out = ""
    while n:
        n, r = divmod(n, 58)
        out = B58[r] + out
    pad = len(data) - len(data.lstrip(b"\x00"))  # 앞쪽 0 바이트는 '1'로 표시
    return "1" * pad + out


def b58decode(text: str) -> bytes:
    n = 0
    for ch in text:
        n = n * 58 + B58.index(ch)
    body = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    pad = len(text) - len(text.lstrip("1"))
    return b"\x00" * pad + body


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def b64u_dec(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def raw_pub(pub: Ed25519PublicKey) -> bytes:
    return pub.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


# ---------------------------------------------------------------- did:key
ED25519_PUB_HEADER = b"\xed\x01"  # multicodec ed25519-pub(0xed)의 varint 표현


def did_key_from_public(pub: Ed25519PublicKey) -> str:
    multikey = "z" + b58encode(ED25519_PUB_HEADER + raw_pub(pub))
    return "did:key:" + multikey


def parse_did(did: str):
    parts = did.split(":", 2)
    if len(parts) != 3 or parts[0] != "did" or not parts[1] or not parts[2]:
        return None
    if not all(c.islower() or c.isdigit() for c in parts[1]):
        return None
    return parts[1], parts[2]


def resolve_did_key(did: str) -> dict:
    msid = did.split(":", 2)[2]
    if not msid.startswith("z"):
        raise ValueError("base58btc(z) multibase가 아님")
    decoded = b58decode(msid[1:])
    if decoded[:2] != ED25519_PUB_HEADER or len(decoded) != 34:
        raise ValueError("Ed25519 Multikey가 아님")
    vm_id = f"{did}#{msid}"
    return {
        "@context": ["https://www.w3.org/ns/did/v1.1"],
        "id": did,
        "verificationMethod": [
            {"id": vm_id, "type": "Multikey", "controller": did, "publicKeyMultibase": msid}
        ],
        "authentication": [vm_id],
        "assertionMethod": [vm_id],
        "capabilityInvocation": [vm_id],
        "capabilityDelegation": [vm_id],
    }


# ---------------------------------------------------------------- did:web
def did_web_to_url(did: str) -> str:
    msid = did.split(":", 2)[2]
    segments = msid.split(":")
    host = segments[0].replace("%3A", ":")
    path = "/".join(segments[1:])
    if path:
        return f"https://{host}/{path}/did.json"
    return f"https://{host}/.well-known/did.json"


FAKE_WEB: dict[str, str] = {}  # URL -> JSON 문자열. 실제로는 HTTPS GET이다.


def resolve_did_web(did: str) -> dict:
    url = did_web_to_url(did)
    if url not in FAKE_WEB:
        raise LookupError(url)
    doc = json.loads(FAKE_WEB[url])
    if doc.get("id") != did:  # 받은 문서가 요청한 DID의 것인지 확인
        raise ValueError("문서 id 불일치")
    return doc


def resolve(did: str) -> dict:
    """DID Resolution의 resolve(did, options) 결과 형태를 흉내 낸다."""
    parsed = parse_did(did)
    if parsed is None:
        return {"didResolutionMetadata": {"error": "INVALID_DID"}, "didDocument": None,
                "didDocumentMetadata": {}}
    method, _ = parsed
    try:
        if method == "key":
            doc = resolve_did_key(did)
        elif method == "web":
            doc = resolve_did_web(did)
        else:
            return {"didResolutionMetadata": {"error": "METHOD_NOT_SUPPORTED"},
                    "didDocument": None, "didDocumentMetadata": {}}
    except LookupError:
        return {"didResolutionMetadata": {"error": "NOT_FOUND"}, "didDocument": None,
                "didDocumentMetadata": {}}
    except ValueError:
        return {"didResolutionMetadata": {"error": "INVALID_DID"}, "didDocument": None,
                "didDocumentMetadata": {}}
    return {"didResolutionMetadata": {}, "didDocument": doc, "didDocumentMetadata": {}}


def public_key_for(kid: str, relationship: str) -> Ed25519PublicKey:
    """kid(DID URL)를 역참조해 공개 키를 얻고, 요구한 검증 관계에 들어 있는지 확인한다."""
    did = kid.split("#", 1)[0]
    result = resolve(did)
    doc = result["didDocument"]
    if doc is None:
        raise VerifyError(f"DID 해석 실패: {result['didResolutionMetadata']['error']}")
    allowed = [r if isinstance(r, str) else r["id"] for r in doc.get(relationship, [])]
    if kid not in allowed:
        raise VerifyError(f"{relationship}에 없는 키: {kid.split('#')[1][:12]}...")
    for vm in doc["verificationMethod"]:
        if vm["id"] == kid:
            if vm["type"] == "Multikey":
                raw = b58decode(vm["publicKeyMultibase"][1:])[2:]
            elif vm["type"] == "JsonWebKey":
                raw = b64u_dec(vm["publicKeyJwk"]["x"])
            else:
                raise VerifyError("지원하지 않는 키 형식")
            return Ed25519PublicKey.from_public_bytes(raw)
    raise VerifyError("verificationMethod 없음")


# ---------------------------------------------------------------- JWT(JWS compact)
class VerifyError(Exception):
    pass


def jws_sign(header: dict, payload: dict, key: Ed25519PrivateKey) -> str:
    h = b64u(json.dumps(header, separators=(",", ":"), ensure_ascii=False).encode())
    p = b64u(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode())
    sig = key.sign(f"{h}.{p}".encode())
    return f"{h}.{p}.{b64u(sig)}"


def jws_verify(token: str, expected_typ: str, relationship: str) -> tuple[dict, dict]:
    h, p, s = token.split(".")
    header = json.loads(b64u_dec(h))
    if header.get("alg") != "EdDSA":
        raise VerifyError("허용하지 않는 alg")
    if header.get("typ") != expected_typ:
        raise VerifyError("typ 불일치")
    pub = public_key_for(header["kid"], relationship)
    try:
        pub.verify(b64u_dec(s), f"{h}.{p}".encode())
    except InvalidSignature:
        raise VerifyError("서명 불일치")
    return header, json.loads(b64u_dec(p))


def ts(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- 상태 목록
STATUS_BITS = 131072  # Bitstring Status List의 최소 길이(16KB)


def encode_status_list(revoked: set[int]) -> str:
    bits = bytearray(STATUS_BITS // 8)
    for i in revoked:
        bits[i // 8] |= 0x80 >> (i % 8)  # 0번이 첫 바이트의 가장 왼쪽 비트
    return "u" + b64u(gzip.compress(bytes(bits), mtime=0))


def status_bit(encoded: str, index: int) -> int:
    bits = gzip.decompress(b64u_dec(encoded[1:]))
    if len(bits) * 8 < STATUS_BITS:
        raise VerifyError("상태 목록이 너무 짧음")
    return (bits[index // 8] >> (7 - index % 8)) & 1


STATUS_SERVER: dict[str, str] = {}  # 상태 목록 VC의 URL -> vc+jwt


# ---------------------------------------------------------------- 검증자
USED_NONCES: set[str] = set()


def verify_presentation(vp_jwt: str, expected_aud: str, issued_nonces: set[str],
                        now: datetime) -> dict:
    # 1. VP 서명: 보유자 DID의 authentication 키여야 한다
    _, vp = jws_verify(vp_jwt, "vp+jwt", "authentication")
    if vp.get("aud") != expected_aud:
        raise VerifyError("aud 불일치")
    nonce = vp.get("nonce")
    if nonce not in issued_nonces:
        raise VerifyError("발급한 적 없는 nonce")
    if nonce in USED_NONCES:
        raise VerifyError("이미 쓴 nonce (재전송)")
    USED_NONCES.add(nonce)

    # 2. VC 서명: 발급자 DID의 assertionMethod 키여야 한다
    env = vp["verifiableCredential"][0]
    prefix = "data:application/vc+jwt,"
    if env["type"] != "EnvelopedVerifiableCredential" or not env["id"].startswith(prefix):
        raise VerifyError("지원하지 않는 VC 형식")
    header, vc = jws_verify(env["id"][len(prefix):], "vc+jwt", "assertionMethod")
    if header["kid"].split("#")[0] != vc["issuer"]:
        raise VerifyError("서명 키의 DID와 issuer가 다름")

    # 3. 제시한 사람이 VC의 주체인가
    if vc["credentialSubject"]["id"] != vp["holder"]:
        raise VerifyError("holder와 credentialSubject.id 불일치")

    # 4. 유효 기간
    if now < datetime.fromisoformat(vc["validFrom"]):
        raise VerifyError("아직 유효하지 않음")
    if now >= datetime.fromisoformat(vc["validUntil"]):
        raise VerifyError("유효 기간 만료(validUntil)")

    # 5. 상태 목록: 목록 VC도 같은 발급자의 서명을 확인한 뒤 비트를 읽는다
    st = vc["credentialStatus"]
    _, slc = jws_verify(STATUS_SERVER[st["statusListCredential"]], "vc+jwt", "assertionMethod")
    if slc["issuer"] != vc["issuer"] or slc["credentialSubject"]["statusPurpose"] != st["statusPurpose"]:
        raise VerifyError("상태 목록 발급자·목적 불일치")
    if status_bit(slc["credentialSubject"]["encodedList"], int(st["statusListIndex"])):
        raise VerifyError(f"상태 목록에서 {st['statusPurpose']} 비트가 1")
    return vc


# ================================================================ 실행
def main():
    print("== 1. did:key 만들기 ==")
    spec_example = "did:key:z6MkhaXgBZDvotDkL5257faiztiGiC2QtKLGpbnnEGta2doK"
    raw = b58decode(spec_example.split(":")[2][1:])
    print("명세 예시 디코드: 길이", len(raw), "앞 2바이트", raw[:2].hex())
    again = "did:key:z" + b58encode(raw)
    print("다시 인코드해 같은가:", again == spec_example)

    holder_key = Ed25519PrivateKey.generate()
    holder_did = did_key_from_public(holder_key.public_key())
    print("새 보유자 DID 앞부분:", holder_did[:16] + "...", "길이", len(holder_did))

    print("\n== 2. did:key 해석 ==")
    res = resolve(holder_did)
    doc = res["didDocument"]
    vm = doc["verificationMethod"][0]
    print("didResolutionMetadata:", res["didResolutionMetadata"])
    print("문서 id가 DID와 같음:", doc["id"] == holder_did)
    msid = holder_did.split(":")[2]
    print(json.dumps(doc, indent=2).replace(msid, msid[:8] + "..."))
    print("검증 관계:", [k for k in ("authentication", "assertionMethod", "keyAgreement",
                                     "capabilityInvocation", "capabilityDelegation") if k in doc])
    print("did:key:abc ->", resolve("did:key:abc")["didResolutionMetadata"])
    print("did:Key:z6Mk ->", resolve("did:Key:z6Mk")["didResolutionMetadata"])
    print("did:example:123 ->", resolve("did:example:123")["didResolutionMetadata"])

    print("\n== 3. did:web URL 규칙 ==")
    for d in ("did:web:w3c-ccg.github.io", "did:web:w3c-ccg.github.io:user:alice",
              "did:web:example.com%3A3000:user:alice"):
        print(f"{d}\n  -> {did_web_to_url(d)}")

    issuer_key = Ed25519PrivateKey.generate()
    issuer_did = "did:web:issuer.example"
    issuer_kid = issuer_did + "#key-1"
    issuer_doc = {
        "@context": ["https://www.w3.org/ns/did/v1.1"],
        "id": issuer_did,
        "verificationMethod": [{
            "id": issuer_kid, "type": "JsonWebKey", "controller": issuer_did,
            "publicKeyJwk": {"kty": "OKP", "crv": "Ed25519",
                             "x": b64u(raw_pub(issuer_key.public_key()))},
        }],
        "assertionMethod": [issuer_kid],
    }
    FAKE_WEB[did_web_to_url(issuer_did)] = json.dumps(issuer_doc)
    print("발급자 문서 위치:", did_web_to_url(issuer_did))
    print("발급자 해석 결과 키 형식:", resolve(issuer_did)["didDocument"]["verificationMethod"][0]["type"])
    print("did:web:nobody.example ->", resolve("did:web:nobody.example")["didResolutionMetadata"])

    print("\n== 4. 상태 목록 VC 발급 ==")
    status_url = "https://issuer.example/status/1"
    def publish_status(revoked: set[int]):
        slc = {
            "@context": ["https://www.w3.org/ns/credentials/v2"],
            "id": status_url, "type": ["VerifiableCredential", "BitstringStatusListCredential"],
            "issuer": issuer_did, "validFrom": ts(NOW - timedelta(days=1)),
            "credentialSubject": {"id": status_url + "#list", "type": "BitstringStatusList",
                                  "statusPurpose": "revocation",
                                  "encodedList": encode_status_list(revoked)},
        }
        STATUS_SERVER[status_url] = jws_sign(
            {"alg": "EdDSA", "kid": issuer_kid, "typ": "vc+jwt"}, slc, issuer_key)
        return slc["credentialSubject"]["encodedList"]
    enc = publish_status(set())
    print("encodedList 길이:", len(enc), "앞부분:", enc[:6])
    print("압축 전 비트 수:", STATUS_BITS, "바이트:", STATUS_BITS // 8)

    print("\n== 5. VC 발급 (vc+jwt) ==")
    def issue(subject_did, index, valid_until, key=issuer_key, kid=issuer_kid, extra=None):
        vc = {
            "@context": ["https://www.w3.org/ns/credentials/v2"],
            "type": ["VerifiableCredential", "AgeCredential"],
            "issuer": issuer_did,
            "validFrom": ts(NOW - timedelta(days=30)),
            "validUntil": ts(valid_until),
            "credentialSubject": {"id": subject_did, "ageOver19": True},
            "credentialStatus": {
                "type": "BitstringStatusListEntry", "statusPurpose": "revocation",
                "statusListIndex": str(index), "statusListCredential": status_url,
            },
        }
        if extra:
            vc["credentialSubject"].update(extra)
        return jws_sign({"alg": "EdDSA", "kid": kid, "typ": "vc+jwt"}, vc, key)
    vc_jwt = issue(holder_did, 94567, NOW + timedelta(days=365))
    h, p, s = vc_jwt.split(".")
    print("JWT 세 부분 길이:", len(h), len(p), len(s), "(서명 64바이트 -> base64url", len(s), "자)")
    print("헤더:", json.loads(b64u_dec(h)))
    msid = holder_did.split(":")[2]
    print(json.dumps(json.loads(b64u_dec(p)), indent=2, ensure_ascii=False).replace(msid, msid[:8] + "..."))

    print("\n== 6. 보유자가 VP를 만든다 (vp+jwt) ==")
    verifier_id = "https://verifier.example"
    issued = set()
    def challenge():
        n = secrets.token_urlsafe(16)
        issued.add(n)
        return n
    def present(vc_token, nonce, key=holder_key, did=holder_did, aud=verifier_id):
        vp = {
            "@context": ["https://www.w3.org/ns/credentials/v2"],
            "type": ["VerifiablePresentation"], "holder": did,
            "verifiableCredential": [{
                "@context": ["https://www.w3.org/ns/credentials/v2"],
                "type": "EnvelopedVerifiableCredential",
                "id": "data:application/vc+jwt," + vc_token,
            }],
            "nonce": nonce, "aud": aud,
        }
        kid = did + "#" + did.split(":")[2]
        return jws_sign({"alg": "EdDSA", "kid": kid, "typ": "vp+jwt"}, vp, key)
    n1 = challenge()
    vp_jwt = present(vc_jwt, n1)
    print("nonce 길이:", len(n1), "VP JWT 길이:", len(vp_jwt))

    print("\n== 7. 검증 성공 ==")
    vc = verify_presentation(vp_jwt, verifier_id, issued, NOW)
    print("통과. ageOver19 =", vc["credentialSubject"]["ageOver19"])

    def attempt(label, fn):
        try:
            fn()
            print(f"{label}: 통과(예상과 다름)")
        except VerifyError as e:
            print(f"{label}: 거부 - {e}")

    print("\n== 8. 실패 사례 ==")
    # (1) 같은 VP를 다시 보낸다
    attempt("재전송한 VP", lambda: verify_presentation(vp_jwt, verifier_id, issued, NOW))

    # (2) VC 페이로드의 값만 바꾼다
    def tampered():
        hh, pp, ss = vc_jwt.split(".")
        body = json.loads(b64u_dec(pp))
        body["credentialSubject"]["ageOver19"] = True
        body["credentialSubject"]["name"] = "변조"
        forged = f"{hh}.{b64u(json.dumps(body, separators=(',', ':'), ensure_ascii=False).encode())}.{ss}"
        verify_presentation(present(forged, challenge()), verifier_id, issued, NOW)
    attempt("VC 클레임 변조", tampered)

    # (3) 공격자 키로 서명하고 kid는 발급자 것으로 적는다
    attacker = Ed25519PrivateKey.generate()
    attempt("다른 키로 서명", lambda: verify_presentation(
        present(issue(holder_did, 94568, NOW + timedelta(days=365), key=attacker), challenge()),
        verifier_id, issued, NOW))

    # (4) 공격자가 자기 did:key로 서명하고 issuer만 발급자로 적는다
    attacker_did = did_key_from_public(attacker.public_key())
    attacker_kid = attacker_did + "#" + attacker_did.split(":")[2]
    attempt("자기 DID 키로 발급자 사칭", lambda: verify_presentation(
        present(issue(holder_did, 94569, NOW + timedelta(days=365), key=attacker,
                      kid=attacker_kid), challenge()),
        verifier_id, issued, NOW))

    # (5) 남의 VC를 다른 보유자가 제시한다
    thief = Ed25519PrivateKey.generate()
    thief_did = did_key_from_public(thief.public_key())
    attempt("남의 VC 제시", lambda: verify_presentation(
        present(vc_jwt, challenge(), key=thief, did=thief_did), verifier_id, issued, NOW))

    # (6) 다른 검증자용으로 만든 VP
    attempt("aud가 다른 VP", lambda: verify_presentation(
        present(vc_jwt, challenge(), aud="https://other.example"), verifier_id, issued, NOW))

    # (7) 검증자가 발급하지 않은 nonce
    attempt("모르는 nonce", lambda: verify_presentation(
        present(vc_jwt, "made-up-nonce"), verifier_id, issued, NOW))

    # (8) 만료된 VC
    attempt("만료된 VC", lambda: verify_presentation(
        present(issue(holder_did, 94570, NOW - timedelta(seconds=1)), challenge()),
        verifier_id, issued, NOW))

    # (9) 발급자가 94567번을 폐지한다
    enc = publish_status({94567})
    print("폐지 후 94567번 비트:", status_bit(enc, 94567), "/ 94566번 비트:", status_bit(enc, 94566))
    attempt("폐지된 VC", lambda: verify_presentation(
        present(vc_jwt, challenge()), verifier_id, issued, NOW))

    # (10) 상태 목록 VC를 중간에서 바꿔치기한다
    def swapped_list():
        hh, pp, ss = STATUS_SERVER[status_url].split(".")
        body = json.loads(b64u_dec(pp))
        body["credentialSubject"]["encodedList"] = encode_status_list(set())
        STATUS_SERVER[status_url] = f"{hh}.{b64u(json.dumps(body).encode())}.{ss}"
        verify_presentation(present(vc_jwt, challenge()), verifier_id, issued, NOW)
    attempt("상태 목록 바꿔치기", swapped_list)


if __name__ == "__main__":
    main()
