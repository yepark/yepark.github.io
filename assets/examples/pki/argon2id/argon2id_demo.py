"""Argon2id 실습: 저장 문자열 분해, 로그인 때 재해시, 실패 사례, 설정별 시간과 메모리 측정.

실행: python3 argon2id_demo.py          (측정 포함, 이 기계에서 약 10초)
      python3 argon2id_demo.py --quick  (측정 생략)
메모리 측정(7, 8번)은 Linux의 /proc을 읽는다. 다른 OS에서는 --quick으로 실행한다.
필요: argon2-cffi (python3 -m pip install argon2-cffi)
"""
import base64
import os
import platform
import sqlite3
import statistics
import subprocess
import sys
import time
from importlib.metadata import version

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from argon2.low_level import hash_secret_raw

PASSWORD = "only-a-local-example"


def b64decode_nopad(text):
    return base64.b64decode(text + "=" * (-len(text) % 4))


def section(title):
    print(f"\n== {title} ==")


# ---------------------------------------------------------------------------
section("1. 라이브러리 기본값")
default = PasswordHasher()
print(
    f"time_cost={default.time_cost} memory_cost={default.memory_cost} "
    f"parallelism={default.parallelism} hash_len={default.hash_len} "
    f"salt_len={default.salt_len} type={default.type.name}"
)

# ---------------------------------------------------------------------------
section("2. 저장 문자열 분해")
owasp_min = PasswordHasher(time_cost=2, memory_cost=19 * 1024, parallelism=1)
stored = owasp_min.hash(PASSWORD)
print("저장 문자열:", stored)
_, variant, ver, params, salt_b64, hash_b64 = stored.split("$")
print("알고리즘:", variant)
print("버전:", ver)
print("설정:", params)
salt = b64decode_nopad(salt_b64)
tag = b64decode_nopad(hash_b64)
print(f"salt: base64 {len(salt_b64)}자 -> {len(salt)}바이트")
print(f"해시: base64 {len(hash_b64)}자 -> {len(tag)}바이트")

parsed = dict(kv.split("=") for kv in params.split(","))
recomputed = hash_secret_raw(
    PASSWORD.encode(),
    salt,
    time_cost=int(parsed["t"]),
    memory_cost=int(parsed["m"]),
    parallelism=int(parsed["p"]),
    hash_len=len(tag),
    type=Type.ID,
)
print("문자열의 salt와 설정으로 다시 계산한 값이 같은가:", recomputed == tag)
print("같은 비밀번호를 한 번 더 hash()한 결과와 같은가:", owasp_min.hash(PASSWORD) == stored)

# ---------------------------------------------------------------------------
section("3. 실패 사례")


def try_verify(label, stored_hash, password):
    try:
        owasp_min.verify(stored_hash, password)
    except VerifyMismatchError:
        print(f"{label}: VerifyMismatchError")
    except InvalidHashError:
        print(f"{label}: InvalidHashError")
    except VerificationError as error:
        print(f"{label}: {type(error).__name__} ({error})")
    else:
        print(f"{label}: 통과")


def flip_first_char(text):
    # 첫 글자는 6비트가 모두 값에 쓰여서 바꾸면 항상 다른 바이트가 된다.
    return ("A" if text[0] != "A" else "B") + text[1:]


try_verify("정답", stored, PASSWORD)
try_verify("오답", stored, "wrong-password")
try_verify("해시 부분 한 글자 변경", "$".join(stored.split("$")[:5] + [flip_first_char(hash_b64)]), PASSWORD)
try_verify("salt 부분 한 글자 변경", "$".join(stored.split("$")[:4] + [flip_first_char(salt_b64), hash_b64]), PASSWORD)
try_verify("t=2를 t=1로 변경", stored.replace(",t=2,", ",t=1,"), PASSWORD)
try_verify("argon2id를 argon2i로 변경", stored.replace("$argon2id$", "$argon2i$"), PASSWORD)
try_verify("뒤쪽이 잘린 문자열", stored[:40], PASSWORD)
try_verify("빈 문자열", "", PASSWORD)

# ---------------------------------------------------------------------------
section("4. 로그인 때 새 설정으로 갱신 (sqlite3)")
previous = PasswordHasher(time_cost=2, memory_cost=19 * 1024, parallelism=1)
current = PasswordHasher(time_cost=3, memory_cost=19 * 1024, parallelism=1)

db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, pw_hash TEXT NOT NULL)")
db.execute("INSERT INTO users VALUES (1, ?)", (previous.hash(PASSWORD),))


def settings_of(stored_hash):
    return stored_hash.split("$")[3]


def login(user_id, password, between=None):
    row = db.execute("SELECT pw_hash FROM users WHERE id = ?", (user_id,)).fetchone()
    stored_hash = row[0]
    try:
        current.verify(stored_hash, password)
    except VerifyMismatchError:
        return "실패"
    if not current.check_needs_rehash(stored_hash):
        return "성공, 갱신 필요 없음"
    replacement = current.hash(password)
    if between:
        between()
    cursor = db.execute(
        "UPDATE users SET pw_hash = ? WHERE id = ? AND pw_hash = ?",
        (replacement, user_id, stored_hash),
    )
    return f"성공, 갱신 시도 -> 바뀐 행 {cursor.rowcount}개"


def stored_settings():
    return settings_of(db.execute("SELECT pw_hash FROM users WHERE id = 1").fetchone()[0])


print("저장된 설정:", stored_settings())
print("오답 로그인:", login(1, "wrong-password"))
print("저장된 설정:", stored_settings())
print("첫 정답 로그인:", login(1, PASSWORD))
print("저장된 설정:", stored_settings())
print("다음 정답 로그인:", login(1, PASSWORD))

# 검증과 갱신 사이에 사용자가 비밀번호를 바꾼 경우
db.execute("UPDATE users SET pw_hash = ? WHERE id = 1", (previous.hash(PASSWORD),))


def change_password_meanwhile():
    db.execute("UPDATE users SET pw_hash = ? WHERE id = 1", (current.hash("new-password-from-other-tab"),))


print("검증 뒤 다른 요청이 비밀번호를 바꿈:", login(1, PASSWORD, between=change_password_meanwhile))
print("새 비밀번호가 남아 있는가:", login(1, "new-password-from-other-tab"))

# ---------------------------------------------------------------------------
section("5. 서버마다 설정이 다를 때")
server_a = PasswordHasher(time_cost=2, memory_cost=19 * 1024, parallelism=1)
server_b = PasswordHasher(time_cost=3, memory_cost=19 * 1024, parallelism=1)
value = server_a.hash(PASSWORD)
for turn, server in enumerate([server_b, server_a, server_b, server_a], start=1):
    name = "A" if server is server_a else "B"
    server.verify(value, PASSWORD)
    if server.check_needs_rehash(value):
        value = server.hash(PASSWORD)
        print(f"로그인 {turn} -> 서버 {name}: 다시 해시, 저장 설정 {settings_of(value)}")
    else:
        print(f"로그인 {turn} -> 서버 {name}: 그대로")

# ---------------------------------------------------------------------------
section("6. 없는 사용자와 있는 사용자의 응답 시간")
known = {"alice": owasp_min.hash(PASSWORD)}
dummy_hash = owasp_min.hash("dummy-password-for-timing")


def naive_login(username, password):
    stored_hash = known.get(username)
    if stored_hash is None:
        return False
    try:
        return owasp_min.verify(stored_hash, password)
    except VerifyMismatchError:
        return False


def even_login(username, password):
    stored_hash = known.get(username, dummy_hash)
    try:
        ok = owasp_min.verify(stored_hash, password)
    except VerifyMismatchError:
        ok = False
    return ok and username in known


def median_ms(fn, *args, runs=15):
    samples = []
    for _ in range(runs):
        start = time.perf_counter()
        fn(*args)
        samples.append((time.perf_counter() - start) * 1000)
    return statistics.median(samples)


for label, fn in [("확인 없이 바로 반환", naive_login), ("더미 해시로도 검증", even_login)]:
    missing = median_ms(fn, "nobody", "wrong-password")
    present = median_ms(fn, "alice", "wrong-password")
    print(f"{label}: 없는 사용자 {missing:.3f} ms, 있는 사용자 {present:.3f} ms")

# ---------------------------------------------------------------------------
# 메모리는 Linux의 /proc/self/status로 잰다. 해시 직전의 VmRSS를 적고
# /proc/self/clear_refs에 5를 써서 최대값(VmHWM)을 초기화한 뒤, 해시 후의 VmHWM과 비교한다.
CHILD_COMMON = r"""
import sys, time
from argon2 import PasswordHasher

def status(key):
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith(key):
                return int(line.split()[1]) / 1024

def reset_peak():
    with open("/proc/self/clear_refs", "w") as f:
        f.write("5")
"""

MEASURE_CHILD = CHILD_COMMON + r"""
import statistics
t, m, p, runs = map(int, sys.argv[1:5])
ph = PasswordHasher(time_cost=t, memory_cost=m, parallelism=p)
samples, peaks = [], []
for _ in range(runs):
    before = status("VmRSS")
    reset_peak()
    start = time.perf_counter()
    ph.hash("only-a-local-example")
    samples.append((time.perf_counter() - start) * 1000)
    peaks.append(status("VmHWM") - before)
print(statistics.median(samples), max(peaks))
"""

CONCURRENT_CHILD = CHILD_COMMON + r"""
import concurrent.futures
t, m, p, workers, jobs = map(int, sys.argv[1:6])
ph = PasswordHasher(time_cost=t, memory_cost=m, parallelism=p)
with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
    list(pool.map(lambda _: None, range(workers)))  # 스레드를 미리 띄운다
    before = status("VmRSS")
    reset_peak()
    start = time.perf_counter()
    list(pool.map(lambda _: ph.hash("only-a-local-example"), range(jobs)))
    elapsed = time.perf_counter() - start
print(jobs / elapsed, status("VmHWM") - before)
"""


def run_child(code, *args):
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, *map(str, args)],
        check=True, capture_output=True, text=True,
    ).stdout.split()
    return float(out[0]), float(out[1])


if "--quick" not in sys.argv:
    section("7. 설정별 해시 한 번의 시간과 메모리 (이 기계)")
    print(f"Python {platform.python_version()}, argon2-cffi {version('argon2-cffi')}, "
          f"argon2-cffi-bindings {version('argon2-cffi-bindings')}, {platform.machine()}")
    cases = [
        ("OWASP m=19MiB t=2 p=1", 2, 19 * 1024, 1, 15),
        ("OWASP m=46MiB t=1 p=1", 1, 46 * 1024, 1, 15),
        ("OWASP m=7MiB t=5 p=1", 5, 7 * 1024, 1, 15),
        ("RFC 9106 둘째 m=64MiB t=3 p=4", 3, 64 * 1024, 4, 15),
        ("RFC 9106 첫째 m=2GiB t=1 p=4", 1, 2 * 1024 * 1024, 4, 3),
    ]
    print("| 설정 | 해시 1회 중앙값 | 해시 중 늘어난 RSS 최대 |")
    for label, t, m, p, runs in cases:
        ms, mib = run_child(MEASURE_CHILD, t, m, p, runs)
        print(f"| {label} | {ms:.1f} ms | {mib:.1f} MiB |")

    section("8. 동시에 몰린 로그인 32건 (m=19MiB t=2 p=1, 이 기계)")
    print(f"CPU 코어 {os.cpu_count()}개")
    for workers in (1, 4, 16):
        per_sec, mib = run_child(CONCURRENT_CHILD, 2, 19 * 1024, 1, workers, 32)
        print(f"스레드 {workers:>2}개: 초당 {per_sec:.0f}건, 해시 중 늘어난 RSS 최대 {mib:.1f} MiB")
