"""SoftHSM으로 PKCS #11 호출 흐름과 흔한 실패를 실행해 본다.
실행: sh setup.sh && SOFTHSM2_CONF=$PWD/softhsm2.conf python3 demo.py
"""
import hashlib, os
import pkcs11
from pkcs11 import Attribute, KeyType, Mechanism, MGF, ObjectClass
from pkcs11.exceptions import PKCS11Error
from pkcs11.util.rsa import encode_rsa_public_key
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, utils
from cryptography.exceptions import InvalidSignature

LIB = os.environ.get("PKCS11_MODULE", "/usr/lib/softhsm/libsofthsm2.so")
PIN = os.environ.get("DEMO_PIN", "2222")   # 학습용. 실제 PIN은 코드에 두지 않는다.
lib = pkcs11.lib(LIB)
token = lib.get_token(token_label="demo")
print("모듈:", lib.manufacturer_id.strip(), "/ Cryptoki", lib.cryptoki_version)

def err(e):
    # python-pkcs11은 CK_RV를 예외 클래스로 바꾼다. 따로 대응하지 않은 값은 PKCS11Error에 숫자로 남는다.
    name = type(e).__name__
    return f"{name} {e.args[0]}" if name == "PKCS11Error" and e.args else name

# 1) PIN이 틀리면 로그인 단계에서 멈춘다
try:
    token.open(user_pin="0000")
except PKCS11Error as e:
    print("[1] 틀린 PIN:", err(e))

PSS = (Mechanism.SHA256, MGF.SHA256, 32)   # 해시, MGF1 해시, salt 길이
msg = "이체 100,000원 → 계좌 123".encode()
digest = hashlib.sha256(msg).digest()

with token.open(user_pin=PIN, rw=True) as s:
    # 2) 추출 불가 서명 키 만들기
    pub, priv = s.generate_keypair(
        KeyType.RSA, 2048, store=True, label="sign-key", id=b"\x01",
        private_template={Attribute.SENSITIVE: True, Attribute.EXTRACTABLE: False})
    print("[2] 키 생성: 개인 키 핸들", priv.handle,
          "/ SENSITIVE", priv[Attribute.SENSITIVE], "/ EXTRACTABLE", priv[Attribute.EXTRACTABLE])

    # 3) 키 재료를 읽으려 하면
    try:
        priv[Attribute.PRIVATE_EXPONENT]
    except PKCS11Error as e:
        print("[3] 개인 지수 읽기:", err(e))

    pub_der = encode_rsa_public_key(pub)
    verifier = serialization.load_der_public_key(pub_der)
    pss = padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32)

    def check(sig, data, prehashed=False):
        try:
            if prehashed:
                verifier.verify(sig, data, pss, utils.Prehashed(hashes.SHA256()))
            else:
                verifier.verify(sig, data, pss, hashes.SHA256())
            return "검증 성공"
        except InvalidSignature:
            return "검증 실패"

    # 4) 결합 메커니즘: 원문을 넘기면 장치가 해시까지 한다
    sig = priv.sign(msg, mechanism=Mechanism.SHA256_RSA_PKCS_PSS, mechanism_param=PSS)
    print("[4] SHA256_RSA_PKCS_PSS(원문):", len(sig), "바이트,", check(sig, msg))

    # 5) 원시 메커니즘: 앱이 해시한 32바이트를 넘긴다
    sig = priv.sign(digest, mechanism=Mechanism.RSA_PKCS_PSS, mechanism_param=PSS)
    print("[5] RSA_PKCS_PSS(해시):", check(sig, msg))

    # 6) 실수 A: 원시 메커니즘에 원문을 넘김
    print("    원문 길이:", len(msg), "바이트")
    try:
        sig = priv.sign(msg, mechanism=Mechanism.RSA_PKCS_PSS, mechanism_param=PSS)
        print("[6] RSA_PKCS_PSS(원문 32바이트): 서명이 만들어짐,", check(sig, msg))
    except PKCS11Error as e:
        print("[6] RSA_PKCS_PSS(원문 32바이트):", err(e))
    longer = msg + b" memo"
    try:
        priv.sign(longer, mechanism=Mechanism.RSA_PKCS_PSS, mechanism_param=PSS)
        print("[6] RSA_PKCS_PSS(원문", len(longer), "바이트): 서명이 만들어짐")
    except PKCS11Error as e:
        print("[6] RSA_PKCS_PSS(원문", len(longer), "바이트):", err(e))

    # 7) 실수 B: 결합 메커니즘에 이미 만든 해시를 넘김 → 해시의 해시에 서명
    sig = priv.sign(digest, mechanism=Mechanism.SHA256_RSA_PKCS_PSS, mechanism_param=PSS)
    print("[7] SHA256_RSA_PKCS_PSS(해시):", "원문 기준", check(sig, msg),
          "/ 해시를 원문으로 보면", check(sig, digest))

    # 8) 실수 C: salt 길이를 맞추지 않음
    sig = priv.sign(msg, mechanism=Mechanism.SHA256_RSA_PKCS_PSS,
                    mechanism_param=(Mechanism.SHA256, MGF.SHA256, 0))
    print("[8] salt 0으로 서명, 32로 검증:", check(sig, msg))

    # 9) 서명 권한(CKA_SIGN)을 끈 키
    _, k2 = s.generate_keypair(KeyType.RSA, 2048, store=False, label="sign-off")
    k2[Attribute.SIGN] = False
    print("    sign-off CKA_SIGN:", k2[Attribute.SIGN])
    try:
        k2.sign(msg, mechanism=Mechanism.SHA256_RSA_PKCS_PSS, mechanism_param=PSS)
        print("[9] 서명 권한 없는 키로 서명: 서명이 만들어짐")
    except PKCS11Error as e:
        print("[9] 서명 권한 없는 키로 서명:", err(e))

# 10) 로그인하지 않은 세션에서는 개인 객체가 보이지 않는다
with token.open() as s:
    found = list(s.get_objects({Attribute.CLASS: ObjectClass.PRIVATE_KEY, Attribute.LABEL: "sign-key"}))
    pubs = list(s.get_objects({Attribute.CLASS: ObjectClass.PUBLIC_KEY, Attribute.LABEL: "sign-key"}))
    print("[10] 로그인 없이 찾기: 개인 키", len(found), "개 / 공개 키", len(pubs), "개")

# 11) 새 세션에서 label과 ID로 다시 찾는다
with token.open(user_pin=PIN) as s:
    again = s.get_key(object_class=ObjectClass.PRIVATE_KEY, label="sign-key", id=b"\x01")
    sig = again.sign(msg, mechanism=Mechanism.SHA256_RSA_PKCS_PSS, mechanism_param=PSS)
    print("[11] 새 세션에서 다시 찾은 키 핸들", again.handle, "/", check(sig, msg))
