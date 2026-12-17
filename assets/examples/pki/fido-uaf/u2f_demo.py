"""FIDO U2F 1.2 Raw Message Formats의 등록·인증 메시지를 바이트 단위로 재현하는 학습용 예제.

메시지 배치와 서명 대상은 FIDO U2F Raw Message Formats v1.2(2017-04-11)를 따른다.
키 핸들 만들기는 규격이 정하지 않으므로, 여기서는 기기 비밀 키로 개인 키를
AES-GCM으로 감싸고 application parameter를 AAD로 묶는 한 가지 방식을 골랐다.
APDU·HID 전송 계층은 생략했다.
"""
import hashlib
import json
import os
import struct

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from uaf_demo import make_cert


class U2fError(Exception):
    pass


class SoftU2fToken:
    def __init__(self):
        self.device_secret = AESGCM.generate_key(bit_length=256)
        self.counter = 0  # 기기 전체에 하나 (구현에 따라 키마다 둘 수도 있다)
        self.att_key = ec.generate_private_key(ec.SECP256R1())
        ca_key = ec.generate_private_key(ec.SECP256R1())
        self.att_cert = make_cert("Demo U2F Token", self.att_key, "Demo U2F CA", ca_key, False)

    def register(self, challenge_param: bytes, app_param: bytes) -> bytes:
        ukey = ec.generate_private_key(ec.SECP256R1())
        pub = ukey.public_key().public_bytes(serialization.Encoding.X962,
                                             serialization.PublicFormat.UncompressedPoint)
        nonce = os.urandom(12)
        raw_priv = ukey.private_numbers().private_value.to_bytes(32, "big")
        key_handle = nonce + AESGCM(self.device_secret).encrypt(nonce, raw_priv, app_param)
        signed = b"\x00" + app_param + challenge_param + key_handle + pub
        sig = self.att_key.sign(signed, ec.ECDSA(hashes.SHA256()))  # X9.62(DER) 인코딩
        cert = self.att_cert.public_bytes(serialization.Encoding.DER)
        return b"\x05" + pub + bytes([len(key_handle)]) + key_handle + cert + sig

    def authenticate(self, control: int, challenge_param: bytes, app_param: bytes,
                     key_handle: bytes, user_touched: bool = True) -> bytes:
        try:
            raw_priv = AESGCM(self.device_secret).decrypt(key_handle[:12], key_handle[12:], app_param)
        except InvalidTag:
            raise U2fError("토큰 응답: 잘못된 키 핸들 (다른 AppID이거나 다른 기기)")
        if control == 0x07:
            raise U2fError("토큰 응답: test-of-user-presence-required (check-only에서는 '내 키 핸들 맞음'이라는 뜻)")
        if control == 0x03 and not user_touched:
            raise U2fError("토큰 응답: test-of-user-presence-required (터치 필요)")
        ukey = ec.derive_private_key(int.from_bytes(raw_priv, "big"), ec.SECP256R1())
        self.counter += 1
        presence = b"\x01" if user_touched else b"\x00"
        ctr = struct.pack(">I", self.counter)
        sig = ukey.sign(app_param + presence + ctr + challenge_param, ec.ECDSA(hashes.SHA256()))
        return presence + ctr + sig


def client_data(typ: str, challenge: str, origin: str) -> bytes:
    return json.dumps({"typ": typ, "challenge": challenge, "origin": origin},
                      separators=(",", ":")).encode()


def parse_register(resp: bytes) -> dict:
    from cryptography import x509
    if resp[0] != 0x05:
        raise U2fError("예약 바이트가 0x05가 아니다")
    pub = resp[1:66]
    kh_len = resp[66]
    key_handle = resp[67:67 + kh_len]
    rest = resp[67 + kh_len:]
    cert_len = 4 + int.from_bytes(rest[2:4], "big")  # DER SEQUENCE 길이(0x30 0x82 xx xx)로 끝 찾기
    cert = x509.load_der_x509_certificate(rest[:cert_len])
    return {"pub": pub, "key_handle": key_handle, "cert": cert, "sig": rest[cert_len:]}


def main() -> None:
    token = SoftU2fToken()
    app_id = "https://login.example.com"
    app_param = hashlib.sha256(app_id.encode()).digest()

    print("== 1. U2F 등록 ==")
    cd = client_data("navigator.id.finishEnrollment", "reg-challenge-1", app_id)
    chal_param = hashlib.sha256(cd).digest()
    resp = token.register(chal_param, app_param)
    reg = parse_register(resp)
    print(f"응답 {len(resp)}바이트 = 0x05(1) + 공개 키({len(reg['pub'])}) + 키 핸들 길이(1) "
          f"+ 키 핸들({len(reg['key_handle'])}) + 증명 인증서 + 서명({len(reg['sig'])})")
    signed = b"\x00" + app_param + chal_param + reg["key_handle"] + reg["pub"]
    reg["cert"].public_key().verify(reg["sig"], signed, ec.ECDSA(hashes.SHA256()))
    print("증명 서명 검증: 성공")
    user_pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), reg["pub"])
    stored_counter = 0

    def login(origin_app_id: str, control: int = 0x03, touched: bool = True, check=True):
        nonlocal stored_counter
        cd = client_data("navigator.id.getAssertion", os.urandom(8).hex(), origin_app_id)
        cp = hashlib.sha256(cd).digest()
        ap = hashlib.sha256(origin_app_id.encode()).digest()
        out = token.authenticate(control, cp, ap, reg["key_handle"], touched)
        presence, counter = out[0], struct.unpack(">I", out[1:5])[0]
        try:
            # 서버는 자기 AppID로 application parameter를 다시 계산한다
            user_pub.verify(out[5:], app_param + out[0:5] + cp, ec.ECDSA(hashes.SHA256()))
        except InvalidSignature:
            raise U2fError("서버 거부: 서명 검증 실패")
        if not presence & 0x01:
            raise U2fError("서버 거부: 사용자 존재 비트가 0")
        if check and counter <= stored_counter:
            raise U2fError(f"서버 거부: 카운터 역행 {counter} <= {stored_counter}")
        stored_counter = counter
        return f"성공 presence=0x{presence:02X} counter={counter}"

    print("\n== 2. U2F 인증 ==")
    for label, fn in [
        ("정상 로그인 (0x03)", lambda: login(app_id)),
        ("check-only (0x07)", lambda: login(app_id, control=0x07)),
        ("터치 없이 0x03", lambda: login(app_id, touched=False)),
        ("피싱 사이트 AppID", lambda: login("https://login.example.com.evil.test")),
    ]:
        try:
            print(f"{label}: {fn()}")
        except U2fError as e:
            print(f"{label}: {e}")

    print("\n== 3. 카운터 역행 ==")
    token.counter -= 1
    try:
        print(login(app_id))
    except U2fError as e:
        print(e)


if __name__ == "__main__":
    main()
