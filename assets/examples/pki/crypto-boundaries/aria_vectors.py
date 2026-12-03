"""Public RFC vectors and a CBC integrity counterexample. Not an encryption API."""

import os
import shutil
import subprocess


OPENSSL = os.environ.get("OPENSSL", "openssl")
VECTORS = [
    ("000102030405060708090a0b0c0d0e0f", "d718fbd6ab644c739da95f3be6451778"),
    ("000102030405060708090a0b0c0d0e0f1011121314151617", "26449c1805dbe7aa25a468ce263a9e79"),
    ("000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f", "f92bd7c79fb72e2f2b8f80c1972d24fc"),
]
PLAINTEXT = bytes.fromhex("00112233445566778899aabbccddeeff")


def run_cipher(name, key, data, *, decrypt=False, iv=None, padded=False):
    if len(key) not in (16, 24, 32):
        raise ValueError("ARIA key must contain 16, 24 or 32 bytes")
    if not padded and len(data) % 16:
        raise ValueError("Unpadded input must be a multiple of 16 bytes")
    if iv is not None and len(iv) != 16:
        raise ValueError("CBC IV must contain 16 bytes")
    command = [OPENSSL, "enc", f"-aria-{len(key) * 8}-{name}", "-K", key.hex(), "-nosalt"]
    if not padded:
        command.append("-nopad")
    if decrypt:
        command.append("-d")
    if iv is not None:
        command += ["-iv", iv.hex()]
    return subprocess.run(command, input=data, capture_output=True, check=True).stdout


def main():
    if shutil.which(OPENSSL) is None:
        raise SystemExit("Install OpenSSL 3.x or set OPENSSL to its executable path")
    print(subprocess.check_output([OPENSSL, "version"], text=True).strip())
    for key_hex, expected in VECTORS:
        key = bytes.fromhex(key_hex)
        encrypted = run_cipher("ecb", key, PLAINTEXT)
        assert encrypted.hex() == expected
        assert run_cipher("ecb", key, encrypted, decrypt=True) == PLAINTEXT
        print(f"PASS ARIA-{len(key) * 8}: {encrypted.hex()}; decrypt=original")

    for bad_key, bad_data, bad_iv in [(b"short", PLAINTEXT, None), (bytes(16), b"short", None), (bytes(16), PLAINTEXT, b"short")]:
        try:
            run_cipher("cbc" if bad_iv else "ecb", bad_key, bad_data, iv=bad_iv)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid input was accepted")
    print("PASS invalid key/block/IV lengths rejected by study wrapper")

    key = bytes.fromhex(VECTORS[0][0])
    iv = bytes(range(16))
    message = b"amount=1000;to=B;"
    encrypted = run_cipher("cbc", key, message, iv=iv, padded=True)
    assert run_cipher("cbc", key, encrypted, decrypt=True, iv=iv, padded=True) == message
    changed_iv = bytes([iv[0] ^ 1]) + iv[1:]
    changed = run_cipher("cbc", key, encrypted, decrypt=True, iv=changed_iv, padded=True)
    assert changed == bytes([message[0] ^ 1]) + message[1:]
    print(f"PASS CBC IV modification: {message!r} -> {changed!r}; decryption succeeded")
    print("ALL ARIA STUDY CHECKS PASSED")


if __name__ == "__main__":
    main()
