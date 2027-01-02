"""python3 demo.py : 어설션 만들기·검사, Apple 문서 예시 해독, utcnow() 시간대 문제를 출력한다."""
import os
import subprocess
import sys
import time

from assertion import AUDIENCE, TOKEN_URL, decode, lint, make_assertion, new_key, token_request, verify_signature

CLIENT = "BUSINESSAPI.00000000-0000-0000-0000-000000000000"  # 가짜 값
KID = "11111111-2222-3333-4444-555555555555"                  # 가짜 값
now = int(time.time())
key = new_key()

print("== 1. 규칙대로 만든 어설션")
good = make_assertion(key, CLIENT, KID, now, 180 * 86400 - 3600)
h, p, s = decode(good)
print("header:", h)
print("payload 키:", sorted(p), " 수명(일):", round((p["exp"] - p["iat"]) / 86400, 3))
print("서명 길이:", len(s), "바이트 / 공개 키로 검증:", verify_signature(good, key.public_key()))
print("검사:", lint(good, CLIENT, now) or "문제 없음")

print("\n== 2. 흔히 틀리는 값")
cases = {
    "수명을 정확히 180일로": make_assertion(key, CLIENT, KID, now, 180 * 86400),
}
import json, base64
from assertion import b64url
def forge(payload_changes, header_changes=None):
    hh, pp, _ = decode(good)
    hh.update(header_changes or {}); pp.update(payload_changes)
    return f"{b64url(json.dumps(hh).encode())}.{b64url(json.dumps(pp).encode())}.{good.split('.')[2]}"
cases["aud에 토큰 주소(v2 없음)"] = forge({"aud": TOKEN_URL})
cases["iat를 9시간 미래로"] = forge({"iat": now + 9 * 3600, "exp": now + 9 * 3600 + 86400})
for name, tok in cases.items():
    print(f"- {name}: {lint(tok, CLIENT, now)}")

print("\n== 3. Apple 문서에 실린 예시 JWT를 해독하면")
doc_assertion = open(os.path.join(os.path.dirname(__file__), "doc_samples.txt")).read().split("---")
for label, tok in zip(("클라이언트 어설션 예시", "토큰 요청 curl 안의 어설션"), doc_assertion):
    parts = "".join(tok.split()).split(".")
    print(f"- {label}: 점으로 나뉜 부분 {len(parts)}개")
    import json as _j
    from assertion import unb64url
    for i, part in enumerate(parts[:-1]):
        try:
            print(f"  {i}번째:", _j.loads(unb64url(part)))
        except Exception:
            print(f"  {i}번째: JSON으로 읽히지 않음 ({part[:12]}...)")
    sig = parts[-1]
    try:
        print(f"  서명 부분: {len(sig)}글자, 디코딩하면 {len(unb64url(sig))}바이트")
    except Exception as e:
        print(f"  서명 부분: {len(sig)}글자, base64url로 디코딩되지 않음")

print("\n== 4. 문서의 Python 예시처럼 datetime.utcnow().timestamp()로 iat를 만들면")
code = ("import datetime,time,warnings;warnings.simplefilter('ignore');"
        "print(int(datetime.datetime.utcnow().timestamp())-int(time.time()))")
for tz in ("UTC", "Asia/Seoul", "America/Los_Angeles"):
    out = subprocess.run([sys.executable, "-c", code], env={**os.environ, "TZ": tz},
                         capture_output=True, text=True).stdout.strip()
    print(f"- TZ={tz:<20} iat - 실제 시각 = {out}초")

print("\n== 5. 토큰 요청(보내지 않음)")
url, headers, body = token_request(CLIENT, good, "business.api")
print("POST", url)
print(headers)
print("본문 파라미터:", [kv.split("=")[0] for kv in body.split("&")], f"(본문 {len(body)}바이트)")
print("어설션 aud:", AUDIENCE)
