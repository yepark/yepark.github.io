"""APNs 공급자 토큰(ES256 JWT)을 만들고 재사용하는 최소 구현."""
import base64
import json
import time

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def make_token(private_key, key_id: str, team_id: str, iat: int, raw_signature: bool = True) -> str:
    header = {"alg": "ES256", "kid": key_id}
    claims = {"iss": team_id, "iat": iat}
    signing_input = (
        b64url(json.dumps(header, separators=(",", ":")).encode())
        + "."
        + b64url(json.dumps(claims, separators=(",", ":")).encode())
    )
    der = private_key.sign(signing_input.encode(), ec.ECDSA(hashes.SHA256()))
    if raw_signature:
        # JWS(RFC 7518 3.4)는 r과 s를 각각 32바이트로 붙인 64바이트를 요구한다.
        r, s = decode_dss_signature(der)
        sig = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    else:
        sig = der  # 흔한 실수: cryptography가 돌려준 DER을 그대로 쓴다.
    return signing_input + "." + b64url(sig)


class TokenCache:
    """토큰을 refresh_after 초 동안 재사용하고, 그 뒤에만 새로 만든다.

    APNs 규칙: 20분보다 자주 바꾸지 말고, 60분 안에는 바꿔야 한다.
    기본값 50분은 그 사이에 있다.
    """

    def __init__(self, private_key, key_id, team_id, refresh_after=50 * 60, clock=time.time):
        self.private_key, self.key_id, self.team_id = private_key, key_id, team_id
        self.refresh_after, self.clock = refresh_after, clock
        self._token, self._iat = None, None
        self.created = 0

    def get(self) -> str:
        now = int(self.clock())
        if self._token is None or now - self._iat >= self.refresh_after:
            self._iat = now
            self._token = make_token(self.private_key, self.key_id, self.team_id, now)
            self.created += 1
        return self._token


# Apple 문서 "Handling notification responses from APNs"의 재시도 안내를 옮긴 것
NEVER_RETRY = {"BadDeviceToken", "DeviceTokenNotForTopic", "Forbidden",
               "ExpiredToken", "Unregistered", "PayloadTooLarge"}


def decide(status: int, reason: str | None) -> str:
    if status == 200:
        return "done"
    if status == 410:
        return "drop-token"          # 기기 토큰을 지우고 다시 보내지 않는다
    if reason == "ExpiredProviderToken":
        return "new-provider-token"  # 공급자 토큰을 새로 만들어 다시 보낸다
    if reason in NEVER_RETRY:
        return "give-up"
    if reason == "TooManyProviderTokenUpdates":
        return "keep-current-token"  # 20분이 지나기 전에는 쓰던 토큰을 계속 쓴다
    if reason == "TooManyRequests":
        return "retry-later"         # 같은 기기 토큰에 너무 자주 보냈다. 늦춰서 다시 보낸다
    if status >= 500:
        return "retry-after-15min"   # 5XX는 15분 뒤 백오프로 재시도
    return "fix-then-retry"          # 그 밖의 4XX는 reason을 고친 뒤 재시도
