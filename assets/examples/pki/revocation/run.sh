#!/usr/bin/env bash
# CRL과 OCSP로 폐기 상태를 확인하는 실험. OpenSSL 3.0 이상, 로컬 포트 8897·8899·8443 사용.
set -u
cd "$(dirname "$0")"
rm -rf ./work
mkdir -p ./work/newcerts
cp ca.cnf ./work/
cd ./work
: > index.txt
echo 1000 > serial
echo 01 > crlnumber
q() { "$@" >/dev/null 2>&1; }
key() { openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out "$1" 2>/dev/null; }
issue() { # 이름 CN 확장
  key "$1.key"
  openssl req -new -key "$1.key" -subj "/CN=$2" -out "$1.csr" 2>/dev/null
  q openssl ca -batch -config ca.cnf -extensions "$3" -in "$1.csr" -out "$1.crt" -notext
}
line() { printf '\n== %s\n' "$1"; }

key ca.key
openssl req -x509 -new -key ca.key -subj "/CN=Study Revocation CA" -days 365 \
  -config ca.cnf -extensions ca_ext -out ca.crt 2>/dev/null
issue good good.example leaf
issue revoked revoked.example leaf
issue ocsp ocsp.study ocsp_signer
issue noeku noeku.study no_eku_signer

# CA 키로 직접 서명해 index.txt 에 기록이 없는 인증서
key ghost.key
openssl req -new -key ghost.key -subj "/CN=ghost.example" -out ghost.csr 2>/dev/null
openssl x509 -req -in ghost.csr -CA ca.crt -CAkey ca.key -set_serial 0x7777 -days 30 \
  -extfile ca.cnf -extensions leaf -out ghost.crt 2>/dev/null

q openssl ca -config ca.cnf -revoke revoked.crt -crl_reason keyCompromise
q openssl ca -config ca.cnf -gencrl -out ca.crl

line "1. 폐기 확인 없이 검증"
openssl verify -CAfile ca.crt good.crt revoked.crt 2>&1

line "2. CRL로 검증"
openssl verify -CAfile ca.crt -crl_check -CRLfile ca.crl good.crt revoked.crt ghost.crt 2>&1

line "3. CRL을 구하지 못한 채 crl_check"
openssl verify -CAfile ca.crt -crl_check good.crt 2>&1

line "4. CRL의 nextUpdate(7일 뒤)를 지난 시점으로 검증"
later=$(( $(date +%s) + 8*24*3600 ))
openssl verify -CAfile ca.crt -crl_check -CRLfile ca.crl -attime "$later" good.crt 2>&1

line "CRL 내용"
openssl crl -in ca.crl -noout -text | grep -E "Last Update|Next Update|Serial Number|Reason|X509v3 CRL Number" -A1 | grep -v '^--'

# OCSP 응답기 두 개: 위임 서명 인증서(EKU 있음)와 EKU 없는 서명 인증서
openssl ocsp -index index.txt -port 8899 -rsigner ocsp.crt -rkey ocsp.key -CA ca.crt -nmin 10 -ignore_err >ocsp8899.log 2>&1 &
p1=$!
openssl ocsp -index index.txt -port 8897 -rsigner noeku.crt -rkey noeku.key -CA ca.crt -nmin 10 -ignore_err >ocsp8897.log 2>&1 &
p2=$!
trap 'kill $p1 $p2 2>/dev/null' EXIT
sleep 1
ask() { # 대상 URL [추가 옵션]
  local c=$1 u=$2; shift 2
  openssl ocsp -issuer ca.crt -cert "$c.crt" -url "$u" -CAfile ca.crt "$@" 2>&1
}

line "5. OCSP 질의 (good, revoked, ghost)"
ask good http://127.0.0.1:8899 -respout good.der
ask revoked http://127.0.0.1:8899 -respout revoked.der
ask ghost http://127.0.0.1:8899 -respout ghost.der

line "6. 요청 nonce가 응답에 돌아오는가"
ask good http://127.0.0.1:8899 -resp_text -respout nonce.der | grep -A1 "OCSP Nonce" | head -4

line "7. OCSPSigning EKU가 없는 인증서로 서명한 응답"
ask revoked http://127.0.0.1:8897 -respout noeku.der; echo "종료 코드: $?"

line "8. 저장해 둔 응답을 3초 뒤 status_age 1초로 다시 검증"
sleep 3
openssl ocsp -respin good.der -issuer ca.crt -cert good.crt -CAfile ca.crt -no_nonce -status_age 1 2>&1; echo "종료 코드: $?"

line "9. 같은 응답을 nextUpdate(10분 뒤)를 지난 시각으로 검증 (-attime)"
openssl ocsp -respin good.der -issuer ca.crt -cert good.crt -CAfile ca.crt -no_nonce \
  -attime $(( $(date +%s) + 3600 )) 2>&1; echo "종료 코드: $?"

line "10. OCSP 스테이플링: 서버가 TLS 핸드셰이크에 응답을 붙임"
cat good.crt ca.crt > good-chain.pem
openssl s_server -accept 8443 -cert good.crt -key good.key -cert_chain ca.crt \
  -status_file good.der -www -quiet >s_server.log 2>&1 &
p3=$!
trap 'kill $p1 $p2 $p3 2>/dev/null' EXIT
sleep 1
echo | openssl s_client -connect 127.0.0.1:8443 -servername good.example -status \
  -CAfile ca.crt 2>/dev/null | grep -E "OCSP Response Status|Cert Status|Verify return code" | sed 's/^ *//'

line "응답 크기(바이트)"
printf 'OCSP 응답 good.der: %s\nCRL ca.crl(DER 변환): %s\n' \
  "$(wc -c < good.der)" "$(openssl crl -in ca.crl -outform DER | wc -c)"
