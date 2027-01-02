"""Apple School Manager·Apple Business API의 클라이언트 어설션(ES256 JWT)을 만들고 검사한다.

Apple 문서 "Implementing OAuth for the Apple School Manager and Apple Business API"의
규칙을 그대로 옮겼다. 네트워크 요청은 보내지 않는다. cryptography 패키지만 쓴다.
"""
import base64
import json
import time
import uuid
from urllib.parse import urlencode

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature, encode_dss_signature

AUDIENCE = "https://account.apple.com/auth/oauth2/v2/token"   # 어설션의 aud
TOKEN_URL = "https://account.apple.com/auth/oauth2/token"      # 실제로 POST 하는 곳
MAX_LIFETIME = 180 * 86400


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64url(s: str) -> bytes:
    s = "".join(s.split())
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def make_assertion(key: ec.EllipticCurvePrivateKey, client_id: str, key_id: str,
                   now: int, lifetime: int) -> str:
    header = {"alg": "ES256", "kid": key_id}
    payload = {"sub": client_id, "aud": AUDIENCE, "iat": now, "exp": now + lifetime,
               "jti": str(uuid.uuid4()), "iss": client_id}
    signing_input = f"{b64url(json.dumps(header).encode())}.{b64url(json.dumps(payload).encode())}"
    der = key.sign(signing_input.encode(), ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der)
    # JWS ES256 서명은 DER이 아니라 r||s 32바이트씩(RFC 7518 3.4)
    sig = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    return f"{signing_input}.{b64url(sig)}"


def decode(jwt: str):
    h, p, s = "".join(jwt.split()).split(".")
    return json.loads(unb64url(h)), json.loads(unb64url(p)), unb64url(s)


def verify_signature(jwt: str, public_key) -> bool:
    h, p, s = "".join(jwt.split()).split(".")
    sig = unb64url(s)
    if len(sig) != 64:
        return False
    der = encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big"))
    try:
        public_key.verify(der, f"{h}.{p}".encode(), ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False


def lint(jwt: str, client_id: str, now: int, skew: int = 60) -> list[str]:
    """Apple 문서의 규칙에 어긋나는 점을 사람이 읽을 문장으로 돌려준다."""
    header, payload, sig = decode(jwt)
    problems = []
    if header.get("alg") != "ES256":
        problems.append(f"alg가 {header.get('alg')}: ES256이어야 함")
    if not header.get("kid"):
        problems.append("kid 없음: 공개 키를 올릴 때 받은 keyId를 넣어야 함")
    aud = payload.get("aud")
    if aud != AUDIENCE:
        hint = " (토큰을 보내는 주소와 달리 aud에는 v2가 들어감)" if aud == TOKEN_URL else ""
        problems.append(f"aud가 {aud!r}{hint}")
    if payload.get("sub") != client_id:
        problems.append(f"sub가 {payload.get('sub')!r}: clientId여야 함")
    iat, exp = payload.get("iat"), payload.get("exp")
    if not isinstance(iat, int) or not isinstance(exp, int):
        problems.append("iat 또는 exp가 정수 UNIX 시각이 아님")
    else:
        if iat > now + skew:
            problems.append(f"iat가 {iat - now}초 미래")
        if exp <= now:
            problems.append("exp가 이미 지남")
        if exp - iat >= MAX_LIFETIME:
            problems.append(f"exp-iat가 {(exp - iat) / 86400:g}일: 180일보다 작아야 함")
    if len(sig) != 64 and header.get("alg") == "ES256":
        problems.append(f"서명 길이 {len(sig)}바이트: ES256은 64바이트")
    return problems


def token_request(client_id: str, assertion: str, scope: str) -> tuple[str, dict, str]:
    """토큰 요청을 만든다(보내지 않음). 문서의 curl 예시와 달리 파라미터를 본문에 넣는다."""
    body = urlencode({
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
        "client_assertion": assertion,
        "scope": scope,
    })
    return TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded"}, body


def new_key():
    return ec.generate_private_key(ec.SECP256R1())


def pem(key) -> bytes:
    return key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                             serialization.NoEncryption())


if __name__ == "__main__":
    now = int(time.time())
    print(now)
