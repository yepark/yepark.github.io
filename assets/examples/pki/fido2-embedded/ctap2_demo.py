"""CTAP2 authenticatorGetInfo·authenticatorMakeCredential 응답을 CBOR로 만들고 다시 읽는 학습용 예제.

맵 키 번호와 응답 형식은 CTAP 2.3 / 2.0 규격, authenticator data 배치는 WebAuthn,
COSE 키 라벨은 RFC 9052·9053을 따른다. 인증기는 소프트웨어 흉내이며
USB HID·NFC·BLE 전송 계층(패킷 분할, 채널 ID 등)은 생략했다.
"""
import datetime
import hashlib
import os
import struct

import cbor2
from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID, ObjectIdentifier

CTAP2_OK = 0x00
CTAP2_ERR_INVALID_CBOR = 0x12
CMD_MAKE_CREDENTIAL = 0x01
CMD_GET_ASSERTION = 0x02
CMD_GET_INFO = 0x04

GETINFO_NAMES = {0x01: "versions", 0x02: "extensions", 0x03: "aaguid", 0x04: "options",
                 0x05: "maxMsgSize", 0x06: "pinUvAuthProtocols",
                 0x07: "maxCredentialCountInList", 0x08: "maxCredentialIdLength",
                 0x09: "transports", 0x0A: "algorithms"}
KNOWN_VERSIONS = {"FIDO_2_0", "FIDO_2_1_PRE", "FIDO_2_1", "FIDO_2_3", "U2F_V2"}
FLAG_UP, FLAG_UV, FLAG_BE, FLAG_BS, FLAG_AT, FLAG_ED = 0x01, 0x04, 0x08, 0x10, 0x40, 0x80
AAGUID_OID = ObjectIdentifier("1.3.6.1.4.1.45724.1.1.4")
AAGUID = bytes.fromhex("0123456789abcdef0123456789abcdef")  # 예제용 값 (실제 제품 AAGUID 아님)


class CtapError(Exception):
    pass


def canonical(obj) -> bytes:
    return cbor2.dumps(obj, canonical=True)


def decode_strict(data: bytes):
    """CTAP2 정규 CBOR인지 확인한다: 다시 정규 인코딩한 바이트와 같아야 한다."""
    try:
        obj = cbor2.loads(data)
    except cbor2.CBORDecodeError:
        raise CtapError(f"status 0x{CTAP2_ERR_INVALID_CBOR:02X}: CBOR 해석 실패")
    if canonical(obj) != data:
        raise CtapError(f"status 0x{CTAP2_ERR_INVALID_CBOR:02X}: 정규 CBOR가 아니다 (키 순서·길이 형식)")
    return obj


def cose_es256(pub: ec.EllipticCurvePublicKey) -> dict:
    n = pub.public_numbers()
    return {1: 2, 3: -7, -1: 1, -2: n.x.to_bytes(32, "big"), -3: n.y.to_bytes(32, "big")}


def cose_to_key(cose: dict) -> ec.EllipticCurvePublicKey:
    if cose.get(1) != 2 or cose.get(3) != -7 or cose.get(-1) != 1:
        raise CtapError("ES256(P-256) COSE 키가 아니다")
    return ec.EllipticCurvePublicNumbers(int.from_bytes(cose[-2], "big"),
                                         int.from_bytes(cose[-3], "big"),
                                         ec.SECP256R1()).public_key()


def make_attestation_cert(key, ca_key):
    now = datetime.datetime.now(datetime.timezone.utc)
    subject = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "KR"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Demo Authenticator Vendor"),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "Authenticator Attestation"),
        x509.NameAttribute(NameOID.COMMON_NAME, "Demo Key Batch 1")])
    issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Demo Attestation CA")])
    return (x509.CertificateBuilder().subject_name(subject).issuer_name(issuer)
            .public_key(key.public_key()).serial_number(1)
            .not_valid_before(now - datetime.timedelta(minutes=1))
            .not_valid_after(now + datetime.timedelta(days=1))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            # 확장 값은 AAGUID 16바이트를 OCTET STRING으로 감싼 DER (04 10 + 16바이트)
            .add_extension(x509.UnrecognizedExtension(AAGUID_OID, b"\x04\x10" + AAGUID), critical=False)
            .sign(ca_key, hashes.SHA256()))


class SoftAuthenticator:
    def __init__(self):
        self.att_key = ec.generate_private_key(ec.SECP256R1())
        self.ca_key = ec.generate_private_key(ec.SECP256R1())
        self.att_cert = make_attestation_cert(self.att_key, self.ca_key)
        self.creds = {}  # credentialId -> (rpId, 개인 키)
        self.counter = 0

    def handle(self, frame: bytes) -> bytes:
        """명령 1바이트 + CBOR 파라미터를 받고, 상태 1바이트 + CBOR 응답을 돌려준다."""
        cmd, body = frame[0], frame[1:]
        if cmd == CMD_GET_INFO:
            return bytes([CTAP2_OK]) + canonical({
                0x01: ["FIDO_2_0", "FIDO_2_1", "U2F_V2"],
                0x02: ["credProtect", "hmac-secret"],
                0x03: AAGUID,
                0x04: {"plat": False, "rk": True, "up": True, "uv": False, "clientPin": True},
                0x05: 1200,
                0x06: [2, 1],
                0x09: ["usb", "nfc"],
                0x0A: [{"alg": -7, "type": "public-key"}],
            })
        try:
            params = decode_strict(body)
        except CtapError:
            return bytes([CTAP2_ERR_INVALID_CBOR])
        if cmd == CMD_MAKE_CREDENTIAL:
            return bytes([CTAP2_OK]) + canonical(self._make_credential(params))
        if cmd == CMD_GET_ASSERTION:
            return bytes([CTAP2_OK]) + canonical(self._get_assertion(params))
        raise CtapError("지원하지 않는 명령")

    def _make_credential(self, p: dict) -> dict:
        client_data_hash, rp = p[0x01], p[0x02]
        if not any(c["alg"] == -7 for c in p[0x04]):
            raise CtapError("ES256을 요청하지 않았다")
        key = ec.generate_private_key(ec.SECP256R1())
        cred_id = os.urandom(32)
        self.creds[cred_id] = (rp["id"], key)
        acd = AAGUID + struct.pack(">H", len(cred_id)) + cred_id + canonical(cose_es256(key.public_key()))
        auth_data = (hashlib.sha256(rp["id"].encode()).digest()
                     + bytes([FLAG_UP | FLAG_AT]) + struct.pack(">I", self.counter) + acd)
        sig = self.att_key.sign(auth_data + client_data_hash, ec.ECDSA(hashes.SHA256()))
        return {0x01: "packed", 0x02: auth_data,
                0x03: {"alg": -7, "sig": sig,
                       "x5c": [self.att_cert.public_bytes(serialization.Encoding.DER)]}}

    def _get_assertion(self, p: dict) -> dict:
        rp_id, client_data_hash = p[0x01], p[0x02]
        cred_id = p[0x03][0]["id"]
        stored_rp, key = self.creds[cred_id]
        if stored_rp != rp_id:
            raise CtapError("이 RP의 자격 증명이 아니다")
        self.counter += 1
        auth_data = hashlib.sha256(rp_id.encode()).digest() + bytes([FLAG_UP]) + struct.pack(">I", self.counter)
        sig = key.sign(auth_data + client_data_hash, ec.ECDSA(hashes.SHA256()))
        return {0x01: {"id": cred_id, "type": "public-key"}, 0x02: auth_data, 0x03: sig}


def parse_auth_data(ad: bytes) -> dict:
    out = {"rpIdHash": ad[:32], "flags": ad[32], "signCount": struct.unpack(">I", ad[33:37])[0]}
    if ad[32] & FLAG_AT:
        out["aaguid"] = ad[37:53]
        (n,) = struct.unpack(">H", ad[53:55])
        out["credentialId"] = ad[55:55 + n]
        rest = ad[55 + n:]
        out["cose"] = cbor2.loads(rest)  # 확장(ED)이 없으므로 나머지가 COSE 키 하나
        out["coseLen"] = len(rest)
    return out


def flag_names(f: int) -> str:
    names = [n for n, b in [("UP", FLAG_UP), ("UV", FLAG_UV), ("BE", FLAG_BE),
                            ("BS", FLAG_BS), ("AT", FLAG_AT), ("ED", FLAG_ED)] if f & b]
    return "|".join(names)


def verify_registration(resp: dict, rp_id: str, client_data_hash: bytes) -> dict:
    ad = parse_auth_data(resp[0x02])
    if ad["rpIdHash"] != hashlib.sha256(rp_id.encode()).digest():
        raise CtapError("rpIdHash 불일치")
    if not ad["flags"] & FLAG_UP:
        raise CtapError("UP 플래그 없음")
    att = resp[0x03]
    cert = x509.load_der_x509_certificate(att["x5c"][0])
    ou = cert.subject.get_attributes_for_oid(NameOID.ORGANIZATIONAL_UNIT_NAME)[0].value
    ext = cert.extensions.get_extension_for_oid(AAGUID_OID)
    if ou != "Authenticator Attestation" or ext.critical or ext.value.value[2:] != ad["aaguid"]:
        raise CtapError("packed 증명 인증서 요건 불충족")
    try:
        cert.public_key().verify(att["sig"], resp[0x02] + client_data_hash, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        raise CtapError("packed 증명 서명 검증 실패")
    return ad


def main() -> None:
    authnr = SoftAuthenticator()
    print(f"cbor2 정규 인코딩 예: {{'up':T,'rk':T,'plat':F}} -> "
          f"{canonical({'up': True, 'rk': True, 'plat': False}).hex()}")

    print("\n== 1. authenticatorGetInfo (0x04) ==")
    raw = authnr.handle(bytes([CMD_GET_INFO]))
    print(f"응답 {len(raw)}바이트, status=0x{raw[0]:02X}, CBOR 앞 16바이트={raw[1:17].hex()}")
    info = decode_strict(raw[1:])
    for k, v in info.items():
        shown = v.hex() if isinstance(v, bytes) else v
        print(f"  0x{k:02X} {GETINFO_NAMES.get(k, '?')}: {shown}")
    bad_versions = [v for v in info[0x01] if v not in KNOWN_VERSIONS]
    print(f"정의되지 않은 versions 문자열: {bad_versions or '없음'}")
    wrong = ["FIDO_2_2", "FIDO_2_1"]
    print(f"versions={wrong} 검사: 규격에 없는 값 {[v for v in wrong if v not in KNOWN_VERSIONS]}")

    print("\n== 2. authenticatorMakeCredential (0x01) ==")
    rp_id = "example.com"
    cdh = hashlib.sha256(b'{"type":"webauthn.create","challenge":"...","origin":"https://example.com"}').digest()
    req = {0x01: cdh, 0x02: {"id": rp_id, "name": "Example"},
           0x03: {"id": b"\x01\x02\x03\x04", "name": "demo@example.com", "displayName": "Demo"},
           0x04: [{"alg": -7, "type": "public-key"}]}
    frame = bytes([CMD_MAKE_CREDENTIAL]) + canonical(req)
    print(f"요청 프레임 {len(frame)}바이트, 앞 8바이트={frame[:8].hex()}")
    raw = authnr.handle(frame)
    resp = decode_strict(raw[1:])
    print(f"응답 status=0x{raw[0]:02X}, 키={sorted(resp)} fmt={resp[0x01]}")
    ad = verify_registration(resp, rp_id, cdh)
    print(f"authData {len(resp[0x02])}바이트: rpIdHash 일치, flags=0x{ad['flags']:02X}({flag_names(ad['flags'])}), "
          f"signCount={ad['signCount']}")
    print(f"  aaguid={ad['aaguid'].hex()} credentialId={len(ad['credentialId'])}바이트 COSE 키={ad['coseLen']}바이트")
    print(f"  COSE 라벨: kty={ad['cose'][1]} alg={ad['cose'][3]} crv={ad['cose'][-1]} "
          f"x={len(ad['cose'][-2])}바이트 y={len(ad['cose'][-3])}바이트")
    print("packed 증명 검증: 성공")
    pub = cose_to_key(ad["cose"])

    print("\n== 3. authenticatorGetAssertion (0x02) ==")
    cdh2 = hashlib.sha256(b'{"type":"webauthn.get"}').digest()
    raw = authnr.handle(bytes([CMD_GET_ASSERTION]) + canonical(
        {0x01: rp_id, 0x02: cdh2, 0x03: [{"id": ad["credentialId"], "type": "public-key"}]}))
    a = decode_strict(raw[1:])
    a_ad = parse_auth_data(a[0x02])
    pub.verify(a[0x03], a[0x02] + cdh2, ec.ECDSA(hashes.SHA256()))
    print(f"authData {len(a[0x02])}바이트 flags={flag_names(a_ad['flags'])} signCount={a_ad['signCount']} 서명 검증: 성공")

    print("\n== 4. 실패 사례 ==")
    try:
        verify_registration(resp, "evil.test", cdh)
    except CtapError as e:
        print(f"다른 rpId로 검증: {e}")
    tampered = dict(resp)
    tampered[0x02] = resp[0x02][:32] + bytes([resp[0x02][32] | FLAG_UV]) + resp[0x02][33:]
    try:
        verify_registration(tampered, rp_id, cdh)
    except CtapError as e:
        print(f"authData의 UV 비트를 몰래 켬: {e}")
    noncanon = bytes([0xA2, 0x02, 0x61, 0x62, 0x01, 0x61, 0x61])  # {2:"b", 1:"a"} 순서가 틀림
    print(f"키 순서가 틀린 CBOR 판정: ", end="")
    try:
        decode_strict(noncanon)
    except CtapError as e:
        print(e)
    raw = authnr.handle(bytes([CMD_MAKE_CREDENTIAL]) + noncanon)
    print(f"그 CBOR로 makeCredential: status=0x{raw[0]:02X}")


if __name__ == "__main__":
    main()
