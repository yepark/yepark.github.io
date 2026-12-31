#!/bin/sh
# 남이 보낸 CSR을 그대로 믿고 발급하면 어떻게 되는지 본다. 임시 폴더에서 돌고 끝나면 지운다.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; cd "$W"
key() { openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -pkeyopt ec_param_enc:named_curve -out "$1" 2>/dev/null; }
quiet() { grep -v -e 'self-signature ok' -e '^subject=' || true; }
openssl version

echo; echo "== 0. 시험용 루트 CA"
key ca.key
openssl req -x509 -new -key ca.key -out ca.pem -days 1 -subj "/CN=Example Lab Test CA" \
  -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign"
openssl x509 -in ca.pem -noout -subject

echo; echo "== 1. 요청자가 보낸 CSR: 검토 안 한 도메인 + CA:TRUE + keyCertSign"
key req.key
openssl req -new -key req.key -out evil.csr -subj "/CN=www.example.com" \
  -addext "subjectAltName=DNS:www.example.com,DNS:login.bank.example" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,digitalSignature,keyCertSign" \
  -addext "extendedKeyUsage=serverAuth"
openssl req -in evil.csr -noout -verify 2>&1
openssl req -in evil.csr -noout -text | sed -n '/Requested Extensions/,/Signature Algorithm/p' | sed '$d'

echo; echo "== 2. CA가 -copy_extensions copy 로만 발급"
openssl x509 -req -in evil.csr -CA ca.pem -CAkey ca.key -CAcreateserial -days 1 \
  -copy_extensions copy -out issued.pem 2>&1 | quiet
openssl x509 -in issued.pem -noout -ext basicConstraints,keyUsage,subjectAltName

echo; echo "== 3. 요청자가 발급받은 인증서로 다른 이름의 인증서를 직접 서명"
key leaf.key
openssl req -new -key leaf.key -subj "/CN=pay.other.example" -addext "subjectAltName=DNS:pay.other.example" -out leaf.csr
openssl x509 -req -in leaf.csr -CA issued.pem -CAkey req.key -CAcreateserial -days 1 \
  -copy_extensions copy -out leaf.pem 2>&1 | quiet
openssl x509 -in leaf.pem -noout -subject -issuer
openssl verify -CAfile ca.pem -untrusted issued.pem -verify_hostname pay.other.example leaf.pem || true

echo; echo "== 4. CA가 -extfile로 기본 제약·용도를 정하고 copy/copyall"
printf 'basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\n' > server.ext
for m in copy copyall; do
  echo "-- -copy_extensions $m -extfile server.ext"
  openssl x509 -req -in evil.csr -CA ca.pem -CAkey ca.key -CAcreateserial -days 1 \
    -copy_extensions $m -extfile server.ext -out $m.pem 2>&1 | quiet
  openssl x509 -in $m.pem -noout -ext basicConstraints,keyUsage,subjectAltName
done

echo; echo "== 5. challengePassword 속성"
printf '[req]\ndistinguished_name=dn\nattributes=attr\nprompt=no\n[dn]\nCN=www.example.com\n[attr]\nchallengePassword=Otp-482913\n' > pw.cnf
openssl req -new -key req.key -config pw.cnf -out pw.csr
openssl asn1parse -in pw.csr -i | grep -A3 challengePassword | sed -n '1p;3p'

echo; echo "== 6. 정책 검사 (review_csr.py)"
openssl req -new -key req.key -out good.csr -subj "/CN=www.example.com" \
  -addext "subjectAltName=DNS:www.example.com,DNS:example.com" -addext "extendedKeyUsage=serverAuth"
python3 "$HERE/review_csr.py" good.csr evil.csr pw.csr
