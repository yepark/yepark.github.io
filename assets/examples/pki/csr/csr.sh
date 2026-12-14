#!/bin/sh
# CSR을 만들고, 열어 보고, 일부러 고쳐 본다. 실제 서비스에 쓰지 않는다.
# 키와 인증서는 임시 폴더에 만들고 끝나면 지운다.
set -e
case $(openssl version) in
    LibreSSL*) echo "OpenSSL이 필요하다. macOS의 기본 openssl은 LibreSSL이라 일부 옵션이 없다."; exit 1 ;;
esac
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"

openssl version

echo "[1] 키와 CSR 만들기"
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 \
    -pkeyopt ec_param_enc:named_curve -out server.key
openssl req -new -key server.key -out server.csr \
    -subj "/C=KR/O=Example Lab/CN=www.example.com" \
    -addext "subjectAltName=DNS:example.com,DNS:www.example.com"
head -1 server.csr

echo "[2] 내용 보기"
openssl req -in server.csr -noout -text

echo "[3] ASN.1 구조 보기"
openssl asn1parse -in server.csr -i

echo "[4] 서명 검증"
openssl req -in server.csr -noout -verify

echo "[5] 이름 한 글자를 바꾸고 서명 검증"
openssl req -in server.csr -outform DER -out server.der
LC_ALL=C sed 's/Example Lab/Example Lub/' server.der > changed.der
openssl req -inform DER -in changed.der -noout -subject
openssl req -inform DER -in changed.der -noout -verify 2>&1 || echo "종료 코드 $?"

echo "[6] 내 것이 아닌 이름으로 새 CSR 만들기"
openssl req -new -key server.key -out other.csr -subj "/CN=www.example.org"
openssl req -in other.csr -noout -verify -subject

echo "[7] CSR과 개인 키가 짝인지 확인"
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 \
    -pkeyopt ec_param_enc:named_curve -out another.key
openssl req -in server.csr -noout -pubkey > csr.pub
for key in server.key another.key; do
    openssl pkey -in "$key" -pubout > key.pub
    if cmp -s csr.pub key.pub; then echo "$key: 짝이 맞음"; else echo "$key: 짝이 아님"; fi
done

echo "[8] 시험용 CA로 발급하기"
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 \
    -pkeyopt ec_param_enc:named_curve -out ca.key
openssl req -x509 -new -key ca.key -out ca.pem -days 1 -subj "/CN=Example Lab Test CA"
openssl x509 -req -in server.csr -CA ca.pem -CAkey ca.key -CAcreateserial -days 1 -out plain.pem 2>/dev/null
echo "옵션 없이:"
openssl x509 -in plain.pem -noout -ext subjectAltName 2>&1
openssl verify -CAfile ca.pem -verify_hostname www.example.com plain.pem 2>&1 || echo "종료 코드 $?"
openssl x509 -req -in server.csr -CA ca.pem -CAkey ca.key -CAcreateserial -days 1 -copy_extensions copy -out copied.pem 2>/dev/null
echo "-copy_extensions copy:"
openssl x509 -in copied.pem -noout -ext subjectAltName
openssl verify -CAfile ca.pem -verify_hostname www.example.com copied.pem
openssl verify -CAfile ca.pem -verify_hostname api.example.com copied.pem 2>&1 || echo "종료 코드 $?"
