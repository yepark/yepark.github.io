---
title: "TLS 1.3 핸드셰이크"
description: "HTTPS의 바탕인 TLS 1.3이 키를 합의하고 서버를 인증하는 핸드셰이크를 메시지 단위로 설명합니다. 로컬 OpenSSL 서버·클라이언트로 실제 메시지 순서를 관찰하고, TLS 1.2와의 차이, 순방향 비밀성, HelloRetryRequest, 세션 재개, 0-RTT와 재전송 거절까지 실행 결과로 확인합니다."
parent: "보안"
study_group: certificates
nav_order: 10
permalink: /pki/tls13/
date: 2026-11-27
first_written: 2026-11-27
last_modified_at: 2026-12-23
last_modified_date: 2026-12-23
seo:
  type: BlogPosting
tags: [PKI, TLS, TLS13, HTTPS, Handshake]
---

# TLS 1.3 핸드셰이크
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/24ffc656-fce7-415d-9b7d-19ad6c41b24a/artifact/5d36254e-ba80-4689-a6c2-cd163bb86835" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 27분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

**TLS(Transport Layer Security)**는 인터넷 통신을 암호화하고 상대 서버가 진짜인지 확인하는 프로토콜이다. HTTPS는 HTTP를 TLS 위에서 주고받는 것이다. 예전 이름이 SSL이라 지금도 "SSL 인증서"라는 말이 남아 있다.

이 글에서 관찰하는 TLS 연결은 서버 인증서를 사용하는 첫 연결이다. 이 연결은 두 단계로 나뉜다.

1. **핸드셰이크**: 처음 만난 클라이언트와 서버가 암호 방식을 고르고, 둘만 아는 키를 만들고, 서버가 인증서로 자신을 증명한다.
2. **데이터 전송**: 만든 키로 데이터를 [AES-GCM]({{ '/pki/aes-gcm/' | relative_url }}) 같은 인증 암호로 주고받는다.
{: .steps}

TLS 1.3은 RFC 8446에 처음 정의됐다. 2026년 7월에 나온 RFC 9846이 기존 구현과 호환되는 형태로 명세를 갱신했다.

## 직접 관찰하기

[X.509 글]({{ '/pki/x509/' | relative_url }})에서 만든 학습용 인증서로 로컬 TLS 서버를 띄우고, 클라이언트로 접속하며 주고받는 메시지를 출력했다(OpenSSL 3.0.13).

```bash
# 서버
openssl s_server -accept 8443 -cert leaf.pem -key leaf.key -tls1_3 -www

# 클라이언트: -msg로 핸드셰이크 메시지 출력
openssl s_client -connect 127.0.0.1:8443 -servername api.example.test \
  -CAfile ca.pem -verify_hostname api.example.test -tls1_3 -msg
```

핸드셰이크 메시지만 추린 결과다(`>>>`는 클라이언트가 보냄, `<<<`는 받음).

```text
>>> TLS 1.3, Handshake, ClientHello
<<< TLS 1.3, Handshake, ServerHello
<<< TLS 1.3, Handshake, EncryptedExtensions
<<< TLS 1.3, Handshake, Certificate
<<< TLS 1.3, Handshake, CertificateVerify
<<< TLS 1.3, Handshake, Finished
>>> TLS 1.3, ChangeCipherSpec
>>> TLS 1.3, Handshake, Finished
```

연결 요약도 출력된다.

```text
Server Temp Key: X25519, 253 bits
Peer signature type: ECDSA
Verification: OK
New, TLSv1.3, Cipher is TLS_AES_256_GCM_SHA384
```

## 메시지별로 보기

```mermaid
sequenceDiagram
    participant C as 클라이언트
    participant S as 서버
    C->>S: ClientHello (지원 암호, 키 공유 값, SNI)
    S->>C: ServerHello (고른 암호, 키 공유 값)
    Note over C,S: 여기서부터 암호화
    S->>C: EncryptedExtensions
    S->>C: Certificate (인증서 체인)
    S->>C: CertificateVerify (개인 키 서명)
    S->>C: Finished
    C->>S: Finished
    Note over C,S: 애플리케이션 데이터 (HTTP)
```

### 1. ClientHello

클라이언트가 먼저 보낸다.

- 지원하는 암호 조합: `TLS_AES_256_GCM_SHA384`, `TLS_AES_128_GCM_SHA256`, `TLS_CHACHA20_POLY1305_SHA256`
- **키 공유(key_share)**: 클라이언트가 만든 일회용 [Diffie-Hellman]({{ '/pki/pkcs3/' | relative_url }}) 공개 값. 서버가 고를 것을 예상해 미리 보낸다
- **SNI(Server Name Indication)**: 접속하려는 서버 이름(`api.example.test`). 한 IP에 여러 사이트가 있을 때 서버가 어떤 인증서를 보낼지 정하는 데 쓴다

### 2. ServerHello

서버는 암호 조합 하나를 고르고, 자신의 일회용 DH 공개 값을 보낸다. 위 실행에서는 **X25519** 곡선이 선택됐다(`Server Temp Key: X25519`). 최신 브라우저와 서버는 여기에 양자 내성 [ML-KEM]({{ '/pki/ml-kem/' | relative_url }})을 섞은 X25519MLKEM768을 쓰기도 한다.

이 순간 양쪽은 서로의 공개 값과 자신의 비밀 값으로 **같은 공유 비밀**을 계산할 수 있다. 이 비밀에서 HKDF(HMAC 기반 키 유도 함수, [해시와 HMAC]({{ '/pki/hash-hmac/' | relative_url }}))로 핸드셰이크용 키와 데이터용 키를 뽑는다. **ServerHello 뒤에 오는 핸드셰이크 메시지는 암호화된다.** 서버 인증서도 여기에 포함된다. 위 예제의 SNI는 앞서 평문 `ClientHello`에 실렸으므로 접속할 서버 이름은 여전히 보인다.

### 3. EncryptedExtensions

나머지 협상 결과(예: HTTP/2를 쓸지 정하는 ALPN)를 암호화해 보낸다.

### 4. Certificate

서버 인증서 체인이다. 클라이언트는 [X.509 검증]({{ '/pki/x509/' | relative_url }})을 수행한다. 위 실행의 `Verification: OK`가 그 결과다.

### 5. CertificateVerify

인증서는 공개된 문서라 누구나 복사해 보낼 수 있다. 서버는 **지금까지의 핸드셰이크 내용 전체의 해시에 인증서의 개인 키로 서명**해 보낸다. 이 서명이 맞으면 "인증서의 주인(개인 키를 가진 쪽)이 지금 이 대화에 참여하고 있다"가 증명된다. 위 실행에서는 ECDSA로 서명했다(`Peer signature type: ECDSA`).

키 합의(DH)와 서버 인증(서명)이 이렇게 묶여 있어서, 중간자가 끼어들어 자신의 DH 값으로 바꿔치기하면 서명이 맞지 않는다. [PKCS #3]({{ '/pki/pkcs3/' | relative_url }}) 글에서 본 "인증 없는 DH의 중간자 공격"을 막는 지점이 여기다.

### 6. Finished

양쪽이 핸드셰이크 전체의 해시에 대한 HMAC을 보내 서로 같은 내용을 봤는지 확인한다. 누군가 ClientHello의 암호 목록을 약한 것으로 바꿔치기했다면(다운그레이드 공격) 여기서 값이 맞지 않는다.

클라이언트가 보낸 `ChangeCipherSpec`은 TLS 1.3에서는 아무 의미가 없는 메시지다. 오래된 중간 장비가 TLS 1.3을 TLS 1.2처럼 보고 통과시키도록 호환성 때문에 남겨 둔 것이다.

클라이언트 쪽에서 위 메시지를 확인하는 순서만 따로 모으면 이렇다.

1. **ClientHello 보냄** 지원 암호 조합, 키 공유 값, SNI를 보낸다
2. **ServerHello 받음** 서버의 DH 공개 값으로 같은 공유 비밀을 계산하고 HKDF로 키를 뽑는다. 이후 메시지는 암호화된다
3. **Certificate** 서버 인증서 체인을 X.509로 검증한다 (`Verification: OK`)
4. **CertificateVerify 서명이 맞나?** 지금까지의 핸드셰이크 해시에 인증서 개인 키로 서명한 값이다
   - 맞음: 인증서의 주인이 지금 이 대화에 참여하고 있다
   - 안 맞음: 중간자가 자신의 DH 값으로 바꿔치기한 경우
5. **Finished HMAC이 같은가?** 핸드셰이크 전체 해시에 대한 HMAC을 서로 비교한다
   - 같음: 양쪽이 같은 내용을 봤다
   - 다름: 다운그레이드 같은 바꿔치기가 있었다
6. **애플리케이션 데이터** HTTP 같은 데이터를 주고받는다
{: .logic-flow data-title="클라이언트가 핸드셰이크를 확인하는 흐름"}

## HelloRetryRequest: 미리 보낸 키 공유 값이 맞지 않을 때

1-RTT가 가능한 이유는 클라이언트가 서버가 고를 곡선을 **예상해** 키 공유 값을 미리 보내기 때문이다. 예상이 빗나가면 어떻게 될까? 서버는 P-256만 받게 하고, 클라이언트는 X25519 키 공유 값만 먼저 보내게 해서 확인했다. 아래 실행은 모두 [tls13 실습 스크립트]({{ '/assets/examples/pki/tls13/run.sh' | relative_url }})로 재현할 수 있다(OpenSSL 3.0.13, 인증서는 [X.509 글]({{ '/pki/x509/' | relative_url }})의 `make_certs.sh`로 만든다).

```bash
openssl s_server -accept 8443 -cert leaf.pem -key leaf.key -tls1_3 -groups P-256 -www
openssl s_client -connect 127.0.0.1:8443 -servername api.example.test \
  -CAfile ca.pem -verify_hostname api.example.test -tls1_3 -groups X25519:P-256 -msg
```

```text
>>> TLS 1.3, Handshake, ClientHello
<<< TLS 1.3, Handshake, ServerHello
>>> TLS 1.3, ChangeCipherSpec
>>> TLS 1.3, Handshake, ClientHello
<<< TLS 1.3, Handshake, ServerHello
<<< TLS 1.3, Handshake, EncryptedExtensions
<<< TLS 1.3, Handshake, Certificate
<<< TLS 1.3, Handshake, CertificateVerify
<<< TLS 1.3, Handshake, Finished
>>> TLS 1.3, Handshake, Finished
Server Temp Key: ECDH, prime256v1, 256 bits
```

`ClientHello`가 두 번 나온다. 첫 번째 `ServerHello`는 사실 **HelloRetryRequest**다. 서버가 "P-256 키 공유 값으로 다시 보내라"고 돌려보낸 것이고, 클라이언트는 P-256 값을 담아 `ClientHello`를 다시 보냈다. 왕복이 한 번 늘어 이 연결은 2-RTT가 됐다.

`-msg` 출력에는 이름이 `ServerHello`로 찍히는데, `-trace`로 그 메시지의 random 값을 보면 정체가 드러난다.

```text
gmt_unix_time=0xCF21AD74
random_bytes (len=28): E59A6111BE1D8C021E65B891C2A211167ABB8C5E079E09E2C8A8339C

$ printf 'HelloRetryRequest' | openssl dgst -sha256
cf21ad74e59a6111be1d8c021e65b891c2a211167abb8c5e079e09e2c8a8339c
```

32바이트 random이 문자열 `HelloRetryRequest`의 SHA-256 값과 똑같다. TLS 1.3은 HelloRetryRequest를 별도 메시지 종류로 만들지 않고, `ServerHello` 형식에 이 고정 random 값을 넣어 구분한다(RFC 8446 4.1.3). OpenSSL이 앞 4바이트를 `gmt_unix_time`으로 해석해 보여 주는 것은 TLS 1.2 시절 필드 이름이 남아 있어서다.

실무에서 보이는 의미는 이렇다. 서버가 선호하는 그룹과 클라이언트가 처음 보내는 키 공유 값이 계속 어긋나면 모든 첫 연결이 한 왕복씩 느려진다. 패킷 캡처에서 `ClientHello`가 두 번 보이면 실패가 아니라 이 재시도일 수 있다.

## TLS 1.2와 무엇이 달라졌나

| | TLS 1.2 | TLS 1.3 |
| --- | --- | --- |
| 첫 연결 왕복 | 2번(2-RTT) | 1번(1-RTT) |
| 키 교환 | RSA 키 전송도 허용 | 일회용 비대칭 키 합의 또는 미리 공유한 키(PSK) |
| 순방향 비밀성 | 키 교환 방식에 따라 다름 | 일회용 비대칭 키 합의로 제공. PSK 단독과 0-RTT 초기 데이터에는 적용되지 않음 |
| 암호 조합 | AEAD와 CBC 등 기존 조합 | AEAD 조합 |
| 인증서 | 평문으로 전송 | 암호화되어 전송 |
{: .compare}

{% include viz/bars.html title="첫 연결에서 핸드셰이크 왕복 횟수" data="TLS 1.2:2|TLS 1.3:1" unit="RTT" note="위 표의 첫 연결 왕복 행을 그래프로 옮겼다." %}

TLS 1.2의 RSA 키 전송에서는 클라이언트가 세션 키를 만드는 데 필요한 비밀(`pre_master_secret`)을 서버의 RSA 공개 키로 암호화해 보냈다. 나중에 서버 개인 키를 얻은 사람은 저장해 둔 핸드셰이크에서 이 비밀을 꺼내 과거 통신을 풀 수 있다. 위 TLS 1.3 예제에서는 일회용 DH 키로 공유 비밀을 만들고, 서버 인증서의 개인 키는 서명에 쓴다. 나중에 인증서의 개인 키가 유출돼도 그 키만으로 과거 통신을 풀 수 없다. 이를 **순방향 비밀성(forward secrecy)**이라고 한다.

## 재접속: 세션 재개와 0-RTT

한 번 연결한 서버에 다시 접속할 때, 서버가 이전에 준 티켓(`NewSessionTicket`)으로 클라이언트와 서버가 이미 공유한 키(PSK)를 고를 수 있다. PSK와 함께 일회용 비대칭 키 합의를 하면 새 연결에도 순방향 비밀성이 생긴다. PSK만 쓰는 방식도 명세에 있으며, 이 경우 새 연결의 데이터에 순방향 비밀성이 없다.

**0-RTT**에서는 클라이언트가 `ServerHello`를 기다리기 전에 첫 HTTP 요청을 보낼 수 있다. 이 초기 데이터의 암호화 키는 PSK에서 파생되므로 순방향 비밀성이 없다. 다른 연결에서 같은 요청이 다시 전송될 수도 있다. 결제나 상태 변경에는 0-RTT를 쓰지 않는다. `GET`이라도 서버가 실제로 반복 실행해도 되는 동작인지 확인해야 한다.

### 재개와 0-RTT를 직접 확인하기

같은 로컬 서버에 접속해 첫 연결에서 받은 티켓을 파일로 저장하고(`-sess_out`), 두 번째 연결에서 썼다(`-sess_in`).

```text
-- 첫 연결
>>> TLS 1.3, Handshake, ClientHello
<<< TLS 1.3, Handshake, ServerHello
<<< TLS 1.3, Handshake, EncryptedExtensions
<<< TLS 1.3, Handshake, Certificate
<<< TLS 1.3, Handshake, CertificateVerify
<<< TLS 1.3, Handshake, Finished
>>> TLS 1.3, ChangeCipherSpec
>>> TLS 1.3, Handshake, Finished
New, TLSv1.3, Cipher is TLS_AES_256_GCM_SHA384
<<< TLS 1.3, Handshake, NewSessionTicket
<<< TLS 1.3, Handshake, NewSessionTicket
-- 재개
>>> TLS 1.3, Handshake, ClientHello
<<< TLS 1.3, Handshake, ServerHello
<<< TLS 1.3, Handshake, EncryptedExtensions
<<< TLS 1.3, Handshake, Finished
>>> TLS 1.3, ChangeCipherSpec
>>> TLS 1.3, Handshake, Finished
Server Temp Key: X25519, 253 bits
Reused, TLSv1.3, Cipher is TLS_AES_256_GCM_SHA384
```

티켓은 핸드셰이크가 끝난 **뒤에** `NewSessionTicket`으로 온다. 재개한 연결에는 `Certificate`와 `CertificateVerify`가 없다. 서버 신원은 첫 연결에서 이미 확인했고, 티켓에서 나온 PSK를 가진 것으로 같은 상대임을 보이기 때문이다. 그래도 `Server Temp Key: X25519`가 찍혔다. PSK와 함께 일회용 키 합의도 했다는 뜻이므로(PSK + DHE 방식) 이 연결도 순방향 비밀성을 가진다.

이번에는 서버를 `-early_data`로 띄우고, 티켓으로 `GET` 요청을 `ServerHello` 전에 보냈다. 같은 티켓으로 한 번 더 보내 재전송도 흉내 냈다.

```text
-- 0-RTT
>>> TLS 1.3, Handshake, ClientHello
>>> TLS 1.3, ChangeCipherSpec
<<< TLS 1.3, Handshake, ServerHello
<<< TLS 1.3, Handshake, EncryptedExtensions
<<< TLS 1.3, Handshake, Finished
>>> TLS 1.3, Handshake, EndOfEarlyData
>>> TLS 1.3, Handshake, Finished
Reused, TLSv1.3, Cipher is TLS_AES_256_GCM_SHA384
Early data was accepted
-- 같은 티켓으로 다시
New, TLSv1.3, Cipher is TLS_AES_256_GCM_SHA384
Early data was rejected
```

서버 로그에는 `Early data received:`와 함께 요청 줄 `GET / HTTP/1.0`이 찍혔다. 클라이언트는 `ClientHello` 바로 뒤에 요청을 실어 보냈고, 초기 데이터가 끝났음을 `EndOfEarlyData`로 알렸다.

같은 티켓을 두 번째로 쓰자 이 서버는 초기 데이터를 거절하고 새 전체 핸드셰이크(`New`)로 연결했다. 이 OpenSSL 서버는 같은 티켓으로 온 초기 데이터를 다시 받지 않았다. 하지만 이것은 한 서버 프로세스 안의 결과다. 서버 여러 대가 티켓 키를 공유하는 구성에서 재전송을 막으려면 서버끼리 사용 기록을 나누는 별도 장치가 필요하고, RFC 8446 8장도 재전송 방지를 서버 구현의 책임으로 둔다. 앱 쪽에서는 "0-RTT 요청은 두 번 실행될 수 있다"고 보고 설계하는 편이 안전하다. HTTP에서는 RFC 8470의 `Early-Data` 헤더와 `425 Too Early` 응답으로 서버가 재시도를 요청할 수 있다.

## iOS에서

`URLSession`은 기본으로 TLS 1.2 이상을 요구하고, 서버가 지원하면 TLS 1.3으로 연결한다. App Transport Security(ATS)는 평문 HTTP와 약한 TLS 설정을 기본으로 막는다. 인증서 검증을 더 엄격하게 하고 싶을 때가 [피닝]({{ '/pki/ssl-pinning/' | relative_url }})이다.

## 정리

- TLS 1.3 핸드셰이크는 ClientHello → ServerHello → (암호화) EncryptedExtensions → Certificate → CertificateVerify → Finished 순서다. 로컬 OpenSSL로 같은 순서를 확인했다.
- 키는 일회용 DH(X25519 등)로 합의하고, 서버는 핸드셰이크 전체에 서명해 자신을 증명한다.
- ServerHello 이후의 핸드셰이크 메시지는 암호화된다. 인증서가 이 범위에 들어간다.
- 처음 연결할 때는 1-RTT로 핸드셰이크할 수 있고, 데이터는 AEAD로 보호한다. 순방향 비밀성은 키 합의 방식과 데이터 종류에 따라 달라진다.
- 미리 보낸 키 공유 값이 서버와 맞지 않으면 HelloRetryRequest로 한 왕복이 늘어난다. 정체는 고정 random 값을 가진 ServerHello다.
- 재개한 연결에는 인증서 메시지가 없고, PSK와 일회용 키 합의를 함께 쓰면 순방향 비밀성이 유지된다.
- 0-RTT 요청은 `ServerHello` 전에 나간다. 이 서버는 같은 티켓의 재사용을 거절했지만, 재전송 방지는 서버 구성에 달려 있으므로 안전한 요청에만 쓴다.
{: .summary}

## 참고

- [RFC 9846: TLS 1.3](https://www.rfc-editor.org/rfc/rfc9846.html)
- [RFC 8446: TLS 1.3 최초 명세](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 8470: HTTP에서 초기 데이터 사용하기](https://www.rfc-editor.org/rfc/rfc8470.html)
- [The Illustrated TLS 1.3 Connection](https://tls13.xargs.org/)
- [Cloudflare: A Detailed Look at RFC 8446 (TLS 1.3)](https://blog.cloudflare.com/rfc-8446-aka-tls-1-3/)
- [OpenSSL: openssl-s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/)
- [실습 스크립트 run.sh]({{ '/assets/examples/pki/tls13/run.sh' | relative_url }})와 [실행 결과]({{ '/assets/examples/pki/tls13/out.txt' | relative_url }})
