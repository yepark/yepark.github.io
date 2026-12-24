"""모의 서버에 요청을 보내 응답 코드와 다음 행동을 출력한다. 실제 Apple 서버에는 보내지 않는다."""
import http.client
import json
import subprocess
import sys
import tempfile
import time

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from provider_token import TokenCache, decide, make_token

KID, TEAM, TOPIC, PORT = "ABC123DEFG", "DEF123GHIJ", "com.example.notes", 8443
DEVICE = "00fc13adff785122b4ad28809a3420982341241421348097878e577c991de8f0"

key = ec.generate_private_key(ec.SECP256R1())  # 실습용 키. 실제로는 개발자 계정에서 받은 .p8을 읽는다
pub = tempfile.NamedTemporaryFile(suffix=".pem", delete=False)
pub.write(key.public_key().public_bytes(serialization.Encoding.PEM,
                                        serialization.PublicFormat.SubjectPublicKeyInfo))
pub.close()
server = subprocess.Popen([sys.executable, "mock_apns.py", KID, pub.name, str(PORT)])
time.sleep(0.8)


def send(conn, token, now, device=DEVICE, topic=TOPIC, body=None, priority="10", label=""):
    body = body if body is not None else json.dumps({"aps": {"alert": "Hello"}}).encode()
    headers = {"authorization": f"bearer {token}", "apns-topic": topic, "apns-push-type": "alert",
               "apns-priority": priority, "apns-expiration": "0", "x-mock-now": str(now)}
    conn.request("POST", f"/3/device/{device}", body=body, headers=headers)
    r = conn.getresponse()
    data = r.read()
    reason = json.loads(data)["reason"] if data else None
    extra = json.loads(data).get("timestamp") if data else None
    tail = f" timestamp={extra}" if extra else ""
    print(f"{label:<34} {r.status} {reason or '-':<28} -> {decide(r.status, reason)}{tail}")


T0 = 1766540000  # 2026-12-24 01:33:20 UTC, 시험 기준 시각
try:
    good = make_token(key, KID, TEAM, T0)
    c1 = http.client.HTTPConnection("127.0.0.1", PORT)
    send(c1, good, T0, label="1 정상 요청")
    send(c1, make_token(key, KID, TEAM, T0, raw_signature=False), T0, label="2 DER 서명을 그대로 넣음")
    send(c1, make_token(key, KID, TEAM, T0 - 3700), T0, label="3 iat가 1시간 넘게 지난 토큰")
    send(c1, make_token(key, KID, TEAM, T0 + 300), T0 + 300, label="4 같은 연결에서 5분 만에 새 토큰")
    c2 = http.client.HTTPConnection("127.0.0.1", PORT)
    send(c2, make_token(key, KID, TEAM, T0 + 300), T0 + 300, label="5 새 연결에서는 같은 새 토큰")
    t25 = make_token(key, KID, TEAM, T0 + 1500)
    send(c1, t25, T0 + 1500, label="6 첫 연결에서 25분 뒤 새 토큰")
    send(c1, make_token(key, KID, TEAM, T0 + 1500), T0 + 1510, label="7 같은 iat로 토큰을 다시 서명")
    send(c1, t25, T0 + 1520, topic="com.example.other", label="8 apns-topic이 다름")
    send(c1, t25, T0 + 1520, device="a" * 64, label="9 앱을 지운 기기 토큰")
    send(c1, t25, T0 + 1520, device="1234", label="10 잘린 기기 토큰")
    big = json.dumps({"aps": {"alert": "x" * 4100}}).encode()
    send(c1, t25, T0 + 1520, body=big, label=f"11 본문 {len(big)}바이트")
    print()
    clock = [T0]
    cache = TokenCache(key, KID, TEAM, clock=lambda: clock[0])
    for minute in (0, 10, 49, 50, 99, 100):
        clock[0] = T0 + minute * 60
        cache.get()
        print(f"TokenCache {minute:>3}분: 지금까지 만든 토큰 {cache.created}개")
finally:
    server.terminate()
