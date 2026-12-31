"""OCSP 응답을 받아들이기 전에 클라이언트가 확인할 것을 순서대로 검사한다.

openssl ocsp 명령은 서명 검증이 실패해도 상태 줄을 출력하고, 시간 검사가
실패해도 경고만 남긴 채 종료 코드 0을 돌려준다(run.sh 7·8번). 여기서는
하나라도 어긋나면 Rejected 를 던져, 상태 값을 읽기 전에 멈춘다.
"""
import datetime

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509 import ocsp
from cryptography.x509.oid import ExtendedKeyUsageOID


class Rejected(Exception):
    pass


def load_cert(path):
    with open(path, "rb") as f:
        return x509.load_pem_x509_certificate(f.read())


def key_hash(cert):
    # RFC 6960의 KeyHash: 공개 키 BIT STRING의 SHA-1. SKI 계산 방식(RFC 5280 4.2.1.2 (1))과 같다.
    return x509.SubjectKeyIdentifier.from_public_key(cert.public_key()).digest


def _is_responder(cert, resp):
    if resp.responder_name is not None:
        return cert.subject == resp.responder_name
    return key_hash(cert) == resp.responder_key_hash


def _verify(signer, data, signature, hash_alg):
    try:
        signer.public_key().verify(signature, data, ec.ECDSA(hash_alg))
    except InvalidSignature:
        raise Rejected("서명이 맞지 않음")


def find_signer(resp, issuer):
    """응답에 서명한 인증서를 정한다: 발급 CA 자신이거나, CA가 OCSPSigning 용도로 발급한 위임 인증서."""
    if _is_responder(issuer, resp):
        return issuer
    for cand in resp.certificates:
        if not _is_responder(cand, resp):
            continue
        if cand.issuer != issuer.subject:
            raise Rejected("위임 서명 인증서를 대상 인증서의 발급 CA가 발급하지 않음")
        _verify(issuer, cand.tbs_certificate_bytes, cand.signature, cand.signature_hash_algorithm)
        try:
            eku = cand.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
        except x509.ExtensionNotFound:
            raise Rejected("위임 서명 인증서에 OCSPSigning 용도가 없음")
        if ExtendedKeyUsageOID.OCSP_SIGNING not in eku:
            raise Rejected("위임 서명 인증서에 OCSPSigning 용도가 없음")
        return cand
    raise Rejected("응답 서명자를 찾을 수 없음")


def check(resp_der, cert, issuer, now, nonce=None, skew=datetime.timedelta(minutes=5)):
    """검사를 모두 통과하면 (상태, 폐기 사유)를 돌려준다."""
    resp = ocsp.load_der_ocsp_response(resp_der)
    if resp.response_status != ocsp.OCSPResponseStatus.SUCCESSFUL:
        raise Rejected(f"응답 상태 {resp.response_status.name}")

    signer = find_signer(resp, issuer)
    _verify(signer, resp.tbs_response_bytes, resp.signature, resp.signature_hash_algorithm)

    if not isinstance(resp.hash_algorithm, hashes.SHA1):
        raise Rejected("이 예제는 SHA-1 CertID만 비교함")
    if resp.serial_number != cert.serial_number or resp.issuer_key_hash != key_hash(issuer):
        raise Rejected("응답이 묻지 않은 인증서에 대한 것임")

    if resp.this_update_utc > now + skew:
        raise Rejected("thisUpdate가 미래임")
    if resp.next_update_utc is None:
        raise Rejected("nextUpdate가 없어 언제까지 믿을지 정할 수 없음")
    if now > resp.next_update_utc + skew:
        raise Rejected("nextUpdate가 지난 응답임")

    if nonce is not None:
        try:
            got = resp.extensions.get_extension_for_class(x509.OCSPNonce).value.nonce
        except x509.ExtensionNotFound:
            raise Rejected("요청한 nonce가 응답에 없음")
        if got != nonce:
            raise Rejected("nonce가 요청과 다름")

    reason = resp.revocation_reason.name if resp.revocation_reason else None
    return resp.certificate_status.name, reason
