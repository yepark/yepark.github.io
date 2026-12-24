"""직접 만든 토큰을 PyJWT로 검증해 서명 형식을 교차 확인한다."""
import jwt
from cryptography.hazmat.primitives.asymmetric import ec

from provider_token import make_token

key = ec.generate_private_key(ec.SECP256R1())
for raw in (True, False):
    token = make_token(key, "ABC123DEFG", "DEF123GHIJ", 1766540000, raw_signature=raw)
    sig_len = len(jwt.utils.base64url_decode(token.split(".")[2]))
    try:
        claims = jwt.decode(token, key.public_key(), algorithms=["ES256"], options={"verify_iat": False})
        print(f"raw={raw} 서명 {sig_len}바이트: PyJWT 검증 통과 {claims}")
    except jwt.InvalidSignatureError:
        print(f"raw={raw} 서명 {sig_len}바이트: PyJWT 검증 실패(InvalidSignatureError)")
print("헤더:", jwt.get_unverified_header(make_token(key, "ABC123DEFG", "DEF123GHIJ", 1766540000)))
