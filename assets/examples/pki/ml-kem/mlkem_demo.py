"""ML-KEM(FIPS 203) 실행 예제.

cryptography 50.0.1의 MLKEM768 / MLKEM1024로 키 생성, 캡슐화, 역캡슐화를 해 보고
크기, 암묵적 거부(implicit rejection), HKDF + AES-GCM 연결, 대략적인 속도를 확인한다.
키와 공유 비밀은 실행할 때마다 새로 만들어지므로 값은 매번 다르다.
"""

import os
import time

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import mlkem
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

PARAMS = {
    "ML-KEM-768": (mlkem.MLKEM768PrivateKey, mlkem.MLKEM768PublicKey),
    "ML-KEM-1024": (mlkem.MLKEM1024PrivateKey, mlkem.MLKEM1024PublicKey),
}


def section(title: str) -> None:
    print(f"\n== {title} ==")


def flip_one_byte(data: bytes, index: int = 0) -> bytes:
    b = bytearray(data)
    b[index] ^= 0x01
    return bytes(b)


# 1. 라이브러리가 제공하는 파라미터 세트
section("1. 제공되는 파라미터 세트")
import cryptography  # noqa: E402
from cryptography.hazmat.backends.openssl.backend import backend
print("cryptography:", cryptography.__version__, "/", backend.openssl_version_text())
print("모듈의 키 클래스:", sorted(n for n in dir(mlkem) if n.startswith("MLKEM")))
print("ML-KEM-512 클래스 있음:", hasattr(mlkem, "MLKEM512PrivateKey"))

# 2. 키 생성 -> 캡슐화 -> 역캡슐화, 크기 측정
section("2. 키 생성, 캡슐화, 역캡슐화")
for name, (cls, pub_cls) in PARAMS.items():
    dk = cls.generate()                      # 받는 쪽: 키 쌍 생성
    ek = dk.public_key()                     # 캡슐화 키(공개 키)
    ek_bytes = ek.public_bytes_raw()         # 이것을 보내는 쪽에 전달
    sender_ek = pub_cls.from_public_bytes(ek_bytes)
    ss_sender, ct = sender_ek.encapsulate()  # 보내는 쪽: (공유 비밀, 암호문)
    ss_receiver = dk.decapsulate(ct)         # 받는 쪽: 암호문 -> 공유 비밀
    print(f"[{name}]")
    print(f"  캡슐화 키(공개 키): {len(ek_bytes)} 바이트")
    print(f"  개인 키 raw(시드): {len(dk.private_bytes_raw())} 바이트")
    print(f"  암호문: {len(ct)} 바이트")
    print(f"  공유 비밀: {len(ss_sender)} 바이트, 앞 8바이트={ss_sender[:8].hex()}")
    print(f"  양쪽 공유 비밀 일치: {ss_sender == ss_receiver}")

x_priv = X25519PrivateKey.generate()
print("[X25519]")
print(f"  공개 키: {len(x_priv.public_key().public_bytes_raw())} 바이트")
print(f"  개인 키: {len(x_priv.private_bytes_raw())} 바이트")
print(f"  공유 비밀: {len(x_priv.exchange(X25519PrivateKey.generate().public_key()))} 바이트")

# 3. 개인 키는 64바이트 시드로 저장된다
section("3. 개인 키 시드 왕복")
dk = mlkem.MLKEM768PrivateKey.generate()
seed = dk.private_bytes_raw()
restored = mlkem.MLKEM768PrivateKey.from_seed_bytes(seed)
same_pub = restored.public_key().public_bytes_raw() == dk.public_key().public_bytes_raw()
print("시드 길이:", len(seed), "바이트")
print("시드에서 복원한 키의 공개 키가 같음:", same_pub)
ss, ct = dk.public_key().encapsulate()
print("복원한 키로 역캡슐화한 공유 비밀이 같음:", restored.decapsulate(ct) == ss)
pkcs8 = dk.private_bytes(
    serialization.Encoding.DER,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
)
print("PKCS#8 DER 길이:", len(pkcs8), "바이트 (시드 64바이트 + ASN.1 머리)")
try:
    mlkem.MLKEM768PrivateKey.from_seed_bytes(seed[:32])
except ValueError as e:
    print("32바이트 시드:", type(e).__name__)

# 4. 암묵적 거부: 암호문 1바이트 변조
section("4. 암호문 1바이트 변조 (암묵적 거부)")
dk = mlkem.MLKEM768PrivateKey.generate()
ss, ct = dk.public_key().encapsulate()
bad_ct = flip_one_byte(ct, 0)
k1 = dk.decapsulate(bad_ct)   # 예외가 나지 않는다
k2 = dk.decapsulate(bad_ct)
print("예외 없이 반환됨, 길이:", len(k1), "바이트")
print("원래 공유 비밀과 같음:", k1 == ss)
print("같은 변조 암호문을 두 번 넣으면 같은 값:", k1 == k2)
bad_ct2 = flip_one_byte(ct, len(ct) - 1)
print("다른 위치를 변조하면 또 다른 값:", dk.decapsulate(bad_ct2) != k1)
try:
    dk.decapsulate(ct[:-1])
except ValueError as e:
    print("길이가 틀린 암호문(1087바이트):", type(e).__name__)
_, ct1024 = mlkem.MLKEM1024PrivateKey.generate().public_key().encapsulate()
try:
    dk.decapsulate(ct1024)
except ValueError as e:
    print("ML-KEM-1024 암호문을 768 키에:", type(e).__name__)

# 5. 다른 개인 키로 역캡슐화
section("5. 다른 개인 키로 역캡슐화")
other = mlkem.MLKEM768PrivateKey.generate()
k_other = other.decapsulate(ct)
print("예외 없이 반환됨, 길이:", len(k_other), "바이트")
print("원래 공유 비밀과 같음:", k_other == ss)

# 6. 공유 비밀 -> HKDF -> AES-GCM
section("6. HKDF로 AES-256-GCM 키 유도")


def derive_aead_key(shared: bytes) -> bytes:
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"yep-demo v1 mlkem768 c2s aes-256-gcm",
    ).derive(shared)


dk = mlkem.MLKEM768PrivateKey.generate()
ss_sender, ct = dk.public_key().encapsulate()
key_sender = derive_aead_key(ss_sender)
nonce = os.urandom(12)
msg = b"hello, post-quantum"
sealed = AESGCM(key_sender).encrypt(nonce, msg, None)
print("AES-GCM 키 길이:", len(key_sender), "바이트")
print("암호화 결과 길이:", len(sealed), "바이트 (평문 19 + 태그 16)")

key_receiver = derive_aead_key(dk.decapsulate(ct))
print("받는 쪽 키 일치:", key_receiver == key_sender)
print("정상 복호화:", AESGCM(key_receiver).decrypt(nonce, sealed, None))

key_tampered = derive_aead_key(dk.decapsulate(flip_one_byte(ct, 100)))
try:
    AESGCM(key_tampered).decrypt(nonce, sealed, None)
except InvalidTag:
    print("변조된 KEM 암호문에서 유도한 키로 복호화: InvalidTag")

# 7. 대략적인 속도 (이 컨테이너 기준)
section("7. 연산당 시간 (이 실행 환경 기준, 실행마다 다름)")
ROUNDS, N = 7, 500


def bench(label, fn):
    fn()  # 예열
    per_round = []
    for _ in range(ROUNDS):
        t0 = time.perf_counter()
        for _ in range(N):
            fn()
        per_round.append((time.perf_counter() - t0) / N * 1e6)
    per_round.sort()
    print(f"{label}: 중앙값 {per_round[ROUNDS // 2]:.1f} µs (최소 {per_round[0]:.1f})")


for name, (cls, _) in PARAMS.items():
    dk = cls.generate()
    ek = dk.public_key()
    _, ct = ek.encapsulate()
    bench(f"{name} 키 생성", cls.generate)
    bench(f"{name} 캡슐화", ek.encapsulate)
    bench(f"{name} 역캡슐화", lambda: dk.decapsulate(ct))

xa = X25519PrivateKey.generate()
xb_pub = X25519PrivateKey.generate().public_key()
bench("X25519 키 생성", X25519PrivateKey.generate)
bench("X25519 키 생성+교환 (보내는 쪽)", lambda: X25519PrivateKey.generate().exchange(xb_pub))
bench("X25519 교환", lambda: xa.exchange(xb_pub))
