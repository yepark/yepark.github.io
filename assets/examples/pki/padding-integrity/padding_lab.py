import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def pad(data):
    context = padding.PKCS7(128).padder()
    return context.update(data) + context.finalize()


def unpad(data):
    context = padding.PKCS7(128).unpadder()
    return context.update(data) + context.finalize()


for size in (0, 1, 15, 16, 17, 31, 32):
    original = b"A" * size
    padded = pad(original)
    added = 16 - size % 16
    assert len(padded) == size + added
    assert padded[-added:] == bytes([added]) * added
    assert unpad(padded) == original
    print(f"bytes={size:2}, padded={len(padded):2}, tail={padded[-1]:02x}")

for tail in (b"A" * 12 + bytes([4, 4, 3, 4]), b"A" * 15 + b"\x00"):
    try:
        unpad(tail)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid padding accepted")
print("malformed padding: rejected=2")

key = os.urandom(32)
iv = os.urandom(16)
plain = b"role=user;uid=7;"
encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
ciphertext = encryptor.update(pad(plain)) + encryptor.finalize()
changed_iv = bytearray(iv)
for index, (before, after) in enumerate(zip(b"user", b"root"), start=5):
    changed_iv[index] ^= before ^ after
decryptor = Cipher(algorithms.AES(key), modes.CBC(bytes(changed_iv))).decryptor()
changed_plain = unpad(decryptor.update(ciphertext) + decryptor.finalize())
assert changed_plain == b"role=root;uid=7;"
print(f"CBC valid padding, altered plaintext={changed_plain!r}")

aead = AESGCM(AESGCM.generate_key(bit_length=256))
nonce = os.urandom(12)
aad = b"profile:v1"
sealed = aead.encrypt(nonce, plain, aad)
assert len(sealed) == len(plain) + 16
assert aead.decrypt(nonce, sealed, aad) == plain


def flip(data, index):
    result = bytearray(data)
    result[index] ^= 1
    return bytes(result)


for label, candidate_nonce, candidate_data, candidate_aad in (
    ("ciphertext", nonce, flip(sealed, 0), aad),
    ("tag", nonce, flip(sealed, -1), aad),
    ("nonce", flip(nonce, 0), sealed, aad),
    ("AAD", nonce, sealed, b"profile:v2"),
):
    try:
        aead.decrypt(candidate_nonce, candidate_data, candidate_aad)
    except InvalidTag:
        print(f"GCM rejected={label}")
    else:
        raise AssertionError(f"accepted altered {label}")
print("GCM roundtrip=ok, tampering rejected=4")
