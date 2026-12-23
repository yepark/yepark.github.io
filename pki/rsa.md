---
title: "RSA와 PKCS #1의 암호화·전자서명"
parent: "보안"
study_group: crypto
nav_order: 5
permalink: /pki/rsa/
redirect_from:
  - /pki/pkcs1/
  - /pki/pkcs/pkcs1/
last_modified_at: 2026-12-15
seo:
  type: BlogPosting
date: 2026-11-01
description: "RSA-OAEP의 190바이트 제한과 PSS 검증 실패를 Python으로 실행해 확인하고, 하이브리드 암호화와 인증서 기반 서명 검증을 설명합니다."
first_written: 2026-11-01
last_modified_date: 2026-12-15
tags: [PKI, RSA, OAEP, PSS, PKCS1]
---

# RSA와 PKCS #1의 암호화·전자서명
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/dca33a08-9b10-441e-84a5-b22b87897c8c/artifact/24d93d50-0951-4e22-a9e6-3cab9db05757" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 24분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

{: .note }
2021년 4월에 쓰다 만 초안을 2026년 11월에 새로 써서 처음 공개했다.

RSA는 공개 키와 개인 키를 사용하는 비대칭 암호 알고리즘이다. 큰 정수의 소인수분해가 어렵다는 성질에 안전성의 기반을 두며, 암호화와 전자서명에 모두 활용할 수 있다. 하지만 같은 수학 연산을 쓴다고 해서 암호화와 서명이 서로의 단순한 역연산인 것은 아니다. 각각 다른 인코딩 규칙과 보안 목적을 가진다.

## 공개 키와 개인 키부터

공개 키는 다른 사람에게 배포할 수 있고 개인 키는 소유자가 보호한다. 암호화에서는 받는 사람의 공개 키를 사용하며, 서명에서는 보내는 사람이 자기 개인 키를 사용한다.

본문의 ‘패딩’은 RSA 수학 연산에 넣기 전 메시지를 안전한 형태로 만드는 규칙이다. 같은 단어가 나오더라도 AES 블록 길이를 맞추는 패딩과 역할이 다르다. 먼저 암호화와 서명 중 어느 목적의 규칙인지 확인하자.

## PKCS #1의 키 구조

- `RSAPublicKey`: 모듈러스 `n`, 공개 지수 `e`
- `RSAPrivateKey`: `n`, `e`, 개인 지수 `d`, 소수 `p`, `q`, 그리고 CRT(중국인의 나머지 정리)로 개인 키 연산을 빠르게 하기 위한 보조 값
- RSAES-OAEP와 RSAES-PKCS1-v1_5 암호화
- RSASSA-PSS와 RSASSA-PKCS1-v1_5 서명
- MGF1 같은 마스크 생성 함수(해시를 반복해 원하는 길이의 무작위처럼 보이는 바이트를 만드는 함수)
- ASN.1 알고리즘 식별자(어떤 알고리즘을 썼는지 파일 안에 표시하는 번호)

RSA의 거듭제곱 계산만 그대로 하면(교과서 RSA) 같은 평문이 늘 같은 암호문이 되고, 암호문을 조작하는 공격에도 약하다. 그래서 메시지를 정해진 방식으로 포장하고 검증하는 전체 규칙이 필요하다.

## PKCS#1의 두 영역

현재 RFC 8017의 PKCS#1 v2.2에는 대표적으로 다음 방식이 정의되어 있다.

| 목적 | 기존 방식 | 새 설계에서 선택할 방식 |
| --- | --- | --- |
| 암호화 | RSAES-PKCS1-v1_5 | RSAES-OAEP |
| 서명 | RSASSA-PKCS1-v1_5 | RSASSA-PSS |
{: .compare}

RSAES-OAEP는 새 애플리케이션이 지원해야 하는 암호화 방식이고, RSAES-PKCS1-v1_5는 기존 시스템과의 호환을 위해 남아 있다. 특히 v1.5 암호화에서 복호화 오류의 종류를 구분해 알려 주면, 공격자가 조작한 암호문을 반복해서 보내 보고 응답 차이로 평문을 알아내는 선택 암호문 공격에 취약해진다.

RSASSA-PSS는 무작위 salt를 사용하는 확률적 서명 방식이다. RSASSA-PKCS1-v1_5 서명은 여전히 널리 사용되지만, 새 프로토콜을 설계한다면 PSS 지원 여부를 우선 검토한다.

## 큰 데이터를 RSA로 직접 암호화하지 않는 이유

RSA가 처리할 수 있는 메시지 길이는 모듈러스와 인코딩 방식에 의해 제한된다. 예를 들어 RSAES-OAEP의 최대 입력 길이는 해시 길이에도 영향을 받는다. 실무에서는 보통 다음과 같은 하이브리드 암호화를 사용한다.

1. 무작위 대칭 키를 생성한다.
2. 실제 데이터는 AES-GCM 같은 대칭 키 암호로 암호화한다.
3. 대칭 키만 수신자의 RSA 공개 키와 OAEP로 암호화한다.
{: .steps}

이 방식은 큰 데이터를 효율적으로 처리하면서 데이터 무결성도 함께 검증할 수 있다.

### OAEP 입력 길이 계산

OAEP가 받을 수 있는 최대 메시지 길이는 다음과 같이 계산한다.

```text
mLen ≤ k - 2 × hLen - 2
```

`k`는 RSA 모듈러스의 바이트 길이, `hLen`은 선택한 해시 출력의 바이트 길이다. 2048비트 RSA와 SHA-256을 사용하면 `k = 256`, `hLen = 32`이므로 최대 입력은 190바이트다. 이 제한 때문에 파일이나 긴 JSON을 RSA로 나눠 암호화하는 방식은 사용하지 않는다.

### 190바이트와 191바이트를 넣어 보기

계산한 값이 맞는지 2048비트 키로 확인했다. 이 글의 출력은 Python 3.9.6과 cryptography 50.0.2로 2026년 12월 15일에 실행한 결과다.

```python
def oaep(algorithm):
    return padding.OAEP(mgf=padding.MGF1(algorithm), algorithm=algorithm, label=None)

public_key.encrypt(b"a" * 190, oaep(hashes.SHA256()))
public_key.encrypt(b"a" * 191, oaep(hashes.SHA256()))
```

```text
[1] OAEP로 한 번에 넣을 수 있는 길이
  SHA-256 190바이트: 암호문 256바이트
  SHA-256 191바이트: ValueError Encryption failed
  SHA-512 126바이트: 암호문 256바이트
  SHA-512 127바이트: ValueError Encryption failed
```

한 바이트만 넘어도 실패한다. 오류에는 길이 이야기가 없으니, `Encryption failed`가 나오면 넣은 데이터의 길이부터 확인한다. 해시를 SHA-512로 바꾸면 넣을 수 있는 길이가 126바이트로 줄어든다.

암호문의 길이는 넣은 길이와 상관없이 늘 256바이트다. 5바이트를 넣어도 그렇고, 같은 글을 두 번 암호화하면 결과도 다르다. OAEP가 매번 무작위 값을 섞기 때문이다.

```text
[2] 같은 글을 두 번 암호화
  암호문이 같은가: False
  5바이트를 넣은 암호문: 256바이트
```

그래서 암호문끼리 비교해 원문이 같은지 알아낼 수는 없다.

### 1MB를 나눠 암호화하기

앞의 하이브리드 순서대로 1MB를 처리해 보자.

```python
key = AESGCM.generate_key(bit_length=256)
nonce = os.urandom(12)
body = AESGCM(key).encrypt(nonce, data, None)
wrapped = public_key.encrypt(key, oaep(hashes.SHA256()))
```

```text
[6] 1MB를 AES-GCM과 RSA로 나눠 암호화
  RSA로 감싼 키 256바이트, 본문 1000016바이트
  원래 데이터와 같은가: True
```

RSA가 맡은 것은 32바이트짜리 키 하나뿐이다. 본문은 AES-GCM이 맡았고, 변조를 확인하는 값 16바이트만 늘었다. 받는 쪽에는 감싼 키, `nonce`, 본문을 함께 보낸다.

## 암호화와 서명의 차이

- **암호화**는 수신자의 공개 키로 기밀성을 제공하고, 수신자가 개인 키로 복호화한다.
- **서명**은 서명자의 개인 키로 메시지에 대한 증거를 만들고, 누구나 공개 키로 검증할 수 있다.

전자서명은 메시지를 숨기지 않는다. 또한 공개 키가 누구의 것인지 확인하려면 인증서와 신뢰 체인 같은 별도의 PKI 검증이 필요하다.

## 서명과 검증의 실제 흐름

서명 API는 보통 원문 전체를 RSA 연산에 직접 넣지 않는다. 메시지를 해시하고, 선택한 서명 방식이 해시 값과 알고리즘 정보를 인코딩한 뒤 개인 키 연산을 수행한다. 검증자는 같은 메시지를 해시해 공개 키로 서명을 검증한다.

1. 서명할 바이트 표현을 고정한다.
2. SHA-256 같은 합의된 해시를 적용한다.
3. RSASSA-PSS 규칙과 개인 키로 서명한다.
4. 인증서의 유효 기간, 용도, 폐지 상태와 신뢰 체인을 검증한다.
5. 검증된 공개 키로 서명을 확인한다.
{: .steps}

JSON처럼 표현 방법이 여러 개인 데이터는 공백이나 키 순서만 달라도 해시가 달라진다. 서명 전 직렬화 규칙을 명확히 정의하거나, 규격이 제공하는 정규 형식(canonical form, 같은 데이터를 언제나 같은 바이트로 쓰도록 정한 규칙)을 사용해야 한다.

## 검증이 실패할 때 확인할 것

PSS는 서명한 쪽과 검증하는 쪽의 설정이 모두 같아야 한다. 같은 키와 같은 원문으로 설정만 하나씩 바꿔 검증했다.

```python
signature = private_key.sign(message, pss(32), hashes.SHA256())
public_key.verify(signature, message, pss(20), hashes.SHA256())
```

```text
[4] PSS 서명 검증
  같은 설정: 통과
  salt 길이만 다름(20): 실패
  MGF1 해시만 다름(SHA-1): 실패
  원문 한 글자 다름: 실패
  salt 길이 자동: 통과
```

세 가지 실패는 모두 `InvalidSignature` 하나로 나온다. 원문이 바뀐 것인지 설정이 다른 것인지 오류만 보고는 알 수 없다. 다른 언어나 장비가 만든 서명이 통과하지 않으면 원문을 의심하기 전에 해시, MGF1 해시, salt 길이를 상대와 맞춰 본다.

`salt 길이 자동`은 검증하면서 서명에 든 salt의 길이를 알아내는 설정이다. 원인을 찾을 때 쓸모가 있다. 이 설정에서만 통과한다면 salt 길이가 다른 것이다.

1. **검증 실패** 모두 `InvalidSignature` 하나로 나와 원문 문제인지 설정 문제인지 알 수 없다
2. **설정 맞추기** 원문을 의심하기 전에 해시, MGF1 해시, salt 길이를 상대와 맞춰 본다
3. **`salt 길이 자동`에서만 통과하나?**
   - 예: salt 길이가 다른 것이다
   - 아니오: 원문 바이트, 메시지 해시, MGF1 해시를 양쪽에서 대조한다
{: .logic-flow data-title="PSS 검증 실패 원인을 찾는 순서"}

OAEP도 같다. SHA-256으로 암호화한 것을 SHA-1 설정으로 복호화하면 `ValueError Decryption failed`가 나온다.

### 서명이 매번 달라도 정상이다

```text
[5] 같은 글을 두 번 서명
  PSS 서명이 같은가: False
  PKCS#1 v1.5 서명이 같은가: True
  서명 길이: PSS 256, v1.5 256바이트
```

PSS는 무작위 salt를 섞으므로 같은 글에 서명해도 값이 다르다. 저장해 둔 서명과 새 서명을 글자로 비교하면 안 되고, 늘 검증 함수로 확인한다.

전체 코드는 [rsa_demo.py](/assets/examples/pki/rsa/rsa_demo.py)와 [requirements.txt](/assets/examples/pki/rsa/requirements.txt)에 있다. 키는 실행할 때마다 새로 만들고 저장하지 않는다.

```bash
pip install -r requirements.txt
python3 rsa_demo.py
```

## 구현 시 원칙

- 직접 RSA 수식이나 패딩을 구현하지 않고 검증된 암호 API를 사용한다.
- 한 RSA 키 쌍을 여러 방식에 무분별하게 재사용하지 않는다.
- OAEP와 PSS의 해시, MGF, salt 길이 같은 파라미터를 양쪽에서 명확히 합의한다.
- 개인 키는 내보내기보다 Keychain이나 보안 하드웨어 안에서 연산하는 방식을 우선한다.

## RFC에서 연산과 표현 구분하기

[RFC 8017 §5](https://www.rfc-editor.org/rfc/rfc8017.html#section-5)의 원시 연산은 정수에 대한 계산이다. §7의 암호화 방식과 §8의 서명 방식은 그 계산 앞뒤에 어떤 인코딩과 검사를 해야 하는지 정한다. 부록 A는 키와 알고리즘을 파일·메시지에 표현하는 문법이다.

예를 들어 PSS 서명이 검증되지 않으면 키만 의심하지 않는다. 원문 바이트, 메시지 해시, MGF1 해시, salt 길이를 양쪽에서 대조한다. 같은 공개 키를 사용해도 파라미터가 다르면 검증은 실패할 수 있다. ‘RSA 사용’이라는 설정 한 줄로는 상호 운용 조건을 설명하기 부족하다.

## 참고

- [RFC 8017: PKCS #1 v2.2](https://www.rfc-editor.org/rfc/rfc8017.html)
- [cryptography 문서: RSA](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/rsa/)
