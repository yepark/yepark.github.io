"""HKDF 실습: RFC 5869 테스트 벡터, 라이브러리 비교, X25519 공유 비밀에서 용도별 키 나누기.

실행: python3 hkdf_demo.py
필요: cryptography (pip install cryptography)
"""
import hashlib
import hmac
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

HASH_LEN = hashlib.sha256().digest_size


def hkdf_extract(salt: bytes, ikm: bytes) -> bytes:
    if not salt:
        salt = b"\x00" * HASH_LEN  # RFC 5869: salt가 없으면 HashLen 길이의 0 바이트
    return hmac.new(salt, ikm, hashlib.sha256).digest()


def hkdf_expand(prk: bytes, info: bytes, length: int) -> bytes:
    if length > 255 * HASH_LEN:
        raise ValueError(f"출력 길이 상한 초과: {length} > {255 * HASH_LEN}")
    okm, block = b"", b""
    counter = 1
    while len(okm) < length:
        block = hmac.new(prk, block + info + bytes([counter]), hashlib.sha256).digest()
        okm += block
        counter += 1
    return okm[:length]


def hkdf(salt: bytes, ikm: bytes, info: bytes, length: int) -> bytes:
    return hkdf_expand(hkdf_extract(salt, ikm), info, length)


def section(title: str) -> None:
    print(f"\n== {title} ==")


# 1. RFC 5869 Appendix A.1 (Test Case 1)
section("1. RFC 5869 Test Case 1")
ikm = bytes.fromhex("0b" * 22)
salt = bytes.fromhex("000102030405060708090a0b0c")
info = bytes.fromhex("f0f1f2f3f4f5f6f7f8f9")
expected_prk = bytes.fromhex(
    "077709362c2e32df0ddc3f0dc47bba6390b6c73bb50f9c3122ec844ad7c2b3e5")
expected_okm = bytes.fromhex(
    "3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
    "34007208d5b887185865")
prk = hkdf_extract(salt, ikm)
okm = hkdf_expand(prk, info, 42)
print("PRK 일치:", prk == expected_prk)
print("OKM 일치:", okm == expected_okm)
print("OKM:", okm.hex())

# 2. 직접 구현과 라이브러리 결과 비교
section("2. 직접 구현과 cryptography HKDF 비교")
lib_okm = HKDF(algorithm=hashes.SHA256(), length=42, salt=salt, info=info).derive(ikm)
print("결과 같음:", lib_okm == okm)

# 3. 출력 길이 상한
section("3. 출력 길이 상한 (SHA-256)")
print("최대 길이:", 255 * HASH_LEN, "바이트")
print("8160바이트 길이:", len(hkdf(b"", b"secret", b"", 8160)))
try:
    hkdf(b"", b"secret", b"", 8161)
except ValueError as e:
    print("8161바이트:", e)
try:
    HKDF(algorithm=hashes.SHA256(), length=8161, salt=None, info=b"")
except ValueError as e:
    print("cryptography:", e)

# 4. X25519 공유 비밀에서 용도별 키 나누기
section("4. X25519 공유 비밀 -> 용도별 키")
alice = X25519PrivateKey.generate()
bob = X25519PrivateKey.generate()
shared_a = alice.exchange(bob.public_key())
shared_b = bob.exchange(alice.public_key())
print("공유 비밀 길이:", len(shared_a), "바이트, 양쪽 일치:", shared_a == shared_b)

session_salt = os.urandom(16)  # 핸드셰이크에서 양쪽이 공유한다고 가정한 값

def derive(shared: bytes, label: bytes) -> bytes:
    return hkdf(session_salt, shared, b"yep-demo v1 " + label, 32)

keys_a = {name: derive(shared_a, name.encode()) for name in ("c2s key", "s2c key", "export key")}
keys_b = {name: derive(shared_b, name.encode()) for name in ("c2s key", "s2c key", "export key")}
for name in keys_a:
    print(f"{name}: 양쪽 일치={keys_a[name] == keys_b[name]} 앞 8바이트={keys_a[name][:8].hex()}")
print("c2s와 s2c가 다른 키:", keys_a["c2s key"] != keys_a["s2c key"])

# 5. 계약이 어긋나면 복호화가 실패한다
section("5. info 라벨이 어긋날 때")
nonce = os.urandom(12)
ciphertext = AESGCM(keys_a["c2s key"]).encrypt(nonce, b"hello", b"")
wrong_key = hkdf(session_salt, shared_b, b"yep-demo v2 c2s key", 32)
print("올바른 라벨로 복호화:", AESGCM(keys_b["c2s key"]).decrypt(nonce, ciphertext, b""))
try:
    AESGCM(wrong_key).decrypt(nonce, ciphertext, b"")
except InvalidTag:
    print("버전 문자열만 다른 라벨(v2)로 복호화: InvalidTag")

section("6. salt가 어긋날 때")
other_salt_key = hkdf(os.urandom(16), shared_b, b"yep-demo v1 c2s key", 32)
try:
    AESGCM(other_salt_key).decrypt(nonce, ciphertext, b"")
except InvalidTag:
    print("다른 salt로 만든 키로 복호화: InvalidTag")
