---
title: "HKDF로 공유 비밀에서 용도별 키 나누기"
description: "RFC 5869 테스트 벡터로 HKDF를 직접 구현해 검증하고, X25519 공유 비밀에서 방향별 키를 나눈 뒤 info·salt 계약이 어긋날 때 복호화가 실패하는 지점을 확인합니다."
parent: "보안"
study_group: crypto
nav_order: 6.5
permalink: /pki/hkdf/
date: 2026-12-16
first_written: 2026-12-16
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
seo:
  type: BlogPosting
tags: [PKI, HKDF, KDF, X25519, RFC5869]
---

# HKDF로 공유 비밀에서 용도별 키 나누기
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/508aeea3-c20f-42e8-9731-6465da694234/artifact/a8ea269b-cc91-4b93-9c55-f5fe154af080" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 18분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

[Diffie–Hellman 키 합의](/pki/pkcs3/)가 끝나면 양쪽은 같은 바이트열을 손에 쥔다. X25519라면 32바이트다. AES-256 키도 32바이트이니 그대로 넣으면 될까? 길이가 맞는다고 해서 그 값이 바로 쓸 수 있는 키가 되지는 않는다. 키 합의 결과를 용도별 키로 바꾸는 단계가 KDF(키 유도 함수)이고, 그중 가장 널리 쓰이는 것이 HKDF다.

이 글은 HKDF를 표준 라이브러리만으로 구현해 RFC 5869의 테스트 벡터와 맞춰 보고, X25519 공유 비밀에서 방향별 키를 나눈 뒤 라벨이나 salt가 한 글자만 어긋나도 복호화가 실패하는 모습을 확인한다.

## 원시 공유 비밀을 그대로 쓰지 않는 이유

키 합의 결과를 바로 대칭 키로 쓰면 세 가지 문제가 생긴다.

- **값이 고르게 퍼져 있다는 보장이 없다.** 키 합의 결과는 수학적 구조를 가진 값이다. 유한체 DH의 결과는 그룹 원소이고, 모든 비트가 독립적으로 고르게 분포한다고 가정할 수 없다. 대칭 키는 그런 균일한 값을 전제로 안전성을 계산한다.
- **키가 하나뿐이다.** 실제 통신에는 보내는 방향 키, 받는 방향 키, 재개용 비밀처럼 여러 키가 필요하다. 한 값을 여러 용도에 같이 쓰면, 한 용도에서 생긴 약점이 다른 용도로 번진다.
- **문맥이 묶이지 않는다.** 같은 공유 비밀이라도 프로토콜 버전이나 용도가 다르면 다른 키가 나와야 한다. 그래야 한 문맥의 키를 다른 문맥에 끼워 넣는 공격을 막을 수 있다.
{: .card-grid}

HKDF는 이 세 문제를 두 단계로 나눠 처리한다.

## HKDF의 두 단계: Extract와 Expand

RFC 5869의 HKDF는 [HMAC](/pki/hash-hmac/)만으로 만든다.

| 단계 | 입력 | 출력 | 하는 일 |
| --- | --- | --- | --- |
| Extract | salt, IKM(입력 키 재료) | PRK(의사난수 키), 해시 길이 | 고르지 않은 입력을 해시 길이의 균일한 키로 압축한다 |
| Expand | PRK, info, 길이 L | OKM(출력 키 재료), L바이트 | info로 용도를 구분하며 필요한 길이만큼 늘린다 |
{: .compare}

1. **IKM** 입력 키 재료
2. **Extract** salt로 HMAC
3. **PRK** 해시 길이의 균일한 키
4. **Expand** info로 용도 구분
5. **OKM** L바이트 출력 키 재료
{: .flow}

Extract는 `PRK = HMAC(salt, IKM)` 한 줄이다. salt가 HMAC의 키 자리에 들어간다는 점이 눈여겨볼 부분이다. salt를 주지 않으면 해시 길이만큼의 0 바이트를 쓴다.

Expand는 HMAC을 블록 단위로 이어 붙인다. 블록 번호는 1부터 시작하는 1바이트 카운터다.

```text
T(0) = 빈 문자열
T(i) = HMAC(PRK, T(i-1) || info || i)
OKM  = T(1) || T(2) || ... 의 앞 L바이트
```

1. **준비** `T(0)`은 빈 문자열, 카운터 `i`는 1
2. **블록 계산** `T(i) = HMAC(PRK, T(i-1) || info || i)`
3. **이어 붙이기** 지금까지 만든 `T(1) || T(2) || ...` 뒤에 `T(i)`를 붙인다
4. **L바이트를 채웠나?**
   - 아니오: `i`를 1 늘리고 2단계로 돌아간다 (카운터는 1바이트라 최대 255)
   - 예: 다음 단계로
5. **OKM** 이어 붙인 값의 앞 L바이트를 돌려준다
{: .logic-flow data-title="Expand가 블록을 만드는 흐름"}

카운터가 1바이트이므로 블록은 최대 255개다. SHA-256이면 출력 상한이 255 × 32 = 8160바이트가 된다.

- **32바이트** SHA-256 블록 하나의 길이
- **255개** 1바이트 카운터로 만들 수 있는 최대 블록 수
- **8160바이트** SHA-256 기준 HKDF 출력 상한
{: .stat-grid}

42바이트를 뽑을 때 Expand가 실제로 무엇을 계산하는지 그림으로 보면 이렇다. 블록 하나는 32바이트이므로 블록 두 개를 만들고 뒤쪽 22바이트를 버린다. 앞 블록의 출력이 다음 블록의 입력으로 들어가는 사슬 구조라서, 블록을 건너뛰고 중간만 계산할 수는 없다.

```mermaid
flowchart LR
    SALT["salt"] --> EX["Extract<br/>HMAC(salt, IKM)"]
    IKM["IKM<br/>공유 비밀"] --> EX
    EX --> PRK["PRK<br/>32바이트"]
    PRK --> B1["T(1) = HMAC(PRK,<br/>info · 0x01)"]
    PRK --> B2["T(2) = HMAC(PRK,<br/>T(1) · info · 0x02)"]
    B1 -->|"T(1)"| B2
    B1 --> CAT["T(1) · T(2)<br/>64바이트"]
    B2 --> CAT
    CAT -->|"앞 42바이트"| OKM["OKM"]
```

그림에서 HMAC의 키 자리에 들어가는 값이 단계마다 다르다는 점을 보자. Extract에서는 salt가 키이고 공유 비밀이 메시지다. Expand에서는 PRK가 키이고 info와 카운터가 메시지다.

## 직접 구현하고 테스트 벡터로 확인하기

[예제 파일](/assets/examples/pki/hkdf/hkdf_demo.py)을 받아 실행한다. Python 3.13.18과 cryptography 50.0.1에서 확인했다. 앞의 세 단계는 표준 라이브러리 `hmac`과 `hashlib`만 쓴다.

```bash
python3 -m pip install cryptography
python3 hkdf_demo.py
```

구현의 핵심은 두 함수다.

```python
def hkdf_extract(salt: bytes, ikm: bytes) -> bytes:
    if not salt:
        salt = b"\x00" * HASH_LEN  # salt가 없으면 HashLen 길이의 0 바이트
    return hmac.new(salt, ikm, hashlib.sha256).digest()


def hkdf_expand(prk: bytes, info: bytes, length: int) -> bytes:
    if length > 255 * HASH_LEN:
        raise ValueError(f"출력 길이 상한 초과: {length} > {255 * HASH_LEN}")
    okm, block = b"", b""
    counter = 1
    while len(okm) < length:
        block = hmac.new(prk, block + info + bytes([counter]), hashlib.sha256).digest()
        okm += block
        counter += 1
    return okm[:length]
```

RFC 5869 부록 A.1의 Test Case 1을 넣으면 PRK와 42바이트 OKM이 문서의 값과 같다. 같은 입력을 cryptography의 `HKDF`에 넣은 결과도 비교한다.

```text
== 1. RFC 5869 Test Case 1 ==
PRK 일치: True
OKM 일치: True
OKM: 3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865

== 2. 직접 구현과 cryptography HKDF 비교 ==
결과 같음: True
```

직접 구현한 이유는 동작을 눈으로 확인하기 위해서다. 제품 코드에서는 검증된 라이브러리의 HKDF를 쓴다.

출력 길이 상한도 두 구현이 같은 지점에서 거부한다.

```text
== 3. 출력 길이 상한 (SHA-256) ==
최대 길이: 8160 바이트
8160바이트 길이: 8160
8161바이트: 출력 길이 상한 초과: 8161 > 8160
cryptography: Cannot derive keys larger than 8160 octets.
```

## X25519 공유 비밀에서 방향별 키 나누기

이제 실제 키 합의 결과를 입력으로 쓴다. 두 쪽이 X25519로 32바이트 공유 비밀을 만들고, 같은 salt와 서로 다른 info 라벨로 키 세 개를 뽑는다.

```python
def derive(shared: bytes, label: bytes) -> bytes:
    return hkdf(session_salt, shared, b"yep-demo v1 " + label, 32)

keys_a = {name: derive(shared_a, name.encode())
          for name in ("c2s key", "s2c key", "export key")}
```

라벨은 클라이언트에서 서버로 가는 방향(c2s), 그 반대 방향(s2c), 파일 내보내기 같은 별도 용도(export)를 뜻한다. 라벨 앞에 프로토콜 이름과 버전을 붙여 문맥을 묶었다.

```mermaid
flowchart LR
    S["X25519 공유 비밀<br/>32바이트"] --> H["HKDF<br/>같은 salt"]
    H -->|"yep-demo v1 c2s key"| K1["c2s 키<br/>클라이언트 → 서버"]
    H -->|"yep-demo v1 s2c key"| K2["s2c 키<br/>서버 → 클라이언트"]
    H -->|"yep-demo v1 export key"| K3["export 키<br/>별도 용도"]
```

```text
== 4. X25519 공유 비밀 -> 용도별 키 ==
공유 비밀 길이: 32 바이트, 양쪽 일치: True
c2s key: 양쪽 일치=True 앞 8바이트=5fdd0c4b1dead006
s2c key: 양쪽 일치=True 앞 8바이트=3aa5ab4336579f12
export key: 양쪽 일치=True 앞 8바이트=c9c525c41d3a04ca
c2s와 s2c가 다른 키: True
```

키 값은 실행할 때마다 새로 만든 X25519 키에서 나오므로 매번 다르다. 확인할 것은 양쪽 결과가 같고, 라벨마다 다른 키가 나온다는 점이다.

방향별로 키를 나누는 이유는 반사 공격 때문이다. 양쪽이 같은 키를 쓰면, 공격자가 클라이언트가 보낸 암호문을 그대로 클라이언트에게 되돌려 보내도 복호화에 성공할 수 있다. 방향마다 키가 다르면 되돌아온 암호문은 받는 쪽 키로 열리지 않는다.

## 계약이 어긋나면 어디서 실패하는가

salt와 info는 양쪽이 미리 합의한 계약이다. 공유 비밀이 같아도 이 계약이 한 바이트만 달라도 전혀 다른 키가 나온다. 예제는 라벨의 버전 문자열만 `v1`에서 `v2`로 바꾼 키와, salt만 다른 키로 같은 암호문을 열어 본다.

```text
== 5. info 라벨이 어긋날 때 ==
올바른 라벨로 복호화: b'hello'
버전 문자열만 다른 라벨(v2)로 복호화: InvalidTag

== 6. salt가 어긋날 때 ==
다른 salt로 만든 키로 복호화: InvalidTag
```

[AES-GCM](/pki/aes-gcm/)은 키가 틀렸다고 알려 주지 않는다. 인증 태그 검증 실패(`InvalidTag`)만 나온다. 그래서 연동 중에 이 오류를 만나면 암호문이 변조됐는지, 키 유도 계약이 어긋났는지를 먼저 구분해야 한다. 양쪽에서 같은 테스트 입력으로 PRK와 OKM을 출력해 비교하면 어느 단계에서 갈라졌는지 바로 보인다. 이때 비교용 출력은 테스트 키로만 하고, 실제 키는 로그에 남기지 않는다.

## 흔한 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| info를 비워 두고 여러 키를 뽑는다 | 같은 입력이면 같은 키가 나와 용도가 섞인다 | 용도, 방향, 프로토콜 버전을 info에 넣는다 |
| 원시 공유 비밀의 앞 16바이트를 잘라 AES-128 키로 쓴다 | 균일성 가정과 문맥 분리가 모두 빠진다 | HKDF로 필요한 길이만큼 유도한다 |
| 비밀번호를 HKDF 입력으로 쓴다 | HKDF는 빠르게 계산되도록 설계돼 무차별 대입을 늦추지 못한다 | [Argon2id](/pki/argon2id-password-storage/) 같은 비밀번호 해시를 쓴다 |
| salt를 비밀 값처럼 숨기려 한다 | salt는 비밀이 아니어도 된다. 중요한 것은 양쪽이 같은 값을 쓰는 것이다 | 핸드셰이크에서 교환한 난수나 고정된 프로토콜 값을 쓴다 |
| 출력 길이를 상한 넘게 요청한다 | SHA-256 기준 8160바이트를 넘으면 정의되지 않는다 | 필요한 키마다 info를 바꿔 따로 유도한다 |
{: .compare}

## TLS 1.3과 하이브리드 키 교환에서 HKDF가 서는 자리

HKDF가 가장 많이 돌아가는 곳은 [TLS 1.3](/pki/tls13/)의 키 일정(key schedule)이다. RFC 8446 7.1절은 Extract와 Expand를 번갈아 쓰는 사다리로 핸드셰이크 키와 애플리케이션 키를 만든다.

```mermaid
flowchart TB
    Z1["0 또는 PSK"] --> E1["HKDF-Extract"]
    E1 --> ES["Early Secret"]
    ES -->|"Derive-Secret derived"| S1["다음 단계의 salt"]
    KX["키 교환 결과<br/>X25519 또는 하이브리드"] --> E2["HKDF-Extract"]
    S1 --> E2
    E2 --> HS["Handshake Secret"]
    HS -->|"c hs traffic"| CHT["클라이언트 핸드셰이크 비밀"]
    HS -->|"s hs traffic"| SHT["서버 핸드셰이크 비밀"]
    HS -->|"Derive-Secret derived"| S2["다음 단계의 salt"]
    Z2["0"] --> E3["HKDF-Extract"]
    S2 --> E3
    E3 --> MS["Master Secret"]
    MS -->|"c ap traffic"| CAT["클라이언트 애플리케이션 비밀"]
    MS -->|"s ap traffic"| SAT["서버 애플리케이션 비밀"]
```

그림의 화살표 라벨이 info 역할을 한다. 실제로는 `HKDF-Expand-Label`이 라벨 앞에 `tls13 `를 붙이고 트랜스크립트 해시를 함께 넣는다. 위 예제에서 라벨 앞에 `yep-demo v1`을 붙인 것과 같은 문맥 묶기이고, 방향별로 `c`와 `s` 라벨을 나눈 것도 같다.

키 교환 결과가 들어가는 자리는 하나뿐이다. 그래서 양자 내성 하이브리드 키 교환을 붙일 때도 키 일정은 그대로 둔다. `X25519MLKEM768` 그룹은 ML-KEM-768의 공유 비밀 32바이트와 X25519의 공유 비밀 32바이트를 그 순서대로 이어 붙인 64바이트를 위 그림의 "키 교환 결과" 자리에 넣는다. 나머지 단계는 X25519만 쓸 때와 같다. 이 순서는 2026년 8월에 나온 RFC 10024가 정한다. [ML-KEM 직접 돌려 보기](/pki/ml-kem/)에서 ML-KEM 공유 비밀을, [하이브리드와 단독 양자 내성 암호](/pki/pq-hybrid/)에서 두 비밀을 이어 붙이는 과정을 직접 실행해 볼 수 있다.

```mermaid
flowchart LR
    M["ML-KEM-768<br/>공유 비밀 32바이트"] --> C["이어 붙이기<br/>64바이트"]
    X["X25519<br/>공유 비밀 32바이트"] --> C
    C --> E["HKDF-Extract<br/>Handshake Secret"]
    E --> K["핸드셰이크 키<br/>애플리케이션 키"]
```

두 비밀을 이어 붙인 뒤 Extract에 넣으므로, 둘 중 하나만 공격자가 모르는 값이어도 Handshake Secret을 예측하기 어렵다. 이것이 하이브리드 방식이 "한쪽이 깨져도 버틴다"는 말의 실제 구현이다. 다만 이 결론은 해시 기반 KDF에 대한 가정과 TLS 1.3의 트랜스크립트 묶기에 기댄 분석이라서, 같은 이어 붙이기를 다른 프로토콜에 그대로 옮겨도 안전하다고 볼 수는 없다. 앞에서 본 Extract의 역할, 즉 고르지 않거나 길이가 다른 입력을 해시 길이의 균일한 키로 압축하는 일이 여기서 그대로 쓰인다.

### 이미 균일한 키라면 Expand만 쓴다

입력이 이미 균일한 키라면 Extract를 건너뛰고 Expand만 쓴다. TLS 1.3에서도 그림의 트래픽 비밀에서 실제 AES 키와 IV를 뽑을 때는 `HKDF-Expand-Label(비밀, "key", "", 길이)`과 `HKDF-Expand-Label(비밀, "iv", "", 12)`처럼 Expand만 쓴다. 트래픽 비밀은 이미 Extract를 거친 균일한 값이기 때문이다.

## iOS에서 같은 일을 할 때

CryptoKit에는 같은 역할의 API가 있다. `SharedSecret`의 `hkdfDerivedSymmetricKey(using:salt:sharedInfo:outputByteCount:)`는 키 합의 결과에서 바로 HKDF로 대칭 키를 만들고, `HKDF<SHA256>.deriveKey(inputKeyMaterial:salt:info:outputByteCount:)`는 일반 입력에 쓴다. 이 글의 실행 결과는 Python 기준이며, Swift 코드는 이 글에서 실행하지 않았다. 서버와 앱이 같은 키를 만드는지 확인할 때는 위 테스트 벡터를 양쪽에 넣어 OKM이 같은지부터 본다.

## 정리

- 키 합의 결과는 키 재료이지 키가 아니다. HKDF로 용도별 키를 유도한다.
- Extract는 입력을 균일한 PRK로 만들고, Expand는 info로 용도를 나눠 필요한 길이를 만든다.
- salt와 info는 양쪽의 계약이다. 하나라도 다르면 AES-GCM에서 `InvalidTag`로만 드러난다.
- TLS 1.3은 Extract와 Expand를 번갈아 쓰는 키 일정으로 키를 만들고, 하이브리드 양자 내성 키 교환도 두 공유 비밀을 이어 붙여 같은 자리에 넣는다.
- 비밀번호에는 HKDF가 아니라 비밀번호 해시를 쓴다.
{: .summary}

## 참고

- [RFC 5869: HMAC-based Extract-and-Expand Key Derivation Function (HKDF)](https://www.rfc-editor.org/rfc/rfc5869.html)
- [RFC 8446 7.1절: TLS 1.3 키 일정](https://www.rfc-editor.org/rfc/rfc8446.html#section-7.1)
- [RFC 10024: TLS 1.3의 PQ/T 하이브리드 키 합의(X25519MLKEM768)](https://www.rfc-editor.org/info/rfc10024)
- [NIST SP 800-56C Rev. 2: 키 합의 후의 키 유도](https://csrc.nist.gov/pubs/sp/800/56/c/r2/final)
- [cryptography의 HKDF 문서](https://cryptography.io/en/latest/hazmat/primitives/key-derivation-functions/#hkdf)
- [Apple CryptoKit HKDF](https://developer.apple.com/documentation/cryptokit/hkdf)
