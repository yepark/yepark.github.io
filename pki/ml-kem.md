---
title: "PQC와 ML-KEM 직접 돌려 보기: 크기, 암묵적 거부, HKDF 연결"
description: "양자 컴퓨터가 RSA·ECDH에 주는 위협과 NIST 표준화 배경, 격자 암호의 직관을 먼저 보고, cryptography 50.0.1로 ML-KEM-768·1024를 실행해 키와 암호문 크기를 재고, 암호문을 변조해도 예외 없이 다른 공유 비밀이 나오는 암묵적 거부와 HKDF·AES-GCM으로 이어 쓰는 방법을 확인합니다. Apple 플랫폼에서의 PQC와 구현 시 주의할 점도 정리합니다."
parent: "보안"
study_group: crypto
nav_order: 7
permalink: /pki/ml-kem/
date: 2026-12-17
first_written: 2026-12-17
last_modified_at: 2026-12-31
last_modified_date: 2026-12-31
seo:
  type: BlogPosting
tags: [PKI, PQC, ML-KEM, FIPS203, KEM, HKDF]
redirect_from:
  - /pki/pqc-kyber/
---

# ML-KEM 직접 돌려 보기: 크기, 암묵적 거부, HKDF 연결
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/c637ccdb-60cf-4dc5-a12c-beeeff9d6901/artifact/cd65ebaa-a548-4f85-8c91-256d48695116" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 24분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

양자 컴퓨터가 왜 위협인지, 격자 암호가 어떤 직관 위에 서 있는지를 먼저 보고, 그다음 단계로 넘어간다. ML-KEM을 실제 라이브러리로 돌려서 무엇이 오가고, 몇 바이트이고, 잘못된 입력에는 어떻게 반응하는지 눈으로 확인한다.

ML-KEM은 NIST가 2024년 8월 13일 최종본으로 발표한 FIPS 203에 정의된 키 캡슐화 방식이다. 예제는 Python의 cryptography 50.0.1로 실행했고, 모든 출력은 실제 실행 결과다.

## 양자 컴퓨터가 위협이 되는 이유


쇼어 알고리즘은 1994년에 발표됐다. 양자 컴퓨터가 충분한 큐비트를 갖추면 RSA-2048을 몇 시간 안에 풀 수 있다는 이론적 근거다. 이 글을 쓰는 시점에도 이 규모의 양자 컴퓨터는 존재하지 않지만, 준비하지 않는 것은 위험하다.

**"지금 수집해서 나중에 복호화"(Harvest Now, Decrypt Later)** 전략이 현실적인 위협이다. 공격자가 오늘 암호화된 트래픽을 대량으로 저장해 두고, 양자 컴퓨터가 실용화되는 시점에 과거 데이터를 복호화할 수 있다. 비밀이 10년 이상 유지되어야 하는 데이터는 지금 당장 PQC로 보호해야 한다.

## NIST PQC 표준화 결과


NIST가 2024년 확정한 세 가지 표준은 각각 역할이 다르다.

| 표준 이름 | 원래 이름 | 역할 | 기반 수학 |
| --- | --- | --- | --- |
| ML-KEM (FIPS 203) | CRYSTALS-Kyber | 키 캡슐화(KEM) | 모듈 격자 (Module-LWE) |
| ML-DSA (FIPS 204) | CRYSTALS-Dilithium | 전자서명 | 모듈 격자 |
| SLH-DSA (FIPS 205) | SPHINCS+ | 전자서명 | 해시 함수 |
{: .compare}

ML-KEM은 키 교환과 암호화에, ML-DSA와 SLH-DSA는 전자서명에 쓰인다. 이 글은 ML-KEM에 집중한다.

## 격자 암호의 직관적 이해


ML-KEM의 안전성은 **LWE(Learning With Errors)** 문제에 기반한다. 직관적으로 설명하면 이렇다.

정확한 선형 방정식 시스템은 풀기 쉽다.

```text
3x + 5y = 23
7x + 2y = 32
→ x, y를 쉽게 구할 수 있다.
```

여기에 **작은 무작위 오차**를 더하면 풀기가 급격히 어려워진다.

```text
3x + 5y + 오차₁ ≈ 23
7x + 2y + 오차₂ ≈ 32
→ 오차의 범위만 알고 x, y는 모른다면 답을 찾기 매우 어렵다.
```

오차가 있는 상태에서 원래 비밀(x, y)을 복구하는 것이 LWE 문제다. 이 문제는 고전 컴퓨터와 양자 컴퓨터 모두 효율적으로 풀기 어렵다는 것이 현재까지의 분석 결과다.

**Module-LWE**는 LWE의 숫자 하나하나를 다항식으로 바꾸고, 그 다항식들로 작은 행렬을 만든 변형이다. 보안성을 유지하면서 키 크기와 연산 속도를 현실적인 수준으로 줄였다.

## 키 합의와 키 캡슐화의 차이


먼저 용어 두 개를 정리한다.

- **키 합의(key agreement)** 양쪽이 각자 키 쌍을 만들고 공개 키를 서로 보낸다. 각자 자기 개인 키와 상대 공개 키로 계산하면 같은 값이 나온다. X25519 같은 Diffie–Hellman 방식이 여기에 속한다.
- **키 캡슐화(KEM, Key Encapsulation Mechanism)** 받는 쪽만 키 쌍을 만든다. 보내는 쪽은 받는 쪽의 공개 키로 무작위 공유 비밀을 만들고, 그 비밀을 담은 암호문을 보낸다. 받는 쪽은 개인 키로 암호문을 열어 같은 비밀을 꺼낸다.
{: .card-grid}

FIPS 203은 공개 키를 **캡슐화 키(encapsulation key, ek)**, 개인 키를 **역캡슐화 키(decapsulation key, dk)**라고 부른다. 이 글도 이 이름을 쓴다.

```mermaid
sequenceDiagram
    participant R as 받는 쪽
    participant S as 보내는 쪽
    Note over R: KeyGen으로 ek와 dk 생성
    R->>S: 캡슐화 키 ek (768은 1184바이트)
    Note over S: Encaps(ek)로 공유 비밀 K와 암호문 c 생성
    S->>R: 암호문 c (768은 1088바이트)
    Note over R: Decaps(dk, c)로 같은 K 복원
    Note over R,S: 양쪽 모두 32바이트 K 보유
```

| 항목 | X25519 (키 합의) | ML-KEM (키 캡슐화) |
| --- | --- | --- |
| 키 쌍을 만드는 쪽 | 양쪽 모두 | 받는 쪽만 |
| 첫 번째로 오가는 값 | 한쪽 공개 키 32바이트 | 캡슐화 키 |
| 두 번째로 오가는 값 | 다른 쪽 공개 키 32바이트 | 암호문 |
| 공유 비밀을 정하는 쪽 | 두 키가 함께 결정 | 보내는 쪽이 무작위로 생성 |
| 공유 비밀 길이 | 32바이트 | 32바이트 |
{: .compare}

메시지 왕복 횟수는 같다. 달라지는 것은 두 번째 메시지가 공개 키가 아니라 암호문이라는 점, 그리고 크기다.

## 예제 실행


[전체 소스 다운로드](/assets/examples/pki/ml-kem.zip)를 풀고 `ml-kem` 폴더에서 실행한다. Python 3.13.18, cryptography 50.0.1에서 확인했다. 이 cryptography 빌드는 OpenSSL 4.0.2를 내장하고 있어, 시스템 OpenSSL 버전과 상관없이 ML-KEM을 쓸 수 있다.

```bash
python3 -m pip install -r requirements.txt
python3 mlkem_demo.py
```

예제는 실행할 때마다 새 키를 만든다. 그래서 공유 비밀의 앞 8바이트와 시간 값은 매번 다르다. 바이트 크기와 `True`·`False` 결과는 같아야 한다.

먼저 라이브러리가 어떤 파라미터 세트를 제공하는지 본다.

```text
== 1. 제공되는 파라미터 세트 ==
cryptography: 50.0.1 / OpenSSL 4.0.2 25 Aug 2026
모듈의 키 클래스: ['MLKEM1024PrivateKey', 'MLKEM1024PublicKey', 'MLKEM768PrivateKey', 'MLKEM768PublicKey']
ML-KEM-512 클래스 있음: False
```

FIPS 203은 ML-KEM-512, 768, 1024 세 가지를 정의하지만 cryptography는 768과 1024만 제공한다. cryptography 문서의 ML-KEM 페이지에도 이 두 가지만 나온다. 그래서 아래에서 ML-KEM-512의 크기는 실행 결과가 아니라 FIPS 203 표의 값만 적는다.

## 키 생성, 캡슐화, 역캡슐화


코드의 핵심은 세 줄이다. 보내는 쪽은 받은 바이트로 캡슐화 키를 다시 만든 뒤 캡슐화한다.

```python
dk = MLKEM768PrivateKey.generate()                 # 받는 쪽: 키 쌍 생성
ek_bytes = dk.public_key().public_bytes_raw()      # 보내는 쪽에 전달

sender_ek = MLKEM768PublicKey.from_public_bytes(ek_bytes)
ss_sender, ct = sender_ek.encapsulate()            # (공유 비밀, 암호문) 순서

ss_receiver = dk.decapsulate(ct)                   # 받는 쪽: 같은 공유 비밀
```

`encapsulate()`는 `(공유 비밀, 암호문)` 순서의 튜플을 돌려준다. 순서를 바꿔 받으면 암호문을 키로 쓰는 실수가 생기니 주의한다.

```text
== 2. 키 생성, 캡슐화, 역캡슐화 ==
[ML-KEM-768]
  캡슐화 키(공개 키): 1184 바이트
  개인 키 raw(시드): 64 바이트
  암호문: 1088 바이트
  공유 비밀: 32 바이트, 앞 8바이트=f4c0f2d00be9290f
  양쪽 공유 비밀 일치: True
[ML-KEM-1024]
  캡슐화 키(공개 키): 1568 바이트
  개인 키 raw(시드): 64 바이트
  암호문: 1568 바이트
  공유 비밀: 32 바이트, 앞 8바이트=4fd24791d449f1e0
  양쪽 공유 비밀 일치: True
[X25519]
  공개 키: 32 바이트
  개인 키: 32 바이트
  공유 비밀: 32 바이트
```

두 파라미터 세트 모두 양쪽 공유 비밀이 같다. 공유 비밀은 X25519와 똑같이 32바이트다. 차이는 선로에 오가는 값의 크기다.

## 크기 비교: 측정값과 FIPS 203 표


FIPS 203 표 3의 크기와 이번 실행에서 잰 값을 나란히 놓았다.

| 파라미터 세트 | 보안 범주 | 캡슐화 키 | 역캡슐화 키 (FIPS 203) | 암호문 | 공유 비밀 |
| --- | --- | --- | --- | --- | --- |
| ML-KEM-512 | 1 | 800 (표준 값만) | 1632 | 768 (표준 값만) | 32 |
| ML-KEM-768 | 3 | 1184 (측정 일치) | 2400 | 1088 (측정 일치) | 32 |
| ML-KEM-1024 | 5 | 1568 (측정 일치) | 3168 | 1568 (측정 일치) | 32 |
| X25519 | 해당 없음 | 공개 키 32 | 개인 키 32 | 공개 키 32 | 32 |
{: .compare}

단위는 모두 바이트다. 보안 범주는 FIPS 203 3.2절과 8절의 값이다. FIPS 203은 각 파라미터 세트가 정해진 키 길이의 블록 암호와 최소 같은 수준이라고 보고, 범주 정의는 NIST SP 800-57 Part 1을 따른다. 숫자가 클수록 강하다. 키 생성에 쓰는 난수 생성기도 512는 128비트, 768은 192비트, 1024는 256비트 이상의 강도를 요구한다.

한 번의 키 교환에서 오가는 바이트는 두 메시지의 합이다. X25519는 32 + 32 = 64바이트, ML-KEM-768은 1184 + 1088 = 2272바이트, ML-KEM-1024는 1568 + 1568 = 3136바이트다. ML-KEM-512는 표준 값으로 계산하면 800 + 768 = 1568바이트다.

{% include viz/bars.html title="키 교환 한 번에 오가는 바이트 (두 메시지 합)" data="X25519:64|ML-KEM-512:1568|ML-KEM-768:2272|ML-KEM-1024:3136" unit="바이트" note="768·1024는 실행 측정값, 512는 FIPS 203 표 3 값" %}

- **2272바이트** ML-KEM-768 한 번의 교환에 오가는 양
- **64바이트** 같은 일을 하는 X25519의 양
- **32바이트** 두 방식 모두의 공유 비밀 길이
{: .stat-grid}

ML-KEM-768은 X25519보다 약 35배 많은 바이트를 보낸다. 대부분의 네트워크 환경에서 2KB 남짓은 큰 부담이 아니지만, 한 패킷에 핸드셰이크를 담아야 하는 프로토콜이나 크기 상한이 고정된 버퍼에서는 미리 확인해야 한다.

## 개인 키가 64바이트인 이유


표에서는 ML-KEM-768의 역캡슐화 키가 2400바이트인데, 실행 결과의 `private_bytes_raw()`는 64바이트였다. 둘 다 맞는 값이다.

FIPS 203의 키 생성은 32바이트 난수 두 개(`d`와 `z`)에서 시작한다. 이 64바이트 시드를 정해진 절차로 펼치면 2400바이트의 역캡슐화 키가 나온다. FIPS 203은 시드를 저장해 두었다가 필요할 때 다시 펼쳐도 된다고 하고, 이때 시드도 역캡슐화 키와 같은 수준으로 보호해야 한다고 적는다. cryptography 문서는 `private_bytes_raw()`와 `private_bytes()`가 64바이트 시드 형태만 돌려주며 펼친 키는 내보내지 않는다고 설명한다.

```text
== 3. 개인 키 시드 왕복 ==
시드 길이: 64 바이트
시드에서 복원한 키의 공개 키가 같음: True
복원한 키로 역캡슐화한 공유 비밀이 같음: True
PKCS#8 DER 길이: 86 바이트 (시드 64바이트 + ASN.1 머리)
32바이트 시드: ValueError
```

{% include viz/bars.html title="개인 키를 저장하는 데 드는 바이트" data="X25519 개인 키:32|ML-KEM 시드 (768·1024 공통):64|ML-KEM-768 펼친 키:2400|ML-KEM-1024 펼친 키:3168" unit="바이트" note="시드는 실행 측정값, 펼친 키는 FIPS 203 표 3 값" %}

`from_seed_bytes()`로 시드를 다시 불러오면 공개 키도, 역캡슐화 결과도 원래 키와 같다. 실무에서 신경 쓸 점은 다른 라이브러리와 키를 주고받을 때다. 상대가 2400바이트 펼친 키를 기대하는지, 64바이트 시드를 기대하는지 형식을 맞춰야 한다.

## 암호문을 변조하면: 암묵적 거부


이제 일부러 망가뜨린다. 정상 암호문의 첫 바이트 한 비트를 뒤집어 역캡슐화한다.

```text
== 4. 암호문 1바이트 변조 (암묵적 거부) ==
예외 없이 반환됨, 길이: 32 바이트
원래 공유 비밀과 같음: False
같은 변조 암호문을 두 번 넣으면 같은 값: True
다른 위치를 변조하면 또 다른 값: True
길이가 틀린 암호문(1087바이트): ValueError
ML-KEM-1024 암호문을 768 키에: ValueError
```

변조한 암호문을 넣어도 예외가 나지 않는다. 32바이트 값이 정상처럼 돌아오지만 원래 공유 비밀과 다르다. 같은 변조 암호문을 다시 넣으면 같은 값이 나오고, 다른 위치를 변조하면 또 다른 값이 나온다. 반면 길이가 틀린 암호문이나 다른 파라미터 세트의 암호문은 `ValueError`로 바로 거부된다. 길이 검사는 FIPS 203이 요구하는 입력 검사이고, 내용 검사는 다른 방식으로 처리된다는 뜻이다.

이 동작을 **암묵적 거부(implicit rejection)**라고 한다. FIPS 203의 역캡슐화는 다음 순서로 진행된다.

1. **복호화** dk로 암호문 c를 풀어 메시지 m′을 얻는다
2. **재유도** m′과 캡슐화 키의 해시로 후보 공유 비밀 K′과 암호화에 쓸 난수 r′을 만든다
3. **거부용 값 준비** 시드에 들어 있던 비밀 값 z와 c를 해시해 K̄를 만든다
4. **재암호화** m′과 r′으로 다시 암호화해 c′을 만든다
5. **c′이 c와 같은가?**
   - 예: K′을 공유 비밀로 돌려준다
   - 아니오: K̄를 공유 비밀로 돌려준다. 오류는 내지 않는다
6. **반환** 어느 쪽이든 32바이트 값 하나만 돌려준다
{: .logic-flow data-title="ML-KEM 역캡슐화의 재암호화 비교"}

복호화한 결과로 다시 암호화해서 받은 암호문과 비교하는 구조를 **Fujisaki–Okamoto(FO) 변환**이라고 한다. FIPS 203은 ML-KEM의 내부 공개 키 암호(K-PKE)를 FO 변환으로 KEM으로 바꿨다고 설명한다. K-PKE만으로는 공격자가 고른 암호문에 대한 반응을 관찰하는 공격(선택 암호문 공격)을 막지 못하는데, 재암호화 비교가 그 틈을 막는다.

왜 오류를 내지 않을까? 역캡슐화가 실패를 알려 주면, 공격자는 조금씩 바꾼 암호문을 보내며 성공과 실패를 관찰해 개인 키에 대한 정보를 모을 수 있다. 그래서 FIPS 203은 비교 결과를 비밀로 다루고 어떤 형태로도 밖에 알리지 말라고 한다. 거부용 값 K̄는 비밀 z와 암호문으로 만들기 때문에, 같은 암호문에는 늘 같은 값이 나오고 공격자는 그 값을 예측할 수 없다. 위 실행에서 같은 변조 암호문이 두 번 다 같은 값을 낸 이유가 이것이다.

## 다른 개인 키로 열면


잘못된 개인 키로 역캡슐화해도 결과는 같은 모양이다.

```text
== 5. 다른 개인 키로 역캡슐화 ==
예외 없이 반환됨, 길이: 32 바이트
원래 공유 비밀과 같음: False
```

다른 키로 풀면 재암호화 결과가 원래 암호문과 맞지 않으므로 역시 거부용 값이 나온다. 앱 입장에서는 변조된 암호문과 잘못된 키를 역캡슐화 단계에서 구분할 수 없다. 둘 다 "정상처럼 보이는 다른 32바이트"다.

## 받은 캡슐화 키를 라이브러리가 검사하는가

보내는 쪽은 상대가 보낸 1184바이트를 그대로 믿고 캡슐화한다. FIPS 203 7.2절은 캡슐화하기 전에 이 키를 두 가지로 검사하라고 정한다. 길이가 맞는지 보는 **형식 검사**와, 12비트씩 묶인 계수 768개가 모두 0~3328(q−1) 범위인지 보는 **모듈러스 검사**다. 12비트로는 4095까지 적을 수 있으니, 길이가 맞아도 범위를 벗어난 키를 만들 수 있다. FIPS 203은 이 검사를 거치지 않은 키로 캡슐화하지 말라고 적고, 검사를 매번 하거나 보내는 쪽이 직접 할 필요는 없다고 덧붙인다.

그래서 cryptography가 이 검사를 해 주는지 직접 확인했다. [ek_check.py](/assets/examples/pki/ml-kem/ek_check.py)는 정상 키에서 첫 계수 하나만 3329와 4095로 바꿔 다시 묶는다. 길이는 1184바이트 그대로다. 같은 Python 3.13.18, cryptography 50.0.1에서 2026년 12월 31일에 실행했다.

```bash
python3 ek_check.py
```

```text
캡슐화 키 1184바이트 = 계수 768개 x 12비트 + rho 32바이트
정상 키의 계수 범위: 5 ~ 3322
정상 키 (1184바이트): 불러오기 통과, 캡슐화 암호문 1088바이트
첫 계수만 3329로 바꾼 키 (1184바이트): 불러오기 거부 - ValueError: An ML-KEM-768 public key is 1184 bytes long
첫 계수만 4095로 바꾼 키 (1184바이트): 불러오기 거부 - ValueError: An ML-KEM-768 public key is 1184 bytes long
마지막 1바이트를 뺀 키 (1183바이트): 불러오기 거부 - ValueError: An ML-KEM-768 public key is 1184 bytes long
```

정상 키의 계수 범위는 키마다 달라진다. 나머지 줄은 매번 같다.

`from_public_bytes`는 범위를 벗어난 키를 불러오는 단계에서 거부했다. 모듈러스 검사가 라이브러리 안에서 일어나니, 이 라이브러리를 쓴다면 같은 검사를 따로 짤 필요는 없다.

다만 오류 문장이 원인을 가리키지 않았다. 계수만 바꾼 1184바이트 키에도 "1184바이트여야 한다"는 길이 오류 문장이 나왔고, 진짜로 1바이트 짧은 키와 문장이 같았다. 로그의 문장만 보고 "상대가 키를 잘라 보냈다"고 판단하면 원인을 잘못 짚는다. 받은 키의 실제 길이를 함께 남겨 두면 두 경우를 나눌 수 있다. 다른 라이브러리나 플랫폼 API로 옮길 때는 이 검사를 하는지부터 확인한다. 이 글에서는 cryptography만 시험했다.

## 실패는 어디서 드러나는가: HKDF와 AES-GCM


FIPS 203은 32바이트 공유 비밀을 대칭 키로 바로 써도 된다고 하면서, 추가로 키를 유도할 때는 승인된 방법으로 하라고 적는다. 실제 프로토콜은 방향별 키, 용도별 키처럼 여러 키가 필요하므로 [HKDF](/pki/hkdf/)로 나누는 것이 보통이다. 예제는 공유 비밀에서 HKDF로 AES-256-GCM 키 하나를 뽑는다.

```python
def derive_aead_key(shared: bytes) -> bytes:
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"yep-demo v1 mlkem768 c2s aes-256-gcm",
    ).derive(shared)
```

info에는 프로토콜 이름, 버전, 사용한 KEM, 방향, 용도를 넣었다. 실제 프로토콜에서는 암호문이나 핸드셰이크 기록의 해시를 info나 salt에 넣어 문맥을 더 단단히 묶기도 한다.

1. **ML-KEM** 32바이트 공유 비밀
2. **HKDF** info로 용도와 방향 구분
3. **AES-256-GCM 키** 32바이트
4. **암호화** 평문 + 16바이트 태그
5. **복호화** 태그 검증
{: .flow}

```text
== 6. HKDF로 AES-256-GCM 키 유도 ==
AES-GCM 키 길이: 32 바이트
암호화 결과 길이: 35 바이트 (평문 19 + 태그 16)
받는 쪽 키 일치: True
정상 복호화: b'hello, post-quantum'
변조된 KEM 암호문에서 유도한 키로 복호화: InvalidTag
```

정상 경로에서는 받는 쪽이 같은 키를 만들고 평문을 복원한다. KEM 암호문을 한 바이트 바꾼 경우에는 역캡슐화가 조용히 다른 값을 내고, HKDF도 조용히 다른 키를 만든다. 문제가 처음 드러나는 곳은 [AES-GCM](/pki/aes-gcm/)의 태그 검증이다. `InvalidTag` 하나만 보이므로, 연동 중에 이 오류를 만나면 데이터 변조뿐 아니라 KEM 암호문 손상, 잘못된 키, HKDF 라벨 불일치까지 모두 의심해야 한다.

```mermaid
flowchart LR
    C["변조된 KEM 암호문"] --> D["Decaps<br/>예외 없음"]
    D --> K["다른 32바이트"]
    K --> H["HKDF<br/>예외 없음"]
    H --> A["AES-GCM 복호화"]
    A --> E["InvalidTag<br/>여기서 처음 드러남"]
```

## 속도: 이 실행 환경에서 잰 값


마지막으로 연산 하나에 걸리는 시간을 쟀다. 연산마다 500회를 7번 반복하고 그 중앙값을 적었다. 이 글을 쓴 Linux 컨테이너(Intel Xeon 2.10GHz, vCPU 4개)에서 잰 값이고, 같은 컨테이너에서도 실행할 때마다 수십 퍼센트씩 흔들렸다. 다른 기기의 성능을 예측하는 값이 아니라, 같은 조건에서 두 방식의 대략적인 비율을 보는 용도다.

```text
== 7. 연산당 시간 (이 실행 환경 기준, 실행마다 다름) ==
ML-KEM-768 키 생성: 중앙값 131.6 µs (최소 107.0)
ML-KEM-768 캡슐화: 중앙값 32.3 µs (최소 30.2)
ML-KEM-768 역캡슐화: 중앙값 50.1 µs (최소 49.1)
ML-KEM-1024 키 생성: 중앙값 161.9 µs (최소 145.0)
ML-KEM-1024 캡슐화: 중앙값 37.1 µs (최소 33.1)
ML-KEM-1024 역캡슐화: 중앙값 56.5 µs (최소 52.5)
X25519 키 생성: 중앙값 48.4 µs (최소 44.9)
X25519 키 생성+교환 (보내는 쪽): 중앙값 97.4 µs (최소 96.1)
X25519 교환: 중앙값 46.2 µs (최소 44.2)
```

역할별로 맞춰 보면, 받는 쪽의 준비 단계는 ML-KEM-768 키 생성 131.6µs와 X25519 키 생성 48.4µs다. 보내는 쪽은 ML-KEM-768 캡슐화 32.3µs와, 자기 키 쌍을 만들고 교환까지 하는 X25519 97.4µs다. 받는 쪽의 마무리는 역캡슐화 50.1µs와 X25519 교환 46.2µs다.

{% include viz/bars.html title="ML-KEM-768과 X25519의 역할별 시간 (중앙값)" data="ML-KEM-768 키 생성:131.6|X25519 키 생성:48.4|ML-KEM-768 캡슐화:32.3|X25519 생성+교환:97.4|ML-KEM-768 역캡슐화:50.1|X25519 교환:46.2" unit="µs" note="이 글의 Linux 컨테이너 한 번 실행, cryptography 50.0.1. 실행마다 수십 퍼센트 달라진다" %}

이 환경에서는 키 생성만 X25519보다 느렸고, 캡슐화와 역캡슐화는 X25519와 비슷하거나 빨랐다. 어느 쪽이든 마이크로초 단위라서, 실제 서비스에서는 연산 시간보다 앞에서 본 바이트 크기 증가가 더 먼저 체감될 가능성이 높다.

## RSA·ECDH와의 비교


| 항목 | RSA-2048 | ECDH-P256 | ML-KEM-768 |
| --- | --- | --- | --- |
| 보안 수준 | 112비트 | 128비트 | 192비트급 (NIST 보안 범주 3) |
| 공개 키 크기 | 256바이트 | 64바이트 | **1,184바이트** |
| 암호문 크기 | 256바이트 | 64바이트 | **1,088바이트** |
| 개인 키 크기 | 1,218바이트 | 32바이트 | **2,400바이트** |
| 양자 내성 | ❌ | ❌ | ✅ |
| 기반 가정 | 소인수분해 | 이산 로그 | Module-LWE |
{: .compare}

키와 암호문이 RSA·ECDH에 비해 훨씬 크다. TLS 핸드셰이크 같은 곳에서 패킷 크기 증가로 이어진다. 이 오버헤드를 감수하더라도 양자 위협을 차단하는 것이 PQC 도입의 판단 기준이다.

{% include viz/bars.html title="공개 키 크기" data="RSA-2048:256|ECDH-P256:64|ML-KEM-768:1184" unit="바이트" note="위 비교표의 값" %}

ML-KEM 뒤의 숫자는 보안 수준을 고르는 파라미터 세트 이름이다. NIST는 대략 AES-128급(ML-KEM-512), AES-192급(ML-KEM-768), AES-256급(ML-KEM-1024) 세 가지를 정의했고, 실제 서비스에서는 ML-KEM-768을 가장 많이 쓴다.

## Apple 플랫폼에서의 PQC


Apple은 2024년 iOS 17.4와 macOS 14.4부터 iMessage에 **PQ3 프로토콜**을 도입했다. ML-KEM의 전신인 Kyber를 키 교환에 사용해 Harvest Now, Decrypt Later 공격에 대응한다.

또한 iOS 26·macOS 26부터 Apple CryptoKit에서 ML-KEM을 직접 쓸 수 있다.

```swift
import CryptoKit

// 키 생성 (iOS 26·macOS 26 이상)
let privateKey = try MLKEM768.PrivateKey()
let publicKey = privateKey.publicKey

// 캡슐화 (송신자): 공유 비밀과 캡슐(암호문)을 함께 만든다
let result = try publicKey.encapsulate()
let sharedSecret = result.sharedSecret
let ciphertext = result.encapsulated

// 역캡슐화 (수신자): 캡슐에서 같은 공유 비밀을 꺼낸다
let recoveredSecret = try privateKey.decapsulate(ciphertext)
precondition(sharedSecret == recoveredSecret)
print("공유 비밀 일치:", sharedSecret == recoveredSecret)
```

macOS 27.2.1과 Swift 6.4.2에서 실행한 결과다.

```text
공유 비밀 일치: true
```

## 흔한 실수


| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| 역캡슐화에서 예외가 안 났으니 성공으로 본다 | 변조나 잘못된 키에도 예외 없이 다른 값이 나온다 | AEAD 태그 검증이나 키 확인 메시지로 성공을 판단한다 |
| `encapsulate()` 결과를 `(암호문, 비밀)`로 받는다 | cryptography는 `(공유 비밀, 암호문)` 순서로 돌려준다 | 반환 순서를 문서로 확인하고 길이(32 / 1088)로 한 번 더 검사한다 |
| 공유 비밀 32바이트를 여러 용도에 그대로 쓴다 | 방향과 용도가 섞여 한쪽 약점이 다른 쪽으로 번진다 | HKDF info로 용도별 키를 따로 유도한다 |
| 개인 키 형식을 2400바이트로만 가정한다 | cryptography는 64바이트 시드만 내보낸다 | 주고받는 형식(시드 또는 펼친 키)을 양쪽이 명시한다 |
| 시드는 키가 아니라고 보고 덜 보호한다 | 시드만 있으면 역캡슐화 키 전체를 다시 만들 수 있다 | FIPS 203대로 역캡슐화 키와 같은 수준으로 보호한다 |
| 캡슐화 키 오류를 문장만 보고 길이 문제로 판단한다 | cryptography는 범위를 벗어난 1184바이트 키에도 길이 오류 문장을 낸다 | 받은 키의 실제 길이를 함께 기록한다 |
| ML-KEM만으로 상대가 누구인지 확인했다고 본다 | 캡슐화 키를 가진 누구나 캡슐화할 수 있다 | 인증서나 전자서명으로 캡슐화 키와 상대를 묶는다 |
| ML-KEM-512를 이 라이브러리에서 찾는다 | cryptography 50.0.1에는 768과 1024만 있다 | 파라미터 세트를 프로토콜에서 정하고, 지원 여부를 먼저 확인한다 |
{: .compare}

## 구현 시 주의할 점


**직접 구현하지 않는다.**  
격자 암호는 오차 샘플링, 반올림, NTT 연산 등에서 생긴 구현 오류가 보안에 영향을 줄 수 있다. Apple CryptoKit처럼 ML-KEM을 제공하는 라이브러리를 사용한다. OpenSSL은 3.5에서 ML-KEM 지원을 추가했다. [OpenSSL의 ML-KEM 문서](https://docs.openssl.org/3.5/man7/EVP_KEM-ML-KEM/)

**키 크기 증가를 미리 반영한다.**  
TLS 핸드셰이크 버퍼, 인증서 저장 필드, 네트워크 패킷 크기를 ML-KEM의 큰 키에 맞게 조정해야 한다. 특히 UDP 기반 프로토콜은 단편화 문제가 생길 수 있다.

**전자서명은 별도로 교체한다.**  
ML-KEM은 키 교환·암호화만 담당한다. RSA나 ECDSA 기반 전자서명은 ML-DSA나 SLH-DSA로 별도 전환해야 한다.

**하이브리드로 시작한다.**  
ML-KEM만 단독으로 쓰기보다, 기존 ECDH와 하이브리드 구성으로 시작하면 PQC 구현 오류가 있더라도 ECDH가 보호막 역할을 한다.

## 정리


- ML-KEM은 받는 쪽만 키 쌍을 만들고, 보내는 쪽은 캡슐화 키로 공유 비밀과 암호문을 만든다.
- ML-KEM-768은 한 번의 교환에 2272바이트가 오간다. X25519의 64바이트보다 크지만 공유 비밀은 똑같이 32바이트다.
- cryptography의 개인 키 raw 값은 64바이트 시드다. FIPS 203 표의 2400바이트는 시드를 펼친 형태다.
- 암호문이 변조되거나 키가 틀려도 역캡슐화는 예외 없이 다른 값을 낸다. 실패는 AES-GCM의 `InvalidTag`에서 처음 보인다.
- 공유 비밀은 HKDF로 용도별 키로 나눠 쓴다.
{: .summary}

## 참고


- [NIST FIPS 203: Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://csrc.nist.gov/pubs/fips/203/final)
- [FIPS 203 PDF (표 2, 표 3, 7.3절 입력 검사, 6.3절 암묵적 거부)](https://nvlpubs.nist.gov/nistpubs/fips/nist.fips.203.pdf)
- [cryptography의 ML-KEM 문서](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/mlkem/)
- [HKDF로 공유 비밀에서 용도별 키 나누기](/pki/hkdf/)
- [NIST Post-Quantum Cryptography Standardization](https://csrc.nist.gov/projects/post-quantum-cryptography)
- [RFC 10024: TLS 1.3의 PQ/T 하이브리드 키 합의](https://www.rfc-editor.org/info/rfc10024)
- [Apple Security Research: iMessage PQ3](https://security.apple.com/blog/imessage-pq3/)
- [Apple CryptoKit MLKEM768](https://developer.apple.com/documentation/cryptokit/mlkem768)
- [Cloudflare Blog: Post-Quantum Cryptography](https://blog.cloudflare.com/post-quantum-cryptography-ga/)
