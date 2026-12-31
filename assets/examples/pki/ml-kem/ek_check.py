"""받은 ML-KEM-768 캡슐화 키를 cryptography가 검사하는지 확인한다.

FIPS 203 7.2절의 캡슐화 키 검사는 두 가지다.
1. 형식 검사: 길이가 384k+32 바이트인가 (768은 k=3, 1184바이트)
2. 모듈러스 검사: 12비트로 묶인 계수가 모두 0 이상 q-1(3328) 이하인가
"""
from cryptography.hazmat.primitives.asymmetric.mlkem import (
    MLKEM768PrivateKey,
    MLKEM768PublicKey,
)

Q = 3329
K = 3


def decode12(data: bytes) -> list[int]:
    """3바이트마다 12비트 계수 두 개를 꺼낸다 (FIPS 203 ByteDecode12)."""
    out = []
    for i in range(0, len(data), 3):
        x = data[i] | (data[i + 1] << 8) | (data[i + 2] << 16)
        out += [x & 0xFFF, (x >> 12) & 0xFFF]
    return out


def encode12(coeffs: list[int]) -> bytes:
    """12비트 계수 두 개를 3바이트로 묶는다 (FIPS 203 ByteEncode12)."""
    out = bytearray()
    for i in range(0, len(coeffs), 2):
        x = coeffs[i] | (coeffs[i + 1] << 12)
        out += bytes([x & 0xFF, (x >> 8) & 0xFF, (x >> 16) & 0xFF])
    return bytes(out)


def try_load(label: str, data: bytes) -> None:
    try:
        public_key = MLKEM768PublicKey.from_public_bytes(data)
    except ValueError as e:
        print(f"{label} ({len(data)}바이트): 불러오기 거부 - ValueError: {e}")
        return
    _, ciphertext = public_key.encapsulate()
    print(f"{label} ({len(data)}바이트): 불러오기 통과, 캡슐화 암호문 {len(ciphertext)}바이트")


ek = MLKEM768PrivateKey.generate().public_key().public_bytes_raw()
coeffs = decode12(ek[: 384 * K])
rho = ek[384 * K :]
print(f"캡슐화 키 {len(ek)}바이트 = 계수 {len(coeffs)}개 x 12비트 + rho {len(rho)}바이트")
print(f"정상 키의 계수 범위: {min(coeffs)} ~ {max(coeffs)}")

try_load("정상 키", ek)

for value in (Q, 4095):
    changed = coeffs[:]
    changed[0] = value
    try_load(f"첫 계수만 {value}로 바꾼 키", encode12(changed) + rho)

try_load("마지막 1바이트를 뺀 키", ek[:-1])
