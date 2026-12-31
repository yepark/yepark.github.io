---
title: "ARIA의 블록 연산과 운용 모드 검증하기"
parent: "보안"
study_group: crypto
nav_order: 4
permalink: /pki/aria/
last_modified_at: 2026-12-31
seo:
  type: BlogPosting
date: 2026-11-01
description: "ARIA의 키 스케줄과 라운드 구조를 구분하고 OpenSSL로 RFC 5794 벡터 세 개를 검증합니다. CBC의 IV 변조 실험으로 복호화 성공과 무결성 검증의 차이를 확인합니다."
first_written: 2026-11-01
last_modified_date: 2026-12-31
tags: [Cryptography, ARIA, Block-Cipher]
---

# ARIA의 블록 연산과 운용 모드 검증하기
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/cd670394-e131-4474-bbac-750d7a33b621/artifact/ecd20494-3151-4288-9000-ac45fcd715d5" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 24분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

{: .note }
2021년 4월 초안은 공개하지 않았고, 2026년 11월에 다시 쓴 이 글이 첫 공개본이다.

암호문을 복호화해 원문이 나왔다고 안전한 구성이 완성된 것은 아니다. ARIA-CBC의 IV 한 비트를 바꿨더니 오류 없이 복호화됐지만 평문의 첫 글자가 달라졌다. 반대로 단일 블록 암호의 계산이 맞는지는 정해진 키·입력·출력을 비교해 확인할 수 있다.

이 글은 **블록 암호 구현의 정확성**과 **그 암호를 사용하는 프로토콜의 안전성**을 나누어 검증한다. ARIA를 직접 구현하지 않고 OpenSSL을 사용한다.

## ARIA 한 번의 연산은 16바이트를 처리한다

ARIA는 국내에서 개발된 블록 암호다. RFC 5794는 알고리즘을 설명하는 Informational RFC이며, 그 문서가 IETF Standards Track 표준이라는 뜻은 아니다.

| 키 크기 | 입력 블록 크기 | 라운드 수 | 암호화 라운드 키 수 |
| --- | --- | --- | --- |
| 128비트 | 128비트 | 12 | 13 |
| 192비트 | 128비트 | 14 | 15 |
| 256비트 | 128비트 | 16 | 17 |

키가 길어져도 한 블록은 16바이트다. 파일을 처리하려면 블록을 연결하는 운용 모드와 길이 처리, 변조 검증 규칙이 추가로 필요하다.

내부에서는 먼저 마스터 키로 **라운드 키**를 만든다. 이후 입력 블록에 라운드 키 XOR, 바이트 치환, 확산을 반복한다. 치환은 바이트를 정해진 표로 바꾸고, 확산은 여러 바이트의 영향을 섞는다. 홀수·짝수 라운드는 서로 다른 치환 계층을 사용한다. 마지막 라운드는 앞선 라운드와 처리가 다르며 추가 키 결합이 있다. 그래서 라운드 수보다 키가 하나 더 필요하다.

복호화는 단순히 바이트 순서를 거꾸로 읽는 일이 아니다. RFC가 정한 복호화 키 스케줄로 같은 계열의 연산을 수행한다. 이 구조를 이해하는 것과 제품용 구현을 직접 만드는 것은 별개다. 테스트 벡터 통과만으로 타이밍 누출이나 키 메모리 관리까지 검증되지는 않는다.

## 공식 벡터로 라이브러리의 계산을 확인한다

[전체 실행 소스](/assets/examples/pki/crypto-boundaries.zip)를 풀고 `crypto-boundaries` 폴더에서 실행한다. Python 3.9.6, OpenSSL 3.6.3, macOS에서 2026년 12월 3일 확인했다. Python 외부 패키지는 없다.

```bash
python3 aria_vectors.py
```

`openssl version`이 LibreSSL을 가리키는 Mac에서는 OpenSSL 3.x 실행 파일을 지정한다. 내려받은 README에 Homebrew 경로를 사용하는 명령도 있다.

스크립트는 RFC 5794 부록 A의 세 키를 각각 같은 16바이트 평문에 적용한다. 다음은 실제 출력이다.

```text
PASS ARIA-128: d718fbd6ab644c739da95f3be6451778; decrypt=original
PASS ARIA-192: 26449c1805dbe7aa25a468ce263a9e79; decrypt=original
PASS ARIA-256: f92bd7c79fb72e2f2b8f80c1972d24fc; decrypt=original
```

각 출력은 예상 암호문과 일치하는지 검사한 뒤, 같은 키로 복호화해 원래 입력과 같은지도 검사한다. 키 생성 난수나 성능을 측정한 결과가 아니다.

단일 블록 비교에는 ECB와 `-nopad`를 썼다. 입력 한 블록의 순수 알고리즘 결과를 보기 위한 선택이다. ECB로 파일을 보호하는 방식을 권하는 예제가 아니다. 패딩을 추가하면 표준 벡터보다 출력 블록이 늘어나 직접 비교할 수 없다.

실행 코드의 핵심 호출은 다음과 같다. `run_cipher`의 전체 구현은 내려받은 `aria_vectors.py`에 있다.

```python
key = bytes.fromhex(key_hex)
encrypted = run_cipher("ecb", key, PLAINTEXT)
assert encrypted.hex() == expected
assert run_cipher("ecb", key, encrypted, decrypt=True) == PLAINTEXT
```

어댑터는 OpenSSL 실행 전 키 길이가 16·24·32바이트인지, 패딩 없는 입력 길이가 16의 배수인지, CBC의 IV가 16바이트인지 검사한다. 잘못된 세 입력을 거부하는 것도 실행했다. 이 검사는 **예제 어댑터의 규칙**이다. 모든 라이브러리가 같은 방식으로 오류를 낸다고 일반화하지 않는다.

{: .warning }
이 소스는 공개 테스트 벡터를 명령행 인수로 넘긴다. 실제 비밀 키를 같은 방식으로 넘기면 프로세스 인수에 노출될 수 있다. 제품용 키 처리 API가 아니다.

## CBC 복호화 성공은 변조 검출이 아니다

CBC의 첫 블록은 복호화 결과에 IV를 XOR해 평문을 얻는다. IV만 바꾸면 첫 평문 블록의 대응 비트도 바뀐다. IV에 인증이 없으면 수신자는 이 변경이 합법적인지 판단하지 못한다.

스크립트는 공개 실습 키·IV로 메시지를 암호화하고, IV의 첫 비트만 바꿔 다시 복호화했다.

```text
PASS CBC IV modification: b'amount=1000;to=B;' -> b'`mount=1000;to=B;'; decryption succeeded
```

암호문 끝의 패딩은 그대로여서 패딩 검사도 실패하지 않았다. 따라서 “복호화 함수가 오류를 내지 않았다”는 사실로 데이터가 원본이라고 결론 내릴 수 없다. 패딩 오류 여부를 인증 태그처럼 사용해서는 안 되는 이유다.

이것은 ARIA 블록 연산을 깨뜨린 실험이 아니다. 기밀성만 제공하는 사용 구성을 인증 없이 적용했을 때의 경계를 보여 준다. CBC를 유지해야 하는 프로토콜은 인증 구성과 검증 순서를 함께 정해야 한다. 새 프로토콜에서는 지원되는 인증 암호 API와 상호 운용 조건을 먼저 검토한다.

## 운용 모드와 API의 지원 범위를 함께 고른다

| 구성 | 길이 처리 | 중요한 입력 조건 | 별도로 확인할 것 |
| --- | --- | --- | --- |
| CBC | 일반적인 바이트 메시지에는 패딩 필요 | 예측 불가능한 IV | 암호문·IV의 인증과 오류 노출 방식 |
| CTR | 블록 길이 패딩 불필요 | 같은 키의 카운터 블록 재사용 금지 | 무결성 보호, 카운터 구성·소진 |
| GCM | 블록 길이 패딩 불필요 | 같은 키의 nonce 재사용 금지 | 태그 검증, AAD와 태그 길이 |
{: .compare}

알고리즘 목록에 `ARIA-128-GCM`이 있다고 명령행 `openssl enc`에서 그대로 쓸 수 있는 것은 아니다. OpenSSL의 `enc`는 GCM 같은 AEAD 모드를 지원하지 않는다. 라이브러리의 EVP 지원과 개별 명령의 지원 범위를 구분해야 한다. 이 글의 실행은 ECB 벡터와 CBC 실험까지다. ARIA-GCM의 제품 연동을 검증하지 않았다.

키가 비밀번호라면 어떤 KDF, salt와 비용을 사용하는지도 프로토콜 일부다. `버전 | 키 ID | IV/nonce | 암호문 | 태그`의 길이·직렬화·인증 범위를 문서화해야 한다. ARIA라는 이름만 합의하면 이 조건들이 결정되지 않는다.

## 구현 선택의 기준

ARIA가 필요한 연동 규격이 있다면 알고리즘·모드·키 길이·OID·인증 구성을 그 규격에 맞춘다. 이미 사용하는 플랫폼이 어떤 API를 제공하고 유지보수하는지 확인한다. 다른 알고리즘으로 바꾸는 것은 상대와의 프로토콜 변경이지 로컬 최적화가 아니다.

라이브러리 평가에는 공식 벡터, 잘못된 입력 거부, 태그 실패 때 평문을 노출하지 않는 동작과 키 수명 관리가 포함된다. 암호 모듈 검증 요구가 있는 업무라면 일반 라이브러리의 기능 지원과 해당 검증 충족을 따로 확인한다. 이 글의 실행은 보안 모듈 인증이나 부채널 감사의 대체물이 아니다.

블록 계산이 맞는 것, 복호화에 성공하는 것, 메시지가 변조되지 않은 것은 각각 다른 판단이다.

다음에는 [AES-GCM](/pki/aes-gcm/)의 태그 실패 예제와 비교해 인증 실패 시 애플리케이션이 어떤 값을 사용하지 말아야 하는지 확인한다.

## 참고

- [RFC 5794: ARIA 알고리즘과 부록 A 테스트 벡터](https://www.rfc-editor.org/rfc/rfc5794.txt)
- [OpenSSL 3.6 enc 명령의 지원 범위와 주의 사항](https://docs.openssl.org/3.6/man1/openssl-enc/)
- [NIST SP 800-38A: CBC·CTR 등의 운용 모드](https://csrc.nist.gov/pubs/sp/800/38/a/final)
- [NIST SP 800-38D: GCM](https://csrc.nist.gov/pubs/sp/800/38/d/final)
