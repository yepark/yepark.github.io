"""python3 demo.py : HOTP 절단 과정, 시간 단계, 확인기의 시계 오차·재사용 처리, 흔한 실수를 출력한다."""
import hashlib
import hmac
import math
import struct

from otp import Verifier, hotp, provisioning_uri, time_step, totp

KEY = b"12345678901234567890"  # RFC 시험용 비밀값. 실제 서비스는 new_secret()으로 만든다

print("1) 동적 절단 (카운터 0)")
mac = hmac.new(KEY, struct.pack(">Q", 0), hashlib.sha1).digest()
offset = mac[-1] & 0x0F
chunk = mac[offset:offset + 4]
code31 = struct.unpack(">I", chunk)[0] & 0x7FFFFFFF
print(f"  HMAC-SHA1   {mac.hex()}")
print(f"  offset      마지막 바이트 0x{mac[-1]:02x}의 하위 4비트 = {offset}")
print(f"  4바이트     {chunk.hex()} → 맨 앞 비트 제거 → {code31}")
print(f"  6자리       {code31} mod 10^6 = {code31 % 10**6:06d}  (hotp() 결과 {hotp(KEY, 0)})")

print("\n2) 같은 30초 안에서는 같은 코드")
for t in (1111111080, 1111111109, 1111111110, 1111111139, 1111111140):
    print(f"  t={t}  단계 {time_step(t)}  코드 {totp(KEY, t)}")

print("\n3) 서버 시각 1111111111에서 받은 코드 (window=1)")
server = 1111111111
v = Verifier(KEY)
cases = [
    ("휴대폰이 50초 느림", server - 50),
    ("휴대폰이 20초 느림", server - 20),
    ("방금 받은 코드를 다시 보냄", server - 20),
    ("정상", server),
    ("휴대폰이 40초 빠름", server + 40),
]
for name, phone_time in cases:
    code = totp(KEY, phone_time)
    ok, why = v.verify(code, server)
    print(f"  {name:<20} 코드 {code} → {why}")

print("\n4) 앞자리 0")
code8 = totp(KEY, 1111111109, digits=8)
as_int = int(code8)
print(f"  RFC 시험 벡터  {code8}")
print(f"  정수로 저장했다 문자열로 바꾸면 {str(as_int)} → 같은가? {str(as_int) == code8}")

print("\n5) 맞혀 볼 확률 (6자리, window=1이면 한 번에 3개 코드가 정답)")
p = 3 / 10**6
for label, tries in [("시도 제한 없음, 50% 확률까지", math.ceil(math.log(0.5) / math.log(1 - p))),
                     ("15분에 5번 제한, 하루", 5 * 4 * 24),
                     ("15분에 5번 제한, 30일", 5 * 4 * 24 * 30)]:
    print(f"  {label:<28} {tries:>8}번 → 성공 확률 {1 - (1 - p) ** tries:.2%}")

print("\n6) 인증 앱 등록 주소")
print(" ", provisioning_uri(KEY, "yep@example.com", "Example"))
