"""RSA 암호화와 서명의 제한을 직접 확인한다. 키는 실행할 때 새로 만들고 저장하지 않는다."""
import os

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
public_key = private_key.public_key()


def oaep(algorithm):
    return padding.OAEP(mgf=padding.MGF1(algorithm), algorithm=algorithm, label=None)


def pss(salt_length, mgf_hash=None):
    return padding.PSS(mgf=padding.MGF1(mgf_hash or hashes.SHA256()), salt_length=salt_length)


def verify(name, signature, message, scheme):
    try:
        public_key.verify(signature, message, scheme, hashes.SHA256())
        print(f"  {name}: 통과")
    except InvalidSignature:
        print(f"  {name}: 실패")


print("[1] OAEP로 한 번에 넣을 수 있는 길이")
for label, algorithm in [("SHA-256", hashes.SHA256()), ("SHA-512", hashes.SHA512())]:
    limit = 256 - 2 * algorithm.digest_size - 2
    for length in (limit, limit + 1):
        try:
            encrypted = public_key.encrypt(b"a" * length, oaep(algorithm))
            print(f"  {label} {length}바이트: 암호문 {len(encrypted)}바이트")
        except ValueError as error:
            print(f"  {label} {length}바이트: ValueError {str(error)[:60]}")

print("[2] 같은 글을 두 번 암호화")
first = public_key.encrypt(b"hello", oaep(hashes.SHA256()))
second = public_key.encrypt(b"hello", oaep(hashes.SHA256()))
print(f"  암호문이 같은가: {first == second}")
print(f"  5바이트를 넣은 암호문: {len(first)}바이트")

print("[3] OAEP 해시를 다르게 주고 복호화")
try:
    private_key.decrypt(first, oaep(hashes.SHA1()))
    print("  복호화됨")
except ValueError as error:
    print(f"  ValueError {error}")

print("[4] PSS 서명 검증")
message = b"pay 100"
signature = private_key.sign(message, pss(32), hashes.SHA256())
verify("같은 설정", signature, message, pss(32))
verify("salt 길이만 다름(20)", signature, message, pss(20))
verify("MGF1 해시만 다름(SHA-1)", signature, message, pss(32, hashes.SHA1()))
verify("원문 한 글자 다름", signature, b"pay 900", pss(32))
verify("salt 길이 자동", signature, message, pss(padding.PSS.AUTO))

print("[5] 같은 글을 두 번 서명")
again = private_key.sign(message, pss(32), hashes.SHA256())
print(f"  PSS 서명이 같은가: {signature == again}")
old = [private_key.sign(message, padding.PKCS1v15(), hashes.SHA256()) for _ in range(2)]
print(f"  PKCS#1 v1.5 서명이 같은가: {old[0] == old[1]}")
print(f"  서명 길이: PSS {len(signature)}, v1.5 {len(old[0])}바이트")

print("[6] 1MB를 AES-GCM과 RSA로 나눠 암호화")
data = os.urandom(1_000_000)
key = AESGCM.generate_key(bit_length=256)
nonce = os.urandom(12)
body = AESGCM(key).encrypt(nonce, data, None)
wrapped = public_key.encrypt(key, oaep(hashes.SHA256()))
opened_key = private_key.decrypt(wrapped, oaep(hashes.SHA256()))
opened = AESGCM(opened_key).decrypt(nonce, body, None)
print(f"  RSA로 감싼 키 {len(wrapped)}바이트, 본문 {len(body)}바이트")
print(f"  원래 데이터와 같은가: {opened == data}")
