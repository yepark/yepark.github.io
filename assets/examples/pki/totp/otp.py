"""RFC 4226 HOTP와 RFC 6238 TOTP. 표준 라이브러리만 쓴다."""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
from urllib.parse import quote, urlencode

ALGORITHMS = {"SHA1": hashlib.sha1, "SHA256": hashlib.sha256, "SHA512": hashlib.sha512}


def hotp(key: bytes, counter: int, digits: int = 6, algorithm: str = "SHA1") -> str:
    """RFC 4226. 카운터를 8바이트 빅엔디언으로 HMAC하고, 동적 절단으로 31비트 정수를 뽑는다."""
    mac = hmac.new(key, struct.pack(">Q", counter), ALGORITHMS[algorithm]).digest()
    offset = mac[-1] & 0x0F                       # 마지막 바이트의 하위 4비트
    code = struct.unpack(">I", mac[offset:offset + 4])[0] & 0x7FFFFFFF  # 맨 앞 비트를 버린다
    return str(code % 10 ** digits).zfill(digits)  # 앞자리 0을 살린다


def time_step(unix_time: float, period: int = 30, t0: int = 0) -> int:
    return int((unix_time - t0) // period)


def totp(key: bytes, unix_time: float, digits: int = 6, period: int = 30, algorithm: str = "SHA1") -> str:
    """RFC 6238. HOTP의 카운터 자리에 시간 단계 번호를 넣는다."""
    return hotp(key, time_step(unix_time, period), digits, algorithm)


class Verifier:
    """서버 쪽 확인기. 시계 오차는 앞뒤 window 단계까지 받고, 한 번 쓴 단계와 그 이전 단계는 거절한다."""

    def __init__(self, key: bytes, *, window: int = 1, digits: int = 6, period: int = 30):
        self.key, self.window, self.digits, self.period = key, window, digits, period
        self.last_step = -1  # 마지막으로 통과한 시간 단계. 실제 서비스라면 사용자별로 DB에 저장한다

    def verify(self, code: str, unix_time: float) -> tuple[bool, str]:
        if len(code) != self.digits or not code.isdigit():
            return False, "형식 오류"
        now = time_step(unix_time, self.period)
        for step in range(now - self.window, now + self.window + 1):
            expected = hotp(self.key, step, self.digits)
            if hmac.compare_digest(expected, code):   # 비교 시간이 일치 위치에 따라 달라지지 않게
                if step <= self.last_step:
                    return False, f"재사용 거절 (단계 {step - now:+d})"
                self.last_step = step
                return True, f"통과 (단계 {step - now:+d})"
        return False, "불일치"


def new_secret(nbytes: int = 20) -> bytes:
    """RFC 4226은 128비트 이상을 요구하고 160비트(20바이트)를 권한다."""
    return secrets.token_bytes(nbytes)


def b32(key: bytes) -> str:
    return base64.b32encode(key).decode().rstrip("=")


def provisioning_uri(key: bytes, account: str, issuer: str) -> str:
    """인증 앱이 QR 코드로 읽는 otpauth:// 주소. 기본값(SHA1, 6자리, 30초)은 적지 않아도 된다."""
    label = quote(f"{issuer}:{account}")
    return f"otpauth://totp/{label}?" + urlencode({"secret": b32(key), "issuer": issuer})
