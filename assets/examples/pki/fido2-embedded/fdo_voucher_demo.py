"""FDO 소유권 바우처(Ownership Voucher)의 '서명된 공개 키 사슬' 개념을 재현하는 단순화 예제.

실제 FDO 바우처(FDO 2.0, 2026-04-02 Proposed Standard)는 OVHeader, OVHeaderHMac,
OVDevCertChain, OVEntries를 CBOR/COSE(COSE_Sign1)로 담는다. 이 예제는 그 형식이 아니다.
- 헤더: GUID, 기기 정보, 랑데부 주소, 제조사 공개 키만 담는다.
- 각 항목: 이전 항목(첫 항목은 헤더)의 해시, 헤더 해시, 다음 소유자 공개 키를
  CBOR로 묶고, 직전 소유자 키로 ECDSA P-256 서명한다.
- 기기는 제조 때 받은 '제조사 키 해시'만 갖고 있다.
"""
import hashlib
import os

import cbor2
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec


class VoucherError(Exception):
    pass


def pub_bytes(key) -> bytes:
    return key.public_key().public_bytes(serialization.Encoding.X962,
                                         serialization.PublicFormat.UncompressedPoint)


def load_pub(raw: bytes):
    return ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), raw)


def sha256(b: bytes) -> bytes:
    return hashlib.sha256(b).digest()


def new_voucher(mfg_key, guid: bytes, rv: str) -> dict:
    header = cbor2.dumps({"guid": guid, "deviceInfo": "demo-sensor", "rvInfo": rv,
                          "mfgPubKey": pub_bytes(mfg_key)}, canonical=True)
    return {"header": header, "entries": []}


def extend(voucher: dict, current_owner_key, next_owner_pub: bytes) -> None:
    """현재 소유자가 다음 소유자에게 넘긴다. 첫 확장은 제조사 키로 서명한다."""
    prev = voucher["entries"][-1]["payload"] if voucher["entries"] else voucher["header"]
    payload = cbor2.dumps({"hashPrevEntry": sha256(prev), "hashHeader": sha256(voucher["header"]),
                           "nextPubKey": next_owner_pub}, canonical=True)
    sig = current_owner_key.sign(payload, ec.ECDSA(hashes.SHA256()))
    voucher["entries"].append({"payload": payload, "sig": sig})


def verify(voucher: dict, device_mfg_key_hash: bytes) -> bytes:
    """기기 쪽 검증. 마지막 항목의 공개 키(현재 소유자 키)를 돌려준다."""
    header = cbor2.loads(voucher["header"])
    if sha256(header["mfgPubKey"]) != device_mfg_key_hash:
        raise VoucherError("헤더의 제조사 키가 기기에 저장된 해시와 다르다")
    signer = header["mfgPubKey"]
    prev = voucher["header"]
    if not voucher["entries"]:
        raise VoucherError("항목이 없다")
    for i, e in enumerate(voucher["entries"]):
        p = cbor2.loads(e["payload"])
        if p["hashPrevEntry"] != sha256(prev):
            raise VoucherError(f"항목 {i}: 이전 항목 해시가 맞지 않는다 (사슬 끊김)")
        if p["hashHeader"] != sha256(voucher["header"]):
            raise VoucherError(f"항목 {i}: 헤더 해시가 맞지 않는다")
        try:
            load_pub(signer).verify(e["sig"], e["payload"], ec.ECDSA(hashes.SHA256()))
        except InvalidSignature:
            raise VoucherError(f"항목 {i}: 직전 소유자 키로 서명되지 않았다")
        signer, prev = p["nextPubKey"], e["payload"]
    return signer


def prove_owner(owner_key, owner_pub_from_voucher: bytes) -> bool:
    """TO2에서 소유자가 바우처 끝의 키를 실제로 가졌는지 nonce 서명으로 증명."""
    nonce = os.urandom(16)
    sig = owner_key.sign(nonce, ec.ECDSA(hashes.SHA256()))
    try:
        load_pub(owner_pub_from_voucher).verify(sig, nonce, ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False


def main() -> None:
    mfg = ec.generate_private_key(ec.SECP256R1())
    distributor = ec.generate_private_key(ec.SECP256R1())
    owner = ec.generate_private_key(ec.SECP256R1())
    guid = bytes(range(16))

    # 제조(DI): 기기에는 GUID와 제조사 키 해시가 들어간다
    device_mfg_hash = sha256(pub_bytes(mfg))
    v = new_voucher(mfg, guid, "https://rv.example.net")
    extend(v, mfg, pub_bytes(distributor))   # 제조사 -> 유통사
    extend(v, distributor, pub_bytes(owner))  # 유통사 -> 최종 소유자
    print("== 1. 바우처 만들기 ==")
    print(f"헤더 {len(v['header'])}바이트, 항목 {len(v['entries'])}개")
    for i, e in enumerate(v["entries"]):
        print(f"  항목 {i}: payload {len(e['payload'])}바이트, 서명자={'제조사' if i == 0 else '유통사'}")

    print("\n== 2. 기기의 검증 (TO2 일부) ==")
    final = verify(v, device_mfg_hash)
    print(f"사슬 검증: 성공, 마지막 키 = 최종 소유자 키: {final == pub_bytes(owner)}")
    print(f"소유자 nonce 서명 증명: {prove_owner(owner, final)}")
    print(f"유통사가 소유자 행세: {prove_owner(distributor, final)}")

    print("\n== 3. 실패 사례 ==")
    cases = []

    t = {"header": v["header"], "entries": [dict(e) for e in v["entries"]]}
    p = cbor2.loads(t["entries"][1]["payload"])
    attacker = ec.generate_private_key(ec.SECP256R1())
    p["nextPubKey"] = pub_bytes(attacker)
    t["entries"][1]["payload"] = cbor2.dumps(p, canonical=True)
    cases.append(("마지막 항목의 소유자 키를 공격자 키로 교체", t))

    t2 = {"header": v["header"], "entries": [v["entries"][0]]}
    extend(t2, attacker, pub_bytes(attacker))
    cases.append(("공격자가 자기 키로 항목 추가", t2))

    t3 = {"header": v["header"], "entries": [v["entries"][1]]}
    cases.append(("첫 항목을 빼고 둘째 항목만 제출", t3))

    for label, voucher in cases:
        try:
            verify(voucher, device_mfg_hash)
            print(f"{label}: 통과(문제)")
        except VoucherError as e:
            print(f"{label}: {e}")

    other_mfg = ec.generate_private_key(ec.SECP256R1())
    fake = new_voucher(other_mfg, guid, "https://rv.example.net")
    extend(fake, other_mfg, pub_bytes(attacker))
    try:
        verify(fake, device_mfg_hash)
    except VoucherError as e:
        print(f"다른 제조사 키로 만든 바우처: {e}")

    print("\n== 4. 서명만으로 막을 수 없는 것: 이중 확장 ==")
    buyer_b = ec.generate_private_key(ec.SECP256R1())
    copy_b = {"header": v["header"], "entries": [v["entries"][0]]}
    extend(copy_b, distributor, pub_bytes(buyer_b))  # 유통사가 같은 기기를 B에게도 넘김
    a_ok = verify(v, device_mfg_hash) == pub_bytes(owner)
    b_ok = verify(copy_b, device_mfg_hash) == pub_bytes(buyer_b)
    print(f"구매자 A의 바우처 검증: {a_ok}, 구매자 B의 바우처 검증: {b_ok}")
    print("서명 사슬 검사만으로는 두 바우처를 구별할 수 없다.")


if __name__ == "__main__":
    main()
