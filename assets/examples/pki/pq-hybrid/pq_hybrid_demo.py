"""X25519 + ML-KEM-768 하이브리드 키 교환과 Ed25519 + ML-DSA-65 이중 서명 실습.

학습용 예제다. TLS 1.3의 X25519MLKEM768 key_share 배치(RFC 10024)를 흉내 내지만
실제 TLS 핸드셰이크나 키 일정을 구현하지 않는다. 이중 서명 부분은 RFC 10073
(Composite ML-DSA)의 형식이 아니다.
"""
import hashlib
import os
import statistics
import time

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import mldsa, mlkem
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey,
    X25519PublicKey,
)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

MLKEM768_EK_LEN = 1184  # ML-KEM-768 캡슐화 키(공개 키)
MLKEM768_CT_LEN = 1088  # ML-KEM-768 암호문
X25519_LEN = 32


def x_pub(sk: X25519PrivateKey) -> bytes:
    return sk.public_key().public_bytes_raw()


def derive_key(shared: bytes, transcript: bytes) -> bytes:
    """공유 비밀과 트랜스크립트 해시로 AES-256 키를 만든다 (데모용 라벨)."""
    info = b"yep-demo pq-hybrid v1 " + hashlib.sha256(transcript).digest()
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=info).derive(shared)


def try_open(key: bytes, nonce: bytes, ct: bytes) -> str:
    try:
        return repr(AESGCM(key).decrypt(nonce, ct, None))
    except InvalidTag:
        return "InvalidTag"


# ---------------------------------------------------------------- 1. 핸드셰이크
print("== 1. X25519MLKEM768 형태의 키 공유 ==")
# 클라이언트: ML-KEM-768 키 쌍과 X25519 키 쌍을 만든다
c_kem = mlkem.MLKEM768PrivateKey.generate()
c_x = X25519PrivateKey.generate()
client_share = c_kem.public_key().public_bytes_raw() + x_pub(c_x)  # ML-KEM 먼저, X25519 뒤
print(f"client key_share: {len(client_share)} 바이트 "
      f"(ML-KEM 캡슐화 키 {MLKEM768_EK_LEN} + X25519 {X25519_LEN})")

# 서버: 앞 1184바이트로 캡슐화, 뒤 32바이트로 X25519
ek = mlkem.MLKEM768PublicKey.from_public_bytes(client_share[:MLKEM768_EK_LEN])
c_x_pub = X25519PublicKey.from_public_bytes(client_share[MLKEM768_EK_LEN:])
s_ss_m, kem_ct = ek.encapsulate()
s_x = X25519PrivateKey.generate()
s_ss_x = s_x.exchange(c_x_pub)
server_share = kem_ct + x_pub(s_x)  # ML-KEM 암호문 먼저, X25519 뒤
print(f"server key_share: {len(server_share)} 바이트 "
      f"(ML-KEM 암호문 {MLKEM768_CT_LEN} + X25519 {X25519_LEN})")

# 클라이언트: 앞 1088바이트를 역캡슐화, 뒤 32바이트로 X25519
c_ss_m = c_kem.decapsulate(server_share[:MLKEM768_CT_LEN])
c_ss_x = c_x.exchange(X25519PublicKey.from_public_bytes(server_share[MLKEM768_CT_LEN:]))

client_shared = c_ss_m + c_ss_x  # ML-KEM 공유 비밀 || X25519 공유 비밀
server_shared = s_ss_m + s_ss_x
print(f"결합한 공유 비밀: {len(client_shared)} 바이트, 양쪽 일치: {client_shared == server_shared}")

# ---------------------------------------------------------------- 2. 키 유도와 암호화
print("\n== 2. HKDF로 키 유도 후 AES-GCM ==")
transcript = client_share + server_share
k_client = derive_key(client_shared, transcript)
k_server = derive_key(server_shared, transcript)
nonce = os.urandom(12)
ct = AESGCM(k_server).encrypt(nonce, b"hello hybrid", None)
print(f"양쪽 키 일치: {k_client == k_server}, 키 앞 8바이트: {k_client[:8].hex()}")
print(f"클라이언트 복호화: {try_open(k_client, nonce, ct)}")

# ---------------------------------------------------------------- 3. 한쪽이 깨졌다고 가정
print("\n== 3. 한쪽 비밀만 아는 공격자 (가정 실험) ==")
guess = os.urandom(32)  # 공격자가 모르는 쪽은 추측할 수밖에 없다
k_knows_x = derive_key(guess + c_ss_x, transcript)  # X25519가 깨져 ss_x만 안다
k_knows_m = derive_key(c_ss_m + guess, transcript)  # ML-KEM이 깨져 ss_m만 안다
k_knows_both = derive_key(c_ss_m + c_ss_x, transcript)
print(f"X25519 비밀만 앎 -> 복호화: {try_open(k_knows_x, nonce, ct)}")
print(f"ML-KEM 비밀만 앎 -> 복호화: {try_open(k_knows_m, nonce, ct)}")
print(f"둘 다 앎       -> 복호화: {try_open(k_knows_both, nonce, ct)}")

# ---------------------------------------------------------------- 4. 순진한 결합
print("\n== 4. 순진한 결합 방식과 비교 ==")
xor = lambda a, b: bytes(p ^ q for p, q in zip(a, b))
delta = os.urandom(32)
pair1 = (c_ss_m, c_ss_x)
pair2 = (xor(c_ss_m, delta), xor(c_ss_x, delta))  # 두 값을 같은 delta로 바꾼 다른 쌍
print(f"서로 다른 두 입력 쌍: {pair1 != pair2}")
print(f"XOR 결합 결과 같음: {xor(*pair1) == xor(*pair2)}")
print(f"연결 후 HKDF 결과 같음: "
      f"{derive_key(pair1[0] + pair1[1], transcript) == derive_key(pair2[0] + pair2[1], transcript)}")
print(f"XOR는 순서를 구분하지 못함: {xor(c_ss_m, c_ss_x) == xor(c_ss_x, c_ss_m)}")
print(f"연결은 순서를 구분함: "
      f"{derive_key(c_ss_m + c_ss_x, transcript) != derive_key(c_ss_x + c_ss_m, transcript)}")
other_transcript = client_share + os.urandom(len(server_share))
print(f"같은 공유 비밀, 다른 트랜스크립트 -> 다른 키: "
      f"{derive_key(client_shared, transcript) != derive_key(client_shared, other_transcript)}")

# ---------------------------------------------------------------- 5. 크기 비교
print("\n== 5. 주고받는 크기 (바이트) ==")
x_only = (len(x_pub(X25519PrivateKey.generate())), len(x_pub(X25519PrivateKey.generate())))
kem_sk = mlkem.MLKEM768PrivateKey.generate()
kem_only = (len(kem_sk.public_key().public_bytes_raw()), len(kem_sk.public_key().encapsulate()[1]))
hybrid = (len(client_share), len(server_share))
for name, (c, s) in [("X25519 단독", x_only), ("ML-KEM-768 단독", kem_only), ("X25519MLKEM768", hybrid)]:
    print(f"{name:16s} 클라이언트 {c:5d}  서버 {s:5d}  합계 {c + s:5d}")


# ---------------------------------------------------------------- 6. 속도 (참고용)
def bench(fn, n=300):
    samples = []
    for _ in range(n):
        t = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - t) * 1e6)
    return statistics.median(samples)


def run_x():
    a, b = X25519PrivateKey.generate(), X25519PrivateKey.generate()
    a.exchange(b.public_key()); b.exchange(a.public_key())


def run_m():
    a = mlkem.MLKEM768PrivateKey.generate()
    ss, c = a.public_key().encapsulate()
    a.decapsulate(c)


def run_h():
    run_x(); run_m()


print("\n== 6. 한 번의 교환에 드는 시간 (중앙값, 이 기계 기준) ==")
for name, fn in [("X25519 단독", run_x), ("ML-KEM-768 단독", run_m), ("하이브리드", run_h)]:
    print(f"{name:16s} {bench(fn):7.1f} 마이크로초")

# ---------------------------------------------------------------- 7. 이중 서명
print("\n== 7. Ed25519 + ML-DSA-65 이중 서명 (RFC 10073 형식 아님) ==")
LABEL = b"yep-demo dual-sig v1"  # 이 조합 전용 도메인 라벨
msg = b"firmware v2.3.1 sha256=..."
m_prime = LABEL + hashlib.sha512(msg).digest()  # 라벨 || 메시지 해시

ed_sk, pq_sk = Ed25519PrivateKey.generate(), mldsa.MLDSA65PrivateKey.generate()
ed_pk, pq_pk = ed_sk.public_key(), pq_sk.public_key()
pq_sig, ed_sig = pq_sk.sign(m_prime), ed_sk.sign(m_prime)
dual_sig = pq_sig + ed_sig
PQ_SIG_LEN = len(pq_sig)
print(f"공개 키: Ed25519 {len(ed_pk.public_bytes_raw())}, ML-DSA-65 {len(pq_pk.public_bytes_raw())} 바이트")
print(f"서명: ML-DSA-65 {len(pq_sig)} + Ed25519 {len(ed_sig)} = {len(dual_sig)} 바이트")


def ok(fn) -> bool:
    try:
        fn()
        return True
    except InvalidSignature:
        return False


def verify_dual(sig: bytes, message: bytes) -> bool:
    mp = LABEL + hashlib.sha512(message).digest()
    pq_ok = ok(lambda: pq_pk.verify(sig[:PQ_SIG_LEN], mp))
    ed_ok = ok(lambda: ed_pk.verify(sig[PQ_SIG_LEN:], mp))
    return pq_ok and ed_ok  # 둘 다 통과해야 한다 (AND)


def flip(b: bytes, i: int) -> bytes:
    return b[:i] + bytes([b[i] ^ 1]) + b[i + 1:]


print(f"정상 서명: {verify_dual(dual_sig, msg)}")
print(f"Ed25519 부분 1비트 변조: {verify_dual(flip(dual_sig, PQ_SIG_LEN + 5), msg)}")
print(f"ML-DSA 부분 1비트 변조: {verify_dual(flip(dual_sig, 5), msg)}")
print(f"다른 메시지: {verify_dual(dual_sig, b'firmware v9.9.9')}")
# 떼어 내기: ML-DSA 부분만 뽑아 원래 메시지의 단독 서명처럼 내민다
print(f"ML-DSA 부분만 떼어 원문 단독 서명으로 검증: {ok(lambda: pq_pk.verify(pq_sig, msg))}")
print(f"Ed25519 부분만 떼어 원문 단독 서명으로 검증: {ok(lambda: ed_pk.verify(ed_sig, msg))}")
