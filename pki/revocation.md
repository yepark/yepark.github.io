---
title: "인증서 폐기 확인: CRL과 OCSP를 직접 띄워 보고 응답을 믿는 조건 정하기"
description: "학습용 CA로 인증서를 폐기하고 CRL과 OCSP 응답기를 로컬에서 띄워, 폐기 확인 없는 기본 검증, CA 기록에 없는 인증서, 만료된 CRL, OCSPSigning 용도가 없는 서명자, 오래된 응답, 스테이플링을 OpenSSL과 Python으로 재현합니다. CRL 크기는 폐기 10만 건까지 재 봅니다."
parent: "보안"
study_group: certificates
nav_order: 9.5
permalink: /pki/revocation/
date: 2027-01-01
first_written: 2027-01-01
last_modified_at: 2027-01-01
last_modified_date: 2027-01-01
seo:
  type: BlogPosting
tags: [PKI, X509, CRL, OCSP, OpenSSL, Python]
---

# 인증서 폐기 확인: CRL과 OCSP를 직접 띄워 보고 응답을 믿는 조건 정하기
{: .no_toc }

{% include article-toc.md %}

인증서에는 유효 기간이 적혀 있다. 그런데 기간이 30일 남은 서버 인증서의 개인 키가 오늘 유출됐다면, 그 인증서는 남은 30일 동안 계속 믿어도 될까. 안 된다. 그래서 CA는 "이 일련번호는 더 이상 믿지 말라"는 폐기(revocation) 정보를 따로 내보낸다. 이 정보를 전하는 방식이 두 가지다. CA가 서명한 폐기 목록을 통째로 내려받는 CRL(Certificate Revocation List, RFC 5280)과, 인증서 하나에 대해 묻고 서명된 답을 받는 OCSP(Online Certificate Status Protocol, RFC 6960)다.

[X.509 글](/pki/x509/)에서는 서명, 이름, 용도, 기간을 검증하면서 폐기 확인은 범위에서 뺐다. 이 글이 그 빈칸을 채운다. 학습용 CA로 인증서를 발급하고 하나를 폐기한 다음, CRL로 한 번, 로컬에 띄운 OCSP 응답기로 한 번 확인한다. 그리고 OpenSSL 명령이 폐기 정보를 어떻게 다루는지, 클라이언트가 OCSP 응답을 받아들이기 전에 무엇을 확인해야 하는지를 실행 결과로 정한다.

## 실험 구성

[revocation 전체 소스 다운로드](/assets/examples/pki/revocation.zip)를 풀고 실행한다. 2027-01-01(한국 시간)에 OpenSSL 3.0.13, Python 3.13.18, cryptography 50.0.1로 돌렸다. `run.sh`는 로컬 포트 8897, 8899, 8443을 잠깐 쓴다.

```bash
./run.sh
python3 -m unittest -v test_check_ocsp
python3 crl_size.py
```

`run.sh`가 만드는 인증서는 다섯 장이다. 모두 같은 학습용 CA "Study Revocation CA"(P-256)가 서명했다.

| 인증서 | 만든 방법 | 실험에서 맡는 역할 |
| --- | --- | --- |
| `good.crt` | `openssl ca`로 발급 | 폐기되지 않은 서버 인증서 |
| `revoked.crt` | `openssl ca`로 발급 후 `keyCompromise` 사유로 폐기 | 폐기된 서버 인증서 |
| `ghost.crt` | CA 키로 `openssl x509 -req` 직접 서명 | CA의 발급 기록(`index.txt`)에 없는 인증서 |
| `ocsp.crt` | EKU에 `OCSPSigning` | CA 대신 OCSP 응답에 서명하는 위임 인증서 |
| `noeku.crt` | EKU 없음 | 용도가 맞지 않는 서명 인증서 |
{: .compare}

`ghost.crt`는 CA 키가 유출됐거나 발급 절차를 우회해 만들어진 인증서를 흉내 낸다. 서명은 진짜 CA 키로 했으니 서명 검증은 통과한다. 이 인증서가 CRL과 OCSP에서 어떻게 다르게 보이는지가 이 글의 중요한 결과 하나다.

## 기본 검증은 폐기를 보지 않는다

먼저 아무 옵션 없이 검증한다.

```text
$ openssl verify -CAfile ca.crt good.crt revoked.crt
good.crt: OK
revoked.crt: OK
```

폐기된 인증서도 `OK`다. `openssl verify`는 CRL을 넘겨주고 `-crl_check`를 켜야 폐기를 본다. 인증서 안의 CRL 배포 지점(CRL Distribution Points)이나 OCSP 주소(AIA)를 보고 알아서 내려받지도 않는다. 라이브러리로 인증서 체인을 검증하는 코드도 마찬가지인 경우가 많다. 검증 함수가 `OK`를 돌려줬다는 사실은 "서명과 기간이 맞다"는 뜻이지 "폐기되지 않았다"는 뜻이 아니다.

## CRL: CA가 서명한 거부 목록

CRL은 폐기된 일련번호의 목록에 CA가 서명한 파일이다. 이번 실험의 CRL을 열어 보면 들어 있는 것이 많지 않다.

```text
Last Update: Dec 31 22:27:12 2026 GMT
Next Update: Jan  7 22:27:12 2027 GMT
X509v3 CRL Number: 1
Serial Number: 1001
    Revocation Date: Dec 31 22:27:12 2026 GMT
    X509v3 CRL Reason Code: Key Compromise
```

`Next Update`는 다음 CRL이 나올 예정 시각이다. 설정의 `default_crl_days = 7`이 그대로 들어갔다. `CRL Number`는 CRL이 새로 나올 때마다 올라가는 번호라서, 클라이언트가 더 오래된 CRL로 바꿔치기 당했는지 알아챌 수 있다.

이 CRL을 넘겨 세 인증서를 검증하면 결과가 이렇다.

```text
$ openssl verify -CAfile ca.crt -crl_check -CRLfile ca.crl good.crt revoked.crt ghost.crt
CN = revoked.example
error 23 at 0 depth lookup: certificate revoked
error revoked.crt: verification failed
good.crt: OK
ghost.crt: OK
```

`revoked.crt`는 이제 걸린다. 그런데 `ghost.crt`가 `OK`다. CRL은 "이 번호들은 폐기됐다"는 목록일 뿐이라, CA가 발급한 줄도 모르는 인증서는 목록에 오를 수가 없다. CRL로는 "이 인증서가 정상적으로 발급됐다"를 확인할 수 없다는 뜻이다.

### CRL을 못 구하거나 오래됐을 때

폐기 확인에서 어려운 건 정보를 구하지 못했을 때다. `-crl_check`를 켜고 CRL을 주지 않으면 OpenSSL은 검증을 실패시킨다.

```text
$ openssl verify -CAfile ca.crt -crl_check good.crt
error 3 at 0 depth lookup: unable to get certificate CRL
```

CRL을 줬더라도 `Next Update`가 지난 시점이면 역시 실패다. 아래는 `-attime`으로 8일 뒤를 흉내 낸 결과다.

```text
$ openssl verify -CAfile ca.crt -crl_check -CRLfile ca.crl -attime <8일 뒤> good.crt
error 12 at 0 depth lookup: CRL has expired
```

`openssl verify`는 정보가 없으면 거절하는 쪽(hard-fail)을 택한다. 앱에서 같은 정책을 그대로 쓰면, CRL 서버가 잠깐 응답하지 않을 때 모든 연결이 끊긴다. 반대로 못 구하면 그냥 통과시키는 쪽(soft-fail)을 택하면, 공격자가 CRL 요청만 막아도 폐기된 인증서가 통과한다. 둘 중 하나를 고르는 것은 앱의 결정이다. 다만 고르기 전에 "마지막으로 받은 CRL을 `Next Update`까지 캐시해 두고, 그 안에서는 새로 받지 못해도 캐시로 판단한다"는 중간 지점이 있다는 걸 알아 두면 좋다. CRL에 `Next Update`가 들어 있는 이유가 이것이다.

### CRL은 얼마나 커지는가

CRL의 약점으로 늘 꼽히는 것이 크기다. `crl_size.py`로 폐기 항목 수를 늘려 가며 DER 크기를 쟀다. 일련번호는 공개 CA처럼 무작위 127비트로 만들었다.

| 폐기 수 | 사유 없음 | 사유(keyCompromise) 포함 |
| ---: | ---: | ---: |
| 0 | 185바이트 | 183바이트 |
| 100 | 3,691바이트 | 5,091바이트 |
| 1,000 | 35,188바이트 | 49,190바이트 |
| 10,000 | 350,153바이트 | 490,158바이트 |
| 100,000 | 3,499,807바이트 | 4,899,797바이트 |
{: .compare}

항목 하나가 사유 없이 35바이트, 사유 확장을 붙이면 49바이트로 거의 정확히 선형이다. 사유 코드 확장 하나가 항목마다 14바이트를 더한다. (0건일 때 두 값이 2바이트 다른 것은 ECDSA 서명 길이가 실행마다 조금씩 달라서다.) 폐기 10만 건이면 5MB 가까이 된다. 모바일 앱이 연결할 때마다 내려받을 크기는 아니다. 그래서 큰 CA는 CRL을 여러 조각으로 나눠 내거나, 브라우저가 CRL을 모아 압축한 목록을 따로 배포한다. 이 실험은 한 장짜리 CRL만 다루고, 조각 CRL이나 델타 CRL은 만들지 않았다.

## OCSP: 인증서 하나를 묻는다

OCSP 클라이언트는 "이 CA가 발급한 이 일련번호"를 보내고, 응답기는 `good`, `revoked`, `unknown` 중 하나에 서명해 돌려준다. `run.sh`는 OpenSSL에 들어 있는 응답기를 CA의 `index.txt`를 읽도록 띄운다. 서명은 위임 인증서 `ocsp.crt`로 하고, 응답의 유효 시간은 10분(`-nmin 10`)으로 정했다.

```text
good.crt: good
	This Update: Dec 31 22:27:13 2026 GMT
	Next Update: Dec 31 22:37:13 2026 GMT
revoked.crt: revoked
	Reason: keyCompromise
	Revocation Time: Dec 31 22:27:12 2026 GMT
ghost.crt: unknown
```

CRL이 `OK`로 통과시킨 `ghost.crt`가 여기서는 `unknown`이다. OpenSSL 응답기는 `index.txt`에 있는 번호만 `good`이라고 답하기 때문이다. 이 차이는 응답기를 어떻게 구현했느냐에 달려 있다. 폐기 목록에 없으면 `good`이라고 답하는 응답기라면 `ghost.crt`도 `good`이 된다. RFC 6960은 발급된 적 없는 일련번호에 `revoked`를 돌려줄 수 있는 방법(4.4.8의 확장 폐기 정의)도 두고 있다. 클라이언트는 `unknown`을 `good`으로 취급하면 안 된다.

### nonce는 응답을 이 요청에 묶는다

`openssl ocsp`는 기본으로 요청에 무작위 nonce를 넣고, 응답기는 같은 값을 응답에 되돌려 준다.

```text
OCSP Nonce:
    0410B337E625CE44547D52AB2802DD5DF3BC
```

앞의 `0410`은 "16바이트짜리 OCTET STRING"이라는 DER 머리말이고, 뒤 16바이트가 nonce다. 클라이언트가 보낸 값과 같은지 확인하면, 공격자가 예전에 받아 둔 `good` 응답을 다시 보내는 재전송을 막을 수 있다. 다만 nonce를 쓰면 응답기가 요청마다 새로 서명해야 해서, 큰 CA의 응답기는 미리 서명해 둔 응답을 주고 nonce를 넣지 않는 경우가 많다. 그때 재전송을 막는 장치는 `This Update`와 `Next Update`뿐이다.

## openssl ocsp 출력만 보고 판단하면 안 되는 이유

여기서부터가 이 실험에서 가장 눈여겨본 부분이다. OpenSSL 명령이 응답 검증에 실패했을 때 무엇을 출력하는지 봤다.

### 서명자가 OCSPSigning 용도를 갖지 않았을 때

두 번째 응답기는 EKU가 없는 `noeku.crt`로 서명하게 띄웠다. RFC 6960 4.2.2.2에 따르면 CA가 아닌 인증서가 응답에 서명하려면 그 CA가 직접 발급했고 EKU에 `id-kp-OCSPSigning`이 있어야 한다. 그러니 이 응답은 거절해야 맞다.

```text
Response Verify Failure
...:ocsp_check_delegated:missing ocspsigning usage:...
revoked.crt: revoked
	Reason: keyCompromise
	Revocation Time: Dec 31 22:27:12 2026 GMT
종료 코드: 1
```

`Response Verify Failure`가 찍히고 종료 코드도 1이다. 그런데 그 아래에 상태 줄이 그대로 나온다. 이번 응답은 `revoked`였지만, 위조된 응답이라면 `good`이 찍혔을 것이다. 셸 스크립트에서 `openssl ocsp ... | grep ": good"`처럼 상태 줄만 찾는 검사는 서명이 틀린 응답도 받아들인다.

### 응답이 오래됐을 때

앞에서 저장한 `good` 응답을 3초 뒤에 "1초보다 오래된 응답은 받지 않는다(`-status_age 1`)"로 다시 검증했다.

```text
Response verify OK
good.crt: WARNING: Status times invalid.
...:OCSP_check_validity:status too old:...
good
종료 코드: 0
```

시간 검사는 실패했지만 결과는 `WARNING`이고 종료 코드는 0이다. 종료 코드만 보는 스크립트는 이 응답을 정상으로 받아들인다.

### -attime은 응답 시간 검사를 움직이지 않는다

같은 응답을 `-attime`으로 한 시간 뒤(`Next Update`가 지난 시각)를 주고 검증하면 `good`과 종료 코드 0이 나온다. `-attime`은 인증서 체인을 검증할 때의 기준 시각만 바꾸고, `This Update`와 `Next Update` 검사는 실제 현재 시각으로 한다. CRL 실험에서는 `-attime`으로 만료를 재현할 수 있었지만, OCSP 응답의 만료는 이렇게 재현할 수 없었다. 그래서 다음 단계의 검사기는 기준 시각을 인자로 받게 만들었다.

## 응답을 받아들이기 전의 검사를 코드로

`check_ocsp.py`는 위 세 경우를 보고, 하나라도 어긋나면 상태 값을 읽기 전에 예외를 던지도록 짠 검사기다. 검사 순서는 이렇다.

1. 응답 상태가 `successful`인가.
2. 서명자가 대상 인증서의 발급 CA 자신이거나, 그 CA가 직접 발급하고 EKU에 `OCSPSigning`이 있는 위임 인증서인가.
3. 그 서명자의 키로 응답 서명이 맞는가.
4. 응답의 CertID(발급자 키 해시와 일련번호)가 내가 물은 인증서와 같은가.
5. `This Update`가 미래가 아니고, `Next Update`가 있고 지나지 않았는가(허용 오차 5분).
6. 요청에 nonce를 넣었다면 응답의 nonce가 같은가.

`run.sh`가 저장해 둔 응답으로 테스트 8개를 돌렸다.

| 테스트 | 넣은 응답 | 결과 |
| --- | --- | --- |
| `test_good` | 위임 서명, 방금 받은 `good` | `GOOD` |
| `test_revoked` | `revoked.crt`에 대한 응답 | `REVOKED`, `key_compromise` |
| `test_unknown_is_not_good` | `ghost.crt`에 대한 응답 | `UNKNOWN` (호출한 쪽이 거절) |
| `test_signer_without_ocsp_signing_eku` | `noeku.crt`가 서명 | 거절: OCSPSigning 용도 없음 |
| `test_answer_for_another_certificate` | `good` 응답을 `revoked.crt` 확인에 사용 | 거절: 묻지 않은 인증서 |
| `test_stale_after_next_update` | 기준 시각을 한 시간 뒤로 | 거절: nextUpdate 지남 |
| `test_replayed_response_with_other_nonce` | 다른 nonce로 보낸 요청의 응답 | 거절: nonce 다름 |
| `test_tampered_signature` | 서명 마지막 바이트를 바꿈 | 거절: 서명 불일치 |
{: .compare}

```text
Ran 8 tests in 0.015s

OK
```

5번째 테스트는 "응답 자체는 진짜인데 다른 인증서에 대한 것"인 경우다. 서명만 검증하고 CertID를 비교하지 않으면, 공격자는 같은 CA가 발급한 아무 정상 인증서의 `good` 응답을 가져와 폐기된 인증서에 붙일 수 있다.

이 검사기는 SHA-1로 만든 CertID만 비교한다. OpenSSL 클라이언트의 기본값이 SHA-1이라 실험에는 충분하지만, 다른 해시를 쓰는 응답은 거절하게 해 두었다. CA 자신이 서명한 응답(위임 인증서 없이)은 코드에는 있지만 이번 실험에서 실행하지 않았다.

## 스테이플링: 서버가 응답을 대신 가져온다

OCSP에는 개인정보 문제가 있다. 클라이언트가 인증서마다 CA의 응답기에 물으면, CA는 누가 언제 어느 사이트에 접속하는지 알게 된다. 스테이플링은 서버가 자기 인증서의 OCSP 응답을 미리 받아 두었다가 TLS 핸드셰이크에 붙여 보내는 방식이다(TLS 확장 `status_request`, RFC 6066 8절). 클라이언트는 응답기에 직접 묻지 않는다.

`run.sh`는 저장한 `good.der`를 `openssl s_server -status_file`에 넘겨 서버를 띄우고, `s_client -status`로 접속했다.

```text
OCSP Response Status: successful (0x0)
Cert Status: good
Verify return code: 0 (ok)
```

서버가 붙여 보낸 응답이 클라이언트에 도착했다. 스테이플링된 응답도 응답기에서 직접 받은 응답과 똑같이 위의 6가지를 검사해야 한다. 서버가 붙여 줬다는 사실이 그 응답을 믿을 근거가 되지는 않는다. 인증서에 "스테이플링 없이는 받지 말라"고 적는 확장(must-staple, RFC 7633)도 있지만, 이 실험은 그 확장을 넣은 인증서도, 클라이언트가 그것을 강제하는지도 실행하지 않았다.

크기도 재 봤다. 이 실험의 OCSP 응답은 722바이트였고, 그중 409바이트가 응답에 함께 실려 온 위임 서명 인증서 `ocsp.crt`다. 폐기가 한 건인 CRL(223바이트)보다 크다. 하지만 앞의 표로 셈하면 사유를 붙인 폐기가 11건만 되어도 CRL이 이 응답보다 커진다. OCSP 응답은 폐기 건수와 상관없이 크기가 거의 그대로다.

## 공개 인증서 쪽에서는 무엇이 바뀌었나

브라우저가 믿는 공개 TLS 인증서에서는 OCSP의 비중이 줄고 있다. CA/Browser Forum은 2023년 7월 Ballot SC063에서 OCSP를 선택 사항으로 바꾸고 CRL 제공을 필수로 했다. Let's Encrypt는 2024년 12월에 OCSP 종료를 알렸고, 인증서에서 OCSP 주소를 뺀 뒤 2025년 8월 6일에 응답기를 껐다. 종료 이유로 든 것이 위에서 말한 개인정보 문제다. 이제 Let's Encrypt의 폐기 정보는 CRL로만 나온다.

이 흐름이 직접 인증서를 다루는 앱에 주는 의미는 두 가지다. 하나는 공개 인증서의 폐기를 확인하려면 OCSP 주소를 기대하지 말고 CRL 배포 지점을 읽을 준비를 해야 한다는 것이다. 다른 하나는 사내 CA처럼 직접 운영하는 PKI에서는 여전히 OCSP가 쓸모 있다는 것이다. 이 실험에서 본 것처럼 OCSP 응답기는 CA의 발급 기록과 맞춰 `unknown`을 돌려줄 수 있고, 이것은 거부 목록인 CRL이 못 하는 일이다.

## 이 실험이 확인하지 않은 것

- 브라우저, iOS, Android가 실제로 CRL과 OCSP를 언제 조회하고 실패 시 어떻게 처리하는지는 실험하지 않았다. 여기서의 hard-fail은 `openssl verify`의 동작이다.
- CA는 한 단계(루트가 바로 리프를 발급)다. 중간 CA가 있으면 체인의 각 단계마다 폐기를 확인해야 하고, OpenSSL에서는 `-crl_check_all`이 그 옵션이지만 실행하지 않았다.
- 델타 CRL, 간접 CRL(다른 주체가 발급하는 CRL), 조각 CRL은 만들지 않았다.
- `ghost.crt`에 대한 결과는 OpenSSL의 `index.txt` 기반 응답기에서 나온 것이다. 다른 응답기 구현은 다르게 답할 수 있다.

## 참고

- RFC 5280: Internet X.509 Public Key Infrastructure Certificate and CRL Profile. 5절 CRL, 6.3절 CRL 검증
- RFC 6960: X.509 Internet Public Key Infrastructure Online Certificate Status Protocol. 2.2절 응답 상태, 4.2.2.2절 위임 응답기, 4.4.8절 확장 폐기 정의
- RFC 8954: Online Certificate Status Protocol (OCSP) Nonce Extension
- RFC 6066: TLS Extensions. 8절 Certificate Status Request
- RFC 7633: X.509v3 Transport Layer Security (TLS) Feature Extension
- [CA/Browser Forum Ballot SC063v4: Make OCSP Optional, Require CRLs, and Incentivize Automation](https://cabforum.org/2023/07/14/ballot-sc063v4-make-ocsp-optional-require-crls-and-incentivize-automation/)
- [Let's Encrypt: Ending OCSP Support in 2025](https://letsencrypt.org/2024/12/05/ending-ocsp/)
- [Let's Encrypt: OCSP Service Has Reached End of Life](https://letsencrypt.org/2025/08/06/ocsp-service-has-reached-end-of-life/)
- [OpenSSL 3.0 openssl-ocsp 매뉴얼](https://docs.openssl.org/3.0/man1/openssl-ocsp/)
