#!/bin/sh
# TLS 1.3 HelloRetryRequest, 세션 재개, 0-RTT를 로컬에서 관찰한다.
# 먼저 ../make_certs.sh로 ca.pem, leaf.pem, leaf.key를 만든다. 포트 8443을 쓴다.
set -u
C="openssl s_client -connect 127.0.0.1:8443 -servername api.example.test -CAfile ca.pem -verify_hostname api.example.test -tls1_3"
flt() { grep -E '^(>>>|<<<)|Server Temp Key|Reused|New,|Early data|Verification:' | grep -v 'RecordHeader\|InnerContent' | sed 's/ \[length [0-9a-f]*\]//'; }
stop() { pkill -f "s_server -accept 8443" 2>/dev/null; sleep 0.5; }

echo "== 1. HelloRetryRequest: 서버는 P-256만, 클라이언트는 X25519 키 공유를 먼저 보냄"
(sleep 10 | openssl s_server -accept 8443 -cert leaf.pem -key leaf.key -tls1_3 -groups P-256 -www >/dev/null 2>&1 &); sleep 1
(sleep 1) | $C -groups X25519:P-256 -msg 2>&1 | flt
echo "-- 첫 ServerHello의 random 값"
(sleep 1) | $C -groups X25519:P-256 -trace 2>&1 | awk '/ServerHello/{n++} n==1 && /random_bytes|gmt_unix_time/' | head -2
echo "-- SHA-256(\"HelloRetryRequest\")"
printf 'HelloRetryRequest' | openssl dgst -sha256 | sed 's/.*= //'
stop

echo; echo "== 2. 세션 재개: 첫 연결에서 티켓을 받고, 두 번째 연결에서 사용"
(sleep 10 | openssl s_server -accept 8443 -cert leaf.pem -key leaf.key -tls1_3 -www >/dev/null 2>&1 &); sleep 1
echo "-- 첫 연결"; (sleep 1) | $C -sess_out sess.pem -msg 2>&1 | flt
echo "-- 재개"; (sleep 1) | $C -sess_in sess.pem -msg 2>&1 | flt
stop

echo; echo "== 3. 0-RTT: 티켓으로 첫 요청을 ServerHello 전에 보냄, 같은 티켓을 한 번 더 사용"
printf 'GET / HTTP/1.0\r\n\r\n' > early.txt
(sleep 15 | openssl s_server -accept 8443 -cert leaf.pem -key leaf.key -tls1_3 -early_data >server.log 2>&1 &); sleep 1
(echo hello; sleep 2) | $C -sess_out sess2.pem >/dev/null 2>&1
openssl sess_id -in sess2.pem -text -noout | grep 'Max Early Data'
echo "-- 0-RTT"; (sleep 2) | $C -sess_in sess2.pem -early_data early.txt -msg 2>&1 | flt
echo "-- 같은 티켓으로 다시"; (sleep 2) | $C -sess_in sess2.pem -early_data early.txt 2>&1 | grep -E 'Reused|New,|Early data'
stop
echo "-- 서버가 출력한 0-RTT 관련 줄"; grep -a -E '^Early data|^GET|^End of early' server.log
