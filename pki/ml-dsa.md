---
title: "ML-DSA(FIPS 204)로 양자 내성 전자서명 만들기"
description: "양자 내성 서명 표준 ML-DSA를 cryptography 50.0.1로 실행해 키·서명 크기와 속도를 Ed25519·ECDSA·RSA와 비교하고, 변조·컨텍스트 문자열·무작위 서명·external mu를 직접 확인합니다."
parent: "보안"
study_group: crypto
nav_order: 7.2
permalink: /pki/ml-dsa/
date: 2026-12-17
first_written: 2026-12-17
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
seo:
  type: BlogPosting
tags: [PKI, PQC, ML-DSA, FIPS204, 전자서명, Dilithium]
---

# ML-DSA(FIPS 204)로 양자 내성 전자서명 만들기
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/d2b13c5c-249f-48d7-8231-d8748d31776f/artifact/afcede03-21d6-4e3c-81e4-7242cb11b35c" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 26분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

[ML-KEM](/pki/ml-kem/)은 두 쪽이 공유 비밀을 만드는 일을 양자 컴퓨터로부터 지킨다. 하지만 인터넷 보안에는 다른 축이 하나 더 있다. "이 데이터는 정말 그 사람이 만들었고, 중간에 바뀌지 않았다"를 증명하는 전자서명이다. 인증서, 앱 업데이트, 펌웨어, 로그인 토큰이 모두 서명에 기대고 있다.

NIST는 2024년 8월 13일 양자 내성 서명 표준 FIPS 204를 확정했다. 여기서 정의한 알고리즘이 **ML-DSA**(Module-Lattice-Based Digital Signature Algorithm)다. CRYSTALS-Dilithium이라는 이름으로 제안된 설계를 바탕으로 한다. 이 글은 ML-DSA가 무엇 위에 서 있는지 직관적으로 설명하고, Python으로 직접 서명해 보며 크기, 속도, 실패하는 지점을 확인한다.

## 서명도 바꿔야 하는 이유

[RSA](/pki/rsa/) 서명은 소인수분해가, ECDSA와 Ed25519는 타원 곡선 이산 로그가 어렵다는 가정 위에 있다. 충분히 큰 양자 컴퓨터에서 돌아가는 쇼어 알고리즘은 두 문제를 모두 푼다. 공개 키에서 개인 키를 계산할 수 있게 되면 공격자는 아무 메시지에나 진짜처럼 보이는 서명을 만들 수 있다. 즉 서명 위조가 가능해진다.

다만 서두르는 이유는 키 교환과 다르다.

- **키 교환: 지금이 문제다.** 공격자가 오늘 암호화된 트래픽을 저장해 두었다가 나중에 양자 컴퓨터로 풀 수 있다. 이를 "지금 수집하고 나중에 복호화"(Harvest Now, Decrypt Later)라고 부른다. 그래서 키 교환은 이미 하이브리드 ML-KEM으로 옮겨 가고 있다.
- **서명: 위조는 양자 컴퓨터가 생긴 뒤의 문제다.** 서명은 검증하는 그 순간에 역할을 다한다. 오늘 지나간 서명을 저장해 두어도 과거의 검증 결과를 되돌릴 수는 없다. 위조는 양자 컴퓨터가 실제로 존재할 때부터 가능하다.
- **그래도 오래 사는 키는 지금 준비해야 한다.** 루트 인증서 키, 기기 ROM에 박힌 펌웨어 검증 키, 오래 증거로 남아야 하는 문서 서명은 수년에서 수십 년을 쓴다. 이런 키는 나중에 바꾸기 어렵기 때문에 미리 교체 계획을 세워야 한다.
{: .card-grid}

## ML-DSA는 무엇 위에 서 있나

### 격자 문제: 오차가 섞인 방정식

ML-DSA의 안전성은 ML-KEM과 같은 계열인 모듈 격자 문제에 기댄다. 개념은 [ML-KEM 글의 격자 설명](/pki/ml-kem/#격자-암호의-직관적-이해)과 같다. 공개 행렬 A와 작은 비밀 벡터 s1, s2로 `t = A·s1 + s2`를 만든다. t는 공개해도 된다. 작은 오차 s2가 섞여 있어서 t에서 s1을 거꾸로 찾기 어렵기 때문이다. 여기서 "모듈"은 숫자 대신 다항식을 원소로 하는 작은 행렬을 쓴다는 뜻이고, 덕분에 키를 현실적인 크기로 줄인다.

### Fiat–Shamir: 문답을 해시로 바꾸기

서명의 뼈대는 신원 증명 문답이다. 증명하는 쪽이 먼저 무작위 값으로 "약속"을 보내고, 확인하는 쪽이 무작위 "질문"(챌린지)을 던지면, 증명하는 쪽이 비밀을 써서 "답"을 낸다. 비밀을 아는 사람만 모든 질문에 맞는 답을 낼 수 있다.

Fiat–Shamir 변환은 확인하는 사람 없이 이 문답을 혼자 끝내는 방법이다. 질문을 상대에게 받는 대신 "약속과 메시지를 해시한 값"으로 정한다. 해시 값은 미리 예측할 수 없으니 상대가 무작위로 고른 질문과 같은 역할을 하고, 메시지가 해시에 들어가므로 답은 그 메시지에 묶인 서명이 된다.

### "with aborts": 키가 새어 나갈 것 같으면 다시 한다

ML-DSA의 답은 대략 `z = y + c·s1`이다. y는 매번 새로 뽑는 큰 마스크, c는 챌린지, s1은 비밀이다. y가 c·s1을 덮어 가리는 구조인데, 가끔 z가 허용 범위의 가장자리로 밀려나는 경우가 있다. 그런 z를 많이 모으면 s1에 대한 정보가 통계적으로 드러난다.

FIPS 204는 이런 z를 내보내지 않는다. z나 보조 값이 정해진 범위를 벗어나면 그 시도를 버리고 새 y로 처음부터 다시 한다. 그래서 이 구성을 **Fiat–Shamir with aborts**(중단이 있는 Fiat–Shamir)라고 부른다. 서명자는 "키를 새지 않는 서명"이 나올 때까지 재시도하고, 내보내는 서명만 보면 비밀에 대해 알 수 있는 것이 없다.

1. **준비** 메시지와 컨텍스트에서 64바이트 대표값 mu를 만든다
2. **마스크 뽑기** 새 마스크 y를 뽑는다
3. **약속과 챌린지** `w = A·y`의 상위 비트와 mu를 해시해 챌린지 c를 정한다
4. **답 계산** `z = y + c·s1`을 계산한다
5. **z와 보조 값이 범위 안인가?**
   - 아니오: 키가 샐 수 있으니 버리고 2단계로 돌아간다
   - 예: 다음 단계로
6. **서명 출력** 챌린지 해시, z, 힌트 h를 묶어 서명으로 내보낸다
{: .logic-flow data-title="ML-DSA 서명이 재시도하는 흐름"}

FIPS 204 표 1에는 서명 루프의 기대 반복 횟수가 적혀 있다. ML-DSA-44는 4.25회, ML-DSA-65는 5.1회, ML-DSA-87은 3.85회다. 평균적으로 몇 번은 버리고 다시 한다는 뜻이다. 검증에는 이런 반복이 없다. 검증하는 쪽은 공개 키와 z, c로 약속의 상위 비트를 다시 계산하고, 같은 챌린지가 나오는지와 z가 범위 안인지만 본다.

```mermaid
sequenceDiagram
    participant S as 서명자 (개인 키)
    participant V as 검증자 (공개 키)
    Note over S: mu = H(공개 키 해시, ctx, 메시지)
    loop 범위를 벗어나면 다시
        S->>S: y 뽑기, w = A·y, c = H(mu, w 상위 비트)
        S->>S: z = y + c·s1, 범위 검사
    end
    S->>V: 메시지 + 서명 (c, z, h)
    Note over V: A·z와 t로 w 상위 비트 재계산
    V->>V: 같은 c가 나오고 z가 범위 안이면 통과
```

## 예제 실행

[예제 파일](/assets/examples/pki/ml-dsa/mldsa_demo.py)을 받거나 [전체 소스](/assets/examples/pki/ml-dsa.zip)를 풀고 실행한다. Python 3.13.18, cryptography 50.0.1, Linux 컨테이너에서 확인했다. cryptography는 47.0.0부터 ML-DSA를 제공하고, `sign_mu`와 `verify_mu`는 49.0.0, `MLDSAMuHasher`는 50.0.0에서 추가됐다.

```bash
python3 -m pip install "cryptography==50.0.1"
python3 mldsa_demo.py
```

키는 실행할 때마다 새로 만든다. 그래서 아래 출력의 서명 앞 8바이트(16진수), RSA 개인 키의 DER 길이와 범위, 시간 측정값은 실행마다 달라진다. 확인할 것은 길이, 통과 여부, 참·거짓이다. 비밀 키는 길이만 출력한다.

### 키 생성, 서명, 검증

API는 Ed25519와 거의 같다. `generate()`로 키를 만들고 `sign()`과 `verify()`를 부른다.

```python
from cryptography.hazmat.primitives.asymmetric import mldsa

sk = mldsa.MLDSA65PrivateKey.generate()
pk = sk.public_key()
sig = sk.sign(b"firmware v1.2.3 image digest")
pk.verify(sig, b"firmware v1.2.3 image digest")  # 실패하면 InvalidSignature
```

```text
Python 3.13.18, cryptography 50.0.1

== 1. ML-DSA 키 생성 -> 서명 -> 검증 ==
ML-DSA-44: 검증=통과, 서명 앞 8바이트=e9ae8add0c5d9384
ML-DSA-65: 검증=통과, 서명 앞 8바이트=9093d16468e9337b
ML-DSA-87: 검증=통과, 서명 앞 8바이트=3399c9fae893a6cd
```

## 크기: 공개 키와 서명이 수십 배 커진다

```text
== 2. 크기 측정 (바이트) ==
알고리즘             공개 키     개인 키       서명
ML-DSA-44        1312       32     2420   (개인 키 = 시드)
             시드에서 복원한 공개 키 일치: True
ML-DSA-65        1952       32     3309   (개인 키 = 시드)
             시드에서 복원한 공개 키 일치: True
ML-DSA-87        2592       32     4627   (개인 키 = 시드)
             시드에서 복원한 공개 키 일치: True
Ed25519            32       32       64
ECDSA P-256        65       32    70~72   (공개 키=비압축 점, 서명=DER, 200회)
RSA-2048          256     1216      256   (공개 키=모듈러스, 개인 키=PKCS#8 DER)
RSA-2048 PKCS#8 DER 길이 범위(키 20개): 1216~1219
ML-DSA-65 PKCS#8 DER 개인 키: 54 바이트, SPKI DER 공개 키: 1974 바이트
```

측정 기준을 먼저 밝혀 둔다. ML-DSA와 Ed25519는 라이브러리의 raw 바이트 길이다. ECDSA P-256 공개 키는 압축하지 않은 점(65바이트), 서명은 DER 인코딩이라 200번 서명해 본 길이가 70~72바이트 사이에서 달라졌다. RSA-2048 공개 키는 모듈러스 256바이트, 개인 키는 PKCS#8 DER이며 키마다 1216~1219바이트로 조금씩 다르다.

ML-DSA의 개인 키가 32바이트로 나온 데는 이유가 있다. cryptography 문서는 `private_bytes_raw()`가 개인 키의 **32바이트 시드 형태만** 돌려주고 확장된 형태는 내보내지 않는다고 적고 있다. FIPS 204도 32바이트 시드만 저장해 두고 필요할 때 나머지를 다시 만들어도 된다고 허용한다. 위 출력에서 시드로 복원한 키의 공개 키가 원래와 같다(`True`). 확장된 개인 키는 FIPS 204 표 2 기준 2560, 4032, 4896바이트다. PKCS#8 DER로 내보낸 ML-DSA-65 개인 키가 54바이트에 그치는 것도 시드만 담기 때문이다.

시드는 작아도 개인 키 그 자체다. FIPS 204는 시드에서 개인 키를 복원할 수 있으므로 개인 키와 같은 수준으로 보호해야 한다고 적는다.

- **32바이트** ML-DSA 개인 키 시드 (세 파라미터 공통)
- **1952바이트** ML-DSA-65 공개 키, Ed25519의 61배
- **3309바이트** ML-DSA-65 서명, Ed25519의 약 52배
{: .stat-grid}

{% include viz/bars.html title="공개 키 크기" data="ML-DSA-44:1312|ML-DSA-65:1952|ML-DSA-87:2592|Ed25519:32|ECDSA P-256:65|RSA-2048:256" unit="바이트" note="예제 실행 결과. ECDSA는 비압축 점, RSA는 모듈러스" %}

{% include viz/bars.html title="서명 크기" data="ML-DSA-44:2420|ML-DSA-65:3309|ML-DSA-87:4627|Ed25519:64|ECDSA P-256:72|RSA-2048:256" unit="바이트" note="예제 실행 결과. ECDSA는 DER 인코딩 최대값(측정 범위 70~72)" %}

세 파라미터 세트는 NIST 보안 범주로 구분한다. 범주는 "적어도 이만큼 깨기 어렵다"는 기준이다. NIST 평가 기준에서 범주 2는 SHA-256 충돌 찾기, 범주 3은 AES-192 키 찾기, 범주 5는 AES-256 키 찾기만큼 어려워야 한다.

| 알고리즘 | 보안 범주 (FIPS 204 표 1) | 공개 키 | 개인 키 (저장 형태) | 서명 | 양자 내성 |
| --- | --- | --- | --- | --- | --- |
| ML-DSA-44 | 2 | 1312 | 32 (시드), 확장 시 2560 | 2420 | 있음 |
| ML-DSA-65 | 3 | 1952 | 32 (시드), 확장 시 4032 | 3309 | 있음 |
| ML-DSA-87 | 5 | 2592 | 32 (시드), 확장 시 4896 | 4627 | 있음 |
| Ed25519 | 해당 없음 | 32 | 32 | 64 | 없음 |
| ECDSA P-256 | 해당 없음 | 65 | 32 | 70~72 | 없음 |
| RSA-2048 | 해당 없음 | 256 | 1216~1219 (PKCS#8) | 256 | 없음 |
{: .compare}

크기는 실제 비용으로 이어진다. 인증서 체인에는 공개 키와 서명이 여러 개 들어가므로 체인 하나가 수 KB씩 커진다. 서명을 많이 저장하는 로그, 서명을 담아 보내는 토큰, 패킷 크기가 정해진 프로토콜에서는 미리 크기를 계산해 두어야 한다.

## 변조하면 어떻게 실패하나

메시지 1바이트, 서명 1바이트를 바꾸거나 다른 키로 검증해 본다. 모두 `InvalidSignature` 예외로 끝난다. 어느 쪽이 틀렸는지는 알려 주지 않는다.

```text
== 3. 변조하면 검증이 실패한다 (ML-DSA-65) ==
원본: 통과
메시지 1바이트 변경: InvalidSignature
서명 1바이트 변경: InvalidSignature
다른 공개 키로 검증: InvalidSignature
```

## 컨텍스트 문자열로 용도를 나누기

FIPS 204의 서명에는 메시지 말고 **컨텍스트 문자열**(ctx)이라는 입력이 하나 더 있다. 0~255바이트의 바이트열이고 기본값은 빈 문자열이다. 서명할 때 메시지 앞에 "구분 바이트, ctx 길이, ctx"를 붙인 뒤 처리한다. 그래서 같은 키, 같은 메시지라도 ctx가 다르면 다른 대상에 대한 서명이 된다.

cryptography는 `sign()`과 `verify()`에 `context` 인자를 받는다. ctx `app-v1`로 서명한 뒤 다른 ctx로 검증해 본다.

```python
sig = sk.sign(msg, context=b"app-v1")
pk.verify(sig, msg, context=b"app-v1")  # 통과
pk.verify(sig, msg, context=b"app-v2")  # InvalidSignature
```

```text
== 4. 컨텍스트 문자열 (ctx) ==
ctx=app-v1로 서명, ctx=app-v1로 검증: 통과
ctx=app-v1로 서명, ctx=app-v2로 검증: InvalidSignature
ctx=app-v1로 서명, ctx 없이 검증: InvalidSignature
ctx 255바이트로 서명: 3309 바이트 서명
ctx 256바이트로 서명: ValueError: Context must be at most 255 bytes
```

이것이 **도메인 분리**다. 한 키로 로그인 응답과 업데이트 매니페스트에 모두 서명한다고 해 보자. ctx가 없으면 로그인 과정에서 받은 서명을 매니페스트 서명으로 끼워 넣는 공격을 따로 막아야 한다. 용도마다 ctx를 다르게 정해 두면 그런 서명은 다른 용도에서 검증을 통과하지 못한다. [HKDF에서 info 라벨로 키 용도를 나눈 것](/pki/hkdf/)과 같은 발상이다. ctx 역시 양쪽이 미리 맞춰야 하는 계약이어서, 한쪽만 ctx를 바꾸면 위처럼 `InvalidSignature`만 보인다.

1. **ctx = app-v1** 서명할 때 정한 용도
2. **메시지 앞에 붙임** 구분 바이트, 길이, ctx
3. **서명** 이 묶음 전체에 서명
4. **검증** 같은 ctx로만 통과
{: .flow}

## 같은 메시지를 두 번 서명하면

```text
== 5. 같은 메시지를 두 번 서명 ==
두 서명이 같은가: False
서명1 앞 8바이트: 337559a3a2cc01b2
서명2 앞 8바이트: 6ad59f588349587c
둘 다 검증: 통과, 통과
비교: Ed25519 두 서명이 같은가: True
```

같은 키로 같은 메시지에 두 번 서명했는데 서명이 다르다. 둘 다 검증은 통과한다. 반면 Ed25519는 같은 메시지에 늘 같은 서명을 만든다.

FIPS 204는 두 가지 서명 방식을 정의한다. 기본은 **헤지드**(hedged) 방식이다. 개인 키 안에 들어 있는 비밀 값과 서명할 때마다 새로 뽑는 32바이트 난수 rnd를 함께 섞어 마스크를 만든다. FIPS 204는 새 난수가 부채널 공격을 막는 데 도움이 되고, 개인 키 안의 비밀 값이 서명 순간의 난수 생성기 결함에 대비하는 장치가 된다고 설명한다. 다른 하나는 rnd를 32바이트 0으로 고정한 **결정적**(deterministic) 방식이다. 같은 입력이면 같은 서명이 나오지만, FIPS 204는 부채널 공격이 걱정되는 플랫폼에서는 쓰지 말라고 하며 특히 오류 주입(fault) 공격을 막기 어려워진다고 적는다. 검증 방법은 두 방식이 같아서 검증하는 쪽은 차이를 신경 쓰지 않아도 된다.

cryptography 문서는 어느 방식으로 서명하는지 적어 두지 않았다. 위 실행에서 두 서명이 달랐으니 난수를 섞어 서명하고 있다는 것은 확인된다. `sign()`에는 결정적 방식을 고르는 인자가 없다. 서명이 매번 다르므로 "같은 입력이면 서명 바이트도 같다"고 가정한 테스트나 캐시 키는 깨진다.

## external mu: 메시지 대표값을 따로 계산하기

ML-DSA는 서명 전에 메시지를 64바이트 **mu**(메시지 대표값)로 줄인다. FIPS 204 기준으로 `tr = SHAKE256(공개 키, 64바이트)`를 만들고, `mu = SHAKE256(tr || 0 || ctx 길이 || ctx || 메시지, 64바이트)`로 계산한다. FIPS 204의 서명 알고리즘은 이 mu를 **다른 암호 모듈에서 계산해도 된다**고 적는다.

cryptography는 이것을 "external mu" API로 제공한다. `MLDSAMuHasher`는 mu를 조각 단위로 계산하고, `sign_mu()`와 `verify_mu()`는 이미 계산된 64바이트 mu에 서명하고 검증한다. 큰 메시지는 조금씩 해시에 넣으면 되고, 키가 들어 있는 장치(예를 들어 HSM)에는 64바이트 mu만 넘기면 된다. 다만 헤지드 방식에서 rnd는 반드시 서명하는 모듈 안에서 만들어야 한다고 FIPS 204는 정한다.

```python
hasher = mldsa.MLDSAMuHasher(pk, context=b"app-v1")
hasher.update(b"firmware v1.2.3 ")
hasher.update(b"image digest")
mu = hasher.finalize()      # 64바이트
sig = sk.sign_mu(mu)        # 키가 있는 쪽은 mu만 받는다
```

```text
== 6. external mu (메시지 대표값을 따로 계산) ==
mu 길이: 64 바이트
SHAKE256으로 직접 계산한 mu와 같은가: True
sign_mu 서명을 verify(ctx=app-v1)로 검증: 통과
sign(ctx=app-v1) 서명을 verify_mu로 검증: 통과
```

`hashlib.shake_256`으로 위 공식을 그대로 계산한 값이 라이브러리의 mu와 같다. `sign_mu`로 만든 서명은 일반 `verify`로, 일반 `sign`으로 만든 서명은 `verify_mu`로 검증된다. external mu는 서명 결과를 바꾸지 않고 계산을 나누는 방법일 뿐이다. mu에 ctx가 이미 들어 있으므로 `sign_mu()`는 ctx 인자를 받지 않는다.

```mermaid
flowchart LR
    M["큰 메시지"] --> H["MLDSAMuHasher<br/>공개 키 + ctx"]
    H --> MU["mu<br/>64바이트"]
    MU --> HSM["키 보관 장치<br/>sign_mu"]
    HSM --> SIG["서명"]
    SIG --> V["verify 또는 verify_mu"]
```

FIPS 204에는 **HashML-DSA**라는 별도 변형도 있다. 메시지를 SHA-256이나 SHA-512 같은 해시로 먼저 줄인 뒤 서명하며, 구분 바이트를 1로 써서 일반 ML-DSA(0)와 구별한다. FIPS 204는 일반("pure") ML-DSA를 우선 권하고, 한 키 쌍은 둘 중 한 방식에만 쓰라고 권고한다. 이 글에서 확인한 cryptography 문서와 API에는 HashML-DSA가 보이지 않는다. 위 external mu는 HashML-DSA가 아니라 일반 ML-DSA와 같은 서명을 만든다.

## 속도: 이 컨테이너에서 잰 값

아래 숫자는 이 글을 쓴 Linux 컨테이너에서 한 번 실행해 잰 중앙값이다. 다른 프로세스와 CPU를 나눠 쓰는 환경이라 실행마다 달라지고, 다른 기기의 성능을 대표하지 않는다. 상대적인 크기만 본다.

```text
== 7. 연산 시간 (이 컨테이너, 중앙값, 마이크로초) ==
알고리즘              키 생성        서명        검증
ML-DSA-44        145.7     683.0     168.3
ML-DSA-65        296.1    1080.6     244.7
ML-DSA-87        367.5    1214.9     431.3
Ed25519           46.1      49.1     144.7
ECDSA P-256       19.5      32.5      99.0
RSA-2048       40324.3     431.1      30.2
ML-DSA-65 서명 500회(메시지마다 다름): 최소 294.1, 중앙값 854.3, 최대 6914.8, 최대/최소 23.5배
ML-DSA-65 검증 500회: 최소 211.4, 중앙값 260.5, 최대 406.7, 최대/최소 1.9배
```

{% include viz/bars.html title="서명 1회 (중앙값)" data="ML-DSA-44:683.0|ML-DSA-65:1080.6|ML-DSA-87:1214.9|Ed25519:49.1|ECDSA P-256:32.5|RSA-2048:431.1" unit="µs" note="이 글의 Linux 컨테이너에서 한 번 잰 값. 실행마다 달라진다" %}

{% include viz/bars.html title="검증 1회 (중앙값)" data="ML-DSA-44:168.3|ML-DSA-65:244.7|ML-DSA-87:431.3|Ed25519:144.7|ECDSA P-256:99.0|RSA-2048:30.2" unit="µs" note="이 글의 Linux 컨테이너에서 한 번 잰 값. 실행마다 달라진다" %}

이 실행에서 ML-DSA-65 서명은 Ed25519보다 약 22배 느렸고, 검증은 약 1.7배 느렸다. 검증은 Ed25519와 같은 자릿수다. 키 생성은 RSA-2048보다 훨씬 빠르다.

눈에 띄는 것은 서명 시간의 폭이다. 메시지를 바꿔 가며 500번 서명했을 때 가장 느린 서명이 가장 빠른 서명의 23.5배였고, 검증은 1.9배에 그쳤다. 컨테이너 잡음도 섞여 있지만, 앞에서 본 재시도 구조와 맞는 결과다. 서명은 범위 검사를 통과할 때까지 반복하고, 검증은 한 번에 끝난다. 서명 시간에 엄격한 상한이 필요한 시스템이라면 평균이 아니라 꼬리 지연을 측정해 두어야 한다.

## 다른 양자 내성 서명

- **SLH-DSA (FIPS 205)** 2024년 8월 13일 ML-DSA와 함께 확정된 해시 기반 서명이다. 격자가 아니라 해시 함수의 안전성에만 기대므로, 격자 쪽에 문제가 생겼을 때의 대안이 된다.
- **FN-DSA (FIPS 206 예정)** FALCON에서 온 서명이다. 이 글을 쓰며 확인한 NIST 디지털 서명 프로젝트 페이지는 "FALCON에서 유도한 서명 알고리즘의 FIPS를 개발 중"이라고만 적고 있어, 확정된 표준으로 다루지 않는다.
{: .card-grid}

## 흔한 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| 서명이 늘 같다고 가정하고 테스트를 짠다 | 기본 헤지드 방식은 같은 메시지에도 매번 다른 서명을 만든다 | 서명 바이트 대신 검증 통과 여부를 테스트한다 |
| 32바이트 시드를 덜 중요한 값으로 다룬다 | 시드만으로 개인 키 전체가 복원된다 | 시드를 개인 키와 같은 수준으로 보호한다 |
| 서명 쪽과 검증 쪽 ctx를 따로 정한다 | ctx가 다르면 `InvalidSignature`만 나와 원인을 찾기 어렵다 | ctx를 프로토콜 명세에 상수로 적고 양쪽이 같은 값을 쓴다 |
| 한 키를 여러 용도에 ctx 없이 쓴다 | 한 용도의 서명이 다른 용도에서 통과할 수 있다 | 용도마다 다른 ctx를 쓰거나 키를 나눈다 |
| 서명·키 필드 크기를 Ed25519나 RSA 기준으로 잡는다 | ML-DSA-65 서명은 3309바이트, 공개 키는 1952바이트다 | 데이터베이스 컬럼, 헤더, 패킷 크기를 다시 계산한다 |
| 한 키를 일반 ML-DSA와 HashML-DSA에 함께 쓴다 | FIPS 204는 한 키 쌍을 한 방식에만 쓰라고 권한다 | 키마다 방식을 하나로 정한다 |
| 서명 알고리즘을 직접 구현한다 | 재시도 조건이나 난수 처리에서 생긴 실수가 키를 새게 만들 수 있다 | 검증된 라이브러리를 쓴다 |
{: .compare}

## 정리

- 양자 컴퓨터는 RSA와 ECDSA 서명도 깨지만, 서명 위조는 그 컴퓨터가 생긴 뒤의 일이다. 그래도 오래 쓰는 루트 키와 펌웨어 키는 지금부터 교체를 준비한다.
- ML-DSA는 모듈 격자 위에서 Fiat–Shamir with aborts로 서명한다. 키가 샐 수 있는 답은 버리고 다시 만들기 때문에 서명 시간이 들쭉날쭉하다.
- ML-DSA-65 기준 공개 키 1952바이트, 서명 3309바이트다. 개인 키는 32바이트 시드로 저장할 수 있다.
- ctx로 용도를 나누고, 서명이 매번 달라도 정상이라는 것을 전제로 설계한다.
- external mu는 같은 서명을 만들면서 메시지 해시와 키 연산을 나눠 처리하게 해 준다.
{: .summary}

## 참고

- [NIST FIPS 204: Module-Lattice-Based Digital Signature Standard](https://csrc.nist.gov/pubs/fips/204/final)
- [FIPS 204 PDF (3.4절 헤지드·결정적 서명, 4절 파라미터, 5.2절 ctx, 5.4절 HashML-DSA)](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.204.pdf)
- [NIST FIPS 205: Stateless Hash-Based Digital Signature Standard](https://csrc.nist.gov/pubs/fips/205/final)
- [NIST Digital Signatures 프로젝트 페이지](https://csrc.nist.gov/Projects/digital-signatures)
- [NIST PQC 평가 기준: 보안 범주](https://csrc.nist.gov/projects/post-quantum-cryptography/post-quantum-cryptography-standardization/evaluation-criteria/security-(evaluation-criteria))
- [cryptography ML-DSA 문서](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/mldsa/)
