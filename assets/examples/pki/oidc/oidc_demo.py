"""OIDC ID 토큰 검증 실습. 네트워크와 실제 로그인 제공자 없이 로컬에서만 돈다.

1. 발급자 역할: RSA 키 두 개를 만들어 JWKS로 공개하고, ID 토큰에 서명한다.
2. 앱 역할: kid로 공개 키를 고르고 서명, iss, aud, exp, nonce를 검증한다.
3. 잘못된 토큰을 하나씩 넣어 어느 검사가 막는지 본다.
4. 헤더의 alg를 믿는 잘못된 검증기가 alg none, alg 혼동 토큰을 통과시키는 것을 본다.

실행: python3 oidc_demo.py
필요: PyJWT, cryptography (python3 -m pip install "PyJWT[crypto]")
"""
import base64
import hashlib
import hmac
import json
import platform
import secrets
import time
from importlib.metadata import version

import jwt
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from jwt.algorithms import RSAAlgorithm

ISSUER = "https://login.example.test"
CLIENT_ID = "notes-client"


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def b64url_decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def section(title):
    print(f"\n== {title} ==")


# ---------------------------------------------------------------------------
# 발급자 역할. 실제 제공자라면 jwks_uri로 공개하는 JWKS를 여기서는 dict로 만든다.
issuer_keys = {
    "2026-11": rsa.generate_private_key(public_exponent=65537, key_size=2048),
    "2026-12": rsa.generate_private_key(public_exponent=65537, key_size=2048),
}


def public_jwk(kid, private_key):
    jwk = RSAAlgorithm.to_jwk(private_key.public_key(), as_dict=True)
    return {**jwk, "kid": kid, "use": "sig", "alg": "RS256"}


jwks_document = {"keys": [public_jwk(kid, key) for kid, key in issuer_keys.items()]}
attacker_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def issue(claims, kid="2026-12", key=None):
    return jwt.encode(claims, key or issuer_keys[kid], algorithm="RS256", headers={"kid": kid})


# ---------------------------------------------------------------------------
# 앱 역할.
trusted_keys = {jwk["kid"]: jwt.PyJWK(jwk) for jwk in jwks_document["keys"]}
pending_logins = {}  # 로그인 세션에 보관한 state -> nonce


def start_login():
    state = secrets.token_urlsafe(16)
    nonce = secrets.token_urlsafe(32)
    pending_logins[state] = nonce
    return state, nonce


def verify_id_token(token, state, leeway=0):
    header = jwt.get_unverified_header(token)
    kid = header.get("kid")
    if kid not in trusted_keys:
        raise ValueError("unknown kid")

    claims = jwt.decode(
        token,
        trusted_keys[kid],
        algorithms=["RS256"],
        issuer=ISSUER,
        audience=CLIENT_ID,
        leeway=leeway,
        options={
            "require": ["iss", "sub", "aud", "iat", "exp", "nonce"],
            "strict_aud": True,
        },
    )
    if "azp" in claims and claims["azp"] != CLIENT_ID:
        raise ValueError("unexpected azp")

    expected_nonce = pending_logins.pop(state, None)  # 한 번 쓰면 없앤다
    if expected_nonce is None:
        raise ValueError("no pending login for state")
    nonce = claims["nonce"]
    if not isinstance(nonce, str) or not secrets.compare_digest(nonce.encode(), expected_nonce.encode()):
        raise ValueError("nonce mismatch")

    return claims["iss"], claims["sub"]


def outcome(fn):
    try:
        return f"통과 {fn()}"
    except (jwt.exceptions.PyJWTError, ValueError) as error:
        return f"거부 {type(error).__name__}: {error}"


print(f"Python {platform.python_version()}, PyJWT {version('PyJWT')}, cryptography {version('cryptography')}")

section("1. JWKS의 공개 키 (n은 앞부분만)")
for jwk in jwks_document["keys"]:
    print(f"kid={jwk['kid']} kty={jwk['kty']} alg={jwk['alg']} e={jwk['e']} n={jwk['n'][:16]}...")

section("2. 정상 토큰의 세 부분")
now = int(time.time())
state, nonce = start_login()
good_claims = {
    "iss": ISSUER,
    "sub": "user-123",
    "aud": CLIENT_ID,
    "iat": now,
    "exp": now + 300,
    "nonce": nonce,
}
token = issue(good_claims)
header_b64, payload_b64, signature_b64 = token.split(".")
print("헤더:", b64url_decode(header_b64).decode())
claims_shown = json.loads(b64url_decode(payload_b64))
claims_shown["nonce"] = claims_shown["nonce"][:8] + "..."
print("페이로드:", json.dumps(claims_shown))
print(f"서명: {len(b64url_decode(signature_b64))}바이트")
print("검증:", outcome(lambda: verify_id_token(token, state)))
print("같은 토큰을 다시 제출:", outcome(lambda: verify_id_token(token, state)))

section("3. 잘못된 토큰 하나씩")


def case(label, make_claims=None, *, kid="2026-12", key=None, raw_token=None, leeway=0):
    st, nc = start_login()
    claims = {**good_claims, "nonce": nc, "iat": int(time.time()), "exp": int(time.time()) + 300}
    if make_claims:
        claims = make_claims(claims)
    tok = raw_token(claims) if raw_token else issue(claims, kid=kid, key=key)
    print(f"{label}: {outcome(lambda: verify_id_token(tok, st, leeway=leeway))}")


case("이전 키(kid 2026-11)로 서명한 정상 토큰", kid="2026-11")
case("다른 발급자", lambda c: {**c, "iss": "https://login.example.test.evil"})
case("끝에 / 하나 붙은 발급자", lambda c: {**c, "iss": ISSUER + "/"})
case("다른 앱용", lambda c: {**c, "aud": "another-client"})
case("aud 배열에 다른 앱도 있음", lambda c: {**c, "aud": [CLIENT_ID, "another-client"]})
case("azp가 다른 앱", lambda c: {**c, "azp": "another-client"})
case("10초 전에 만료", lambda c: {**c, "iat": c["iat"] - 310, "exp": c["iat"] - 10})
case("10초 전에 만료, leeway 30초", lambda c: {**c, "iat": c["iat"] - 310, "exp": c["iat"] - 10}, leeway=30)
case("iat가 1시간 뒤", lambda c: {**c, "iat": c["iat"] + 3600, "exp": c["iat"] + 3900})
case("nonce 없음", lambda c: {k: v for k, v in c.items() if k != "nonce"})
case("다른 로그인 요청의 nonce", lambda c: {**c, "nonce": secrets.token_urlsafe(32)})
case("공격자 키로 서명, kid는 발급자 것", key=attacker_key)
case("JWKS에 없는 kid", kid="attacker", key=attacker_key)


def payload_swap(claims):
    # 정상 서명이 붙은 토큰의 페이로드만 바꾼다.
    original = issue(claims)
    h, _, s = original.split(".")
    forged = {**claims, "sub": "admin"}
    return ".".join([h, b64url(json.dumps(forged).encode()), s])


case("서명은 그대로 두고 sub만 admin으로", raw_token=payload_swap)

# ---------------------------------------------------------------------------
section("4. 헤더의 alg를 믿는 검증기 (따라 하지 말 것)")

public_pem = issuer_keys["2026-12"].public_key().public_bytes(
    serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
)


def naive_verify(token, public_key_pem):
    """헤더가 시키는 대로 검증한다. 여기서 보이려는 결함이다."""
    h, p, s = token.split(".")
    alg = json.loads(b64url_decode(h))["alg"]
    signing_input = f"{h}.{p}".encode()
    if alg == "none":
        pass
    elif alg == "HS256":
        expected = hmac.new(public_key_pem, signing_input, hashlib.sha256).digest()
        if not hmac.compare_digest(expected, b64url_decode(s)):
            raise ValueError("bad HMAC")
    elif alg == "RS256":
        key = serialization.load_pem_public_key(public_key_pem)
        try:
            key.verify(b64url_decode(s), signing_input, padding.PKCS1v15(), hashes.SHA256())
        except InvalidSignature:
            raise ValueError("bad RSA signature") from None
    else:
        raise ValueError("unsupported alg")
    return json.loads(b64url_decode(p))["sub"]


forged_claims = {**good_claims, "sub": "admin"}


def unsigned_token(header, claims, sign):
    h = b64url(json.dumps(header).encode())
    p = b64url(json.dumps(claims).encode())
    return f"{h}.{p}.{sign(f'{h}.{p}'.encode())}"


none_token = unsigned_token({"alg": "none", "typ": "JWT", "kid": "2026-12"}, forged_claims, lambda _: "")
# 공개 키 PEM은 누구나 받을 수 있다. 그 바이트를 HMAC 비밀로 쓴 토큰이다.
confused_token = unsigned_token(
    {"alg": "HS256", "typ": "JWT", "kid": "2026-12"},
    forged_claims,
    lambda data: b64url(hmac.new(public_pem, data, hashlib.sha256).digest()),
)

for label, tok in [("alg none", none_token), ("alg HS256, 공개 키를 HMAC 비밀로", confused_token)]:
    print(f"{label} -> 잘못된 검증기: {outcome(lambda: naive_verify(tok, public_pem))}")
    st, _ = start_login()
    print(f"{label} -> verify_id_token: {outcome(lambda: verify_id_token(tok, st))}")

print("PyJWT에 HS256까지 허용하고 PEM을 키로 준 경우:",
      outcome(lambda: jwt.decode(confused_token, public_pem, algorithms=["RS256", "HS256"], audience=CLIENT_ID)))

# ---------------------------------------------------------------------------
section("5. 라이브러리를 써도 생기는 실수")
raw_public_key = issuer_keys["2026-12"].public_key()
print("공개 키 객체를 주고 algorithms 인자를 뺌:",
      outcome(lambda: jwt.decode(token, raw_public_key, audience=CLIENT_ID)["sub"]))
print("서명 검증을 끄고 읽음 (alg none 토큰):",
      outcome(lambda: jwt.decode(none_token, options={"verify_signature": False})["sub"]))
