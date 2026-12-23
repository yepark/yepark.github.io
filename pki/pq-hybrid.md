---
title: "하이브리드와 단독 양자 내성 암호: X25519MLKEM768과 이중 서명"
description: "고전 알고리즘과 ML-KEM·ML-DSA를 함께 쓰는 하이브리드 방식과 양자 내성 알고리즘만 쓰는 단독 방식의 차이를, TLS 1.3 X25519MLKEM768 결합 실습과 이중 서명 실습, 표준 문서와 정부 권고로 정리합니다."
parent: "보안"
study_group: crypto
nav_order: 7.3
permalink: /pki/pq-hybrid/
date: 2026-12-17
first_written: 2026-12-17
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
seo:
  type: BlogPosting
tags: [PKI, PQC, ML-KEM, ML-DSA, 하이브리드, X25519MLKEM768, TLS1.3, HKDF]
---

# 하이브리드와 단독 양자 내성 암호: X25519MLKEM768과 이중 서명
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/cd10a464-7218-4e12-a66b-bf464aa4292e/artifact/f68db397-5f93-4c22-801b-89a65ae1f844" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 19분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

양자 내성 암호(PQC)로 옮겨 갈 때 가장 먼저 부딪히는 질문이 있다. 기존 알고리즘을 버리고 새 알고리즘만 쓸 것인가, 아니면 둘을 함께 쓸 것인가. 앞의 것을 **단독(pure, standalone) 방식**, 뒤의 것을 **하이브리드(hybrid) 방식**이라고 부른다.

이 글은 두 방식이 무엇이 다른지 먼저 정리하고, TLS 1.3에서 실제로 쓰는 X25519MLKEM768 결합을 Python으로 직접 만들어 본다. 이어서 서명 쪽의 하이브리드인 합성 서명과 이중 서명을 살펴보고, 표준 기관이 어느 쪽을 권하는지 원문으로 확인한다. ML-KEM과 ML-DSA 자체의 동작은 [ML-KEM 글](/pki/ml-kem/)과 [ML-DSA 글](/pki/ml-dsa/)에서, 격자 암호의 배경은 [PQC와 ML-KEM(Kyber)](/pki/ml-kem/#격자-암호의-직관적-이해)에서 다룬다.

## 하이브리드와 단독, 무엇이 다른가

하이브리드는 같은 일을 두 알고리즘으로 한 번씩 하고 결과를 묶는 방식이다. 키 교환이라면 X25519 같은 고전 키 합의와 ML-KEM을 둘 다 실행해 두 공유 비밀을 섞는다. 서명이라면 ECDSA나 Ed25519 서명과 ML-DSA 서명을 둘 다 붙이고 둘 다 검증한다.

목표는 하나다. **둘 중 하나라도 안전하면 전체가 안전하다.** 양자 컴퓨터가 X25519를 깨도 ML-KEM이 버티면 키는 지켜진다. 반대로 아직 역사가 짧은 ML-KEM에서 예상하지 못한 약점이 나와도 X25519가 버티면 키는 지켜진다.

- **하이브리드** 고전 알고리즘과 PQC 알고리즘을 함께 쓴다. 키 교환은 두 비밀을 섞고, 서명은 두 서명이 모두 통과해야 한다
- **단독** PQC 알고리즘만 쓴다. ML-KEM 하나로 키를 만들고 ML-DSA 하나로 서명한다
- **고전 알고리즘** X25519, ECDH, ECDSA, Ed25519, RSA처럼 양자 컴퓨터의 쇼어 알고리즘에 약한 기존 알고리즘
- **PQC 알고리즘** ML-KEM(FIPS 203), ML-DSA(FIPS 204)처럼 양자 컴퓨터로도 풀기 어렵다고 여겨지는 문제에 기댄 알고리즘
{: .card-grid}

두 방식을 항목별로 놓으면 다음과 같다. 크기와 시간 숫자는 아래 실습에서 잰 값이다.

| 항목 | 하이브리드 | 단독 |
| --- | --- | --- |
| 보안 가정 | 고전 문제 **또는** 격자 문제 중 하나만 어려우면 된다 | 격자 문제가 어렵다는 가정 하나에 기댄다 |
| 키 교환 전송 크기 | 2336바이트 (X25519MLKEM768) | 2272바이트 (ML-KEM-768) |
| 서명 크기 | 3373바이트 (ML-DSA-65 + Ed25519) | 3309바이트 (ML-DSA-65) |
| 속도 | 두 알고리즘을 모두 실행한다 | PQC 알고리즘 하나만 실행한다 |
| 구현 복잡도 | 결합 규칙, 순서, 길이 분리를 정확히 맞춰야 한다 | 알고리즘 하나만 맞추면 된다 |
| 표준·규정 | TLS는 RFC 10024로 표준화, 프랑스 ANSSI는 전환기에 필수 | 미국 NSA CNSA 2.0은 하이브리드를 요구하지 않는다 |
{: .compare}

크기만 보면 하이브리드가 단독보다 조금 크다. 큰 몫은 이미 PQC 쪽이 차지하고 있어서, X25519를 더해도 늘어나는 양은 양쪽 합쳐 64바이트다.

## TLS 1.3의 X25519MLKEM768

TLS 1.3에서는 키 교환 방식을 "그룹"이라는 이름으로 고른다. 클라이언트가 ClientHello의 `key_share`에 자기 몫을 싣고, 서버가 ServerHello의 `key_share`에 답을 싣는다. 하이브리드는 이 구조를 바꾸지 않고, 두 알고리즘의 값을 이어 붙여 한 칸에 넣는다.

이 방식은 2026년 8월 **RFC 10024**(Proposed Standard)로 나왔다. 초안 이름은 draft-ietf-tls-ecdhe-mlkem이었고 마지막 초안은 05판이다. 하이브리드를 TLS 1.3에 넣는 일반 설계는 2026년 7월 **RFC 9954**(Informational, 초안 이름 draft-ietf-tls-hybrid-design)로 나왔다.

| 그룹 이름 | 코드포인트 | 결합 순서 | 결합한 공유 비밀 |
| --- | --- | --- | --- |
| X25519MLKEM768 | 4588 (0x11EC) | ML-KEM 먼저, X25519 뒤 | 64바이트 |
| SecP256r1MLKEM768 | 4587 (0x11EB) | ECDHE 먼저, ML-KEM 뒤 | 64바이트 |
| SecP384r1MLKEM1024 | 4589 (0x11ED) | ECDHE 먼저, ML-KEM 뒤 | 80바이트 |
{: .compare}

X25519MLKEM768에서 오가는 값은 다음과 같다.

- 클라이언트 몫: ML-KEM-768 캡슐화 키(1184바이트) 뒤에 X25519 공개 값(32바이트)을 붙인 1216바이트
- 서버 몫: ML-KEM-768 암호문(1088바이트) 뒤에 X25519 공개 값(32바이트)을 붙인 1120바이트
- 공유 비밀: ML-KEM 공유 비밀(32바이트) 뒤에 X25519 공유 비밀(32바이트)을 붙인 64바이트

```mermaid
sequenceDiagram
    participant C as 클라이언트
    participant S as 서버
    Note over C: ML-KEM-768 키 쌍과<br/>X25519 키 쌍 생성
    C->>S: ClientHello key_share<br/>캡슐화 키 1184 || X25519 32
    Note over S: 앞 1184바이트로 캡슐화<br/>뒤 32바이트로 X25519
    S->>C: ServerHello key_share<br/>암호문 1088 || X25519 32
    Note over C: 앞 1088바이트 역캡슐화<br/>뒤 32바이트로 X25519
    Note over C,S: 공유 비밀 = ML-KEM ss || X25519 ss (64바이트)
    Note over C,S: TLS 1.3 키 일정의 HKDF-Extract로 들어간다
```

순서가 그룹마다 다르다는 점에 주의한다. X25519MLKEM768만 ML-KEM을 앞에 둔다. RFC 10024는 이 순서가 역사적인 이유로 뒤집혔다고 적고, FIPS 관점의 이유도 함께 든다. NIST SP 800-56C는 두 비밀을 이어 붙여 HKDF에 넣는 방식을 승인하는데, 이때 앞쪽 값이 FIPS 승인 방식으로 계산된 것이어야 한다는 조건을 둔다. RFC 10024는 이 조건 때문에 X25519MLKEM768에서는 ML-KEM 비밀을 앞에 두고, NIST 곡선을 쓰는 두 그룹에서는 ECDHE 비밀을 앞에 둔다고 설명한다.

결합한 64바이트는 TLS 1.3 키 일정에서 원래 (EC)DHE 공유 비밀이 들어가던 자리에 그대로 들어간다. RFC 9954의 설명이다. 그 다음은 일반 TLS 1.3과 같다. HKDF-Extract로 Handshake Secret을 만들고, 트랜스크립트 해시를 담은 라벨로 트래픽 키를 뽑는다. 이 과정은 [TLS 1.3 글](/pki/tls13/)과 [HKDF 글](/pki/hkdf/)에서 다룬다.

### 단독 ML-KEM 그룹과 X-Wing

TLS에는 단독 ML-KEM 그룹도 정의돼 있다. draft-ietf-tls-mlkem은 MLKEM512(0x0200), MLKEM768(0x0201), MLKEM1024(0x0202)를 정의한다. 2026년 12월 17일 datatracker에서 본 상태는 11판(2026년 9월), Informational 예정, IESG 상태 "RFC Ed Queue"로 아직 RFC 번호가 없다. 세 그룹 모두 IANA 표의 Recommended 칸이 "N"이다. 이 초안은 단독과 하이브리드 중 무엇을 쓸지는 구현하는 쪽이 보안, 성능, 운영 조건을 따져 정하라고만 적는다.

X-Wing은 TLS 그룹이 아니라 범용 KEM 결합기다. X25519와 ML-KEM-768을 묶어 하나의 KEM처럼 쓰게 한다. 공유 비밀은 SHA3-256으로 다음 값을 해시해 만든다.

```text
ss = SHA3-256( ss_M || ss_X || ct_X || pk_X || XWingLabel )
```

`ss_M`은 ML-KEM 공유 비밀, `ss_X`는 X25519 공유 비밀, `ct_X`와 `pk_X`는 X25519의 공개 값들이다. 라벨은 6바이트(`5c2e2f2f5e5c`)다. 공개 키 1216바이트, 암호문 1120바이트, 공유 비밀 32바이트로 X25519MLKEM768과 크기가 같다. draft-connolly-cfrg-xwing-kem은 2026년 12월 17일 기준 11판(2026년 9월 23일)이고, 독립 제출(Independent Submission) 경로의 개인 초안이다. datatracker는 IETF가 보증하지 않는 문서라고 표시한다.

X-Wing이 ML-KEM 암호문은 해시에 넣지 않는 데에는 조건이 있다. 초안은 이 생략이 ML-KEM-768이 쓰는 Fujisaki-Okamoto 변환의 세부에 기대고 있고, 일반적인 KEM에서는 PQ 암호문을 빼도 안전하다고 알려져 있지 않다고 적는다. 다른 KEM으로 같은 결합기를 흉내 내면 안 된다는 뜻이다.

## 예제 실행

[전체 소스 다운로드](/assets/examples/pki/pq-hybrid.zip)를 풀고 실행한다. Python 3.13.18과 cryptography 50.0.1에서 2026년 12월 17일 확인했다. cryptography 50.0.1에는 `mlkem`과 `mldsa` 모듈이 들어 있다.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python pq_hybrid_demo.py
```

예제는 실제 TLS 핸드셰이크를 구현하지 않는다. key_share의 배치와 공유 비밀의 순서만 RFC 10024와 같게 맞추고, 키 유도는 이 예제 전용 라벨로 HKDF를 한 번 부른다. 키는 매번 새로 만들므로 키 앞 8바이트와 시간 측정값은 실행할 때마다 다르다.

## 직접 결합해 보기

클라이언트는 ML-KEM-768 키 쌍과 X25519 키 쌍을 만들고, 캡슐화 키 뒤에 X25519 공개 값을 붙여 보낸다. 서버는 앞 1184바이트와 뒤 32바이트로 나눠 각각 처리한다.

```python
client_share = c_kem.public_key().public_bytes_raw() + x_pub(c_x)  # ML-KEM 먼저

ek = mlkem.MLKEM768PublicKey.from_public_bytes(client_share[:1184])
s_ss_m, kem_ct = ek.encapsulate()
s_ss_x = s_x.exchange(X25519PublicKey.from_public_bytes(client_share[1184:]))
server_share = kem_ct + x_pub(s_x)                                  # 암호문 먼저

server_shared = s_ss_m + s_ss_x   # ML-KEM ss || X25519 ss
```

길이가 고정돼 있기 때문에 길이 필드 없이 오프셋만으로 자를 수 있다. RFC 9954도 같은 이유로 고정 길이를 요구한다. 길이가 바뀔 수 있는 값을 이어 붙이면 경계가 모호해져, 길이 접두어 같은 명확한 인코딩이 따로 필요하다.

```text
== 1. X25519MLKEM768 형태의 키 공유 ==
client key_share: 1216 바이트 (ML-KEM 캡슐화 키 1184 + X25519 32)
server key_share: 1120 바이트 (ML-KEM 암호문 1088 + X25519 32)
결합한 공유 비밀: 64 바이트, 양쪽 일치: True
```

이 64바이트를 [HKDF](/pki/hkdf/)에 넣어 AES-256 키를 뽑는다. info에는 예제 라벨과 함께 양쪽이 주고받은 key_share 전체의 SHA-256 해시를 넣었다. TLS 1.3이 트랜스크립트 해시를 라벨에 담는 것을 흉내 낸 것이다.

```python
def derive_key(shared: bytes, transcript: bytes) -> bytes:
    info = b"yep-demo pq-hybrid v1 " + hashlib.sha256(transcript).digest()
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=info).derive(shared)
```

```text
== 2. HKDF로 키 유도 후 AES-GCM ==
양쪽 키 일치: True, 키 앞 8바이트: a18c91d11956d9fb
클라이언트 복호화: b'hello hybrid'
```

1. **X25519** 고전 키 합의, 32바이트 비밀
2. **ML-KEM-768** 캡슐화, 32바이트 비밀
3. **연결** ML-KEM 먼저, 64바이트
4. **HKDF** 트랜스크립트로 문맥 묶기
5. **AES-GCM** 데이터 암호화
{: .flow}

## 크기는 얼마나 늘어나는가

세 방식이 실제로 주고받는 바이트를 쟀다.

```text
== 5. 주고받는 크기 (바이트) ==
X25519 단독        클라이언트    32  서버    32  합계    64
ML-KEM-768 단독    클라이언트  1184  서버  1088  합계  2272
X25519MLKEM768   클라이언트  1216  서버  1120  합계  2336
```

{% include viz/bars.html title="키 교환에서 주고받는 크기 (클라이언트 + 서버)" data="X25519 단독:64|ML-KEM-768 단독:2272|X25519MLKEM768:2336" unit="바이트" note="pq_hybrid_demo.py 5번 출력, cryptography 50.0.1" %}

- **2272바이트** ML-KEM-768 단독으로 주고받는 양
- **64바이트** 하이브리드가 여기에 더하는 X25519 몫
- **2336바이트** X25519MLKEM768 합계
{: .stat-grid}

X25519만 쓸 때와 비교하면 PQC로 가는 순간 크기가 수십 배가 된다. 하지만 하이브리드와 단독 사이의 차이는 64바이트뿐이다. 크기 때문에 하이브리드를 포기할 이유는 거의 없다는 뜻이다. 오히려 신경 쓸 곳은 ClientHello가 1200바이트를 넘으면서 생기는 일이다. 패킷 하나에 들어가지 않을 수 있어, 길이를 가정한 중간 장비나 버퍼에서 문제가 생길 수 있다.

시간도 대략 재 보았다. X25519는 키 두 개를 만들고 교환 두 번, ML-KEM은 키 생성, 캡슐화, 역캡슐화 한 번씩을 300회 실행한 중앙값이다.

```text
== 6. 한 번의 교환에 드는 시간 (중앙값, 이 기계 기준) ==
X25519 단독          158.6 마이크로초
ML-KEM-768 단독      172.6 마이크로초
하이브리드              302.0 마이크로초
```

이 값은 Python 바인딩을 거친 한 번의 실행 결과이고, 같은 기계에서도 실행할 때마다 수십 마이크로초씩 달라진다. 하이브리드는 두 알고리즘을 모두 돌리므로 대략 두 값의 합이 된다. ML-KEM은 생각보다 느리지 않고 X25519와 같은 자릿수다. 네트워크 왕복 시간에 비하면 둘 다 작은 값이다.

## 한쪽이 깨져도 안전한가

하이브리드의 약속을 직관적으로 확인해 본다. 공격자가 X25519를 깨서 X25519 공유 비밀을 안다고 가정한다. ML-KEM 쪽 32바이트는 모르므로 아무 값이나 넣어 키를 유도한다. 반대로 ML-KEM만 깬 공격자도 같은 방법으로 시험한다.

```python
guess = os.urandom(32)
k_knows_x = derive_key(guess + c_ss_x, transcript)  # X25519 비밀만 안다
k_knows_m = derive_key(c_ss_m + guess, transcript)  # ML-KEM 비밀만 안다
```

```text
== 3. 한쪽 비밀만 아는 공격자 (가정 실험) ==
X25519 비밀만 앎 -> 복호화: InvalidTag
ML-KEM 비밀만 앎 -> 복호화: InvalidTag
둘 다 앎       -> 복호화: b'hello hybrid'
```

1. **공격자가 X25519 비밀을 아는가?**
   - 예: 연결 값의 뒤 32바이트를 채운다
   - 아니오: 뒤 32바이트를 추측해야 한다
2. **공격자가 ML-KEM 비밀을 아는가?**
   - 예: 연결 값의 앞 32바이트를 채운다
   - 아니오: 앞 32바이트를 추측해야 한다
3. **64바이트를 모두 맞혔는가?**
   - 아니오: HKDF 출력이 달라 AES-GCM이 InvalidTag를 낸다
   - 예: 같은 키가 나와 복호화된다
{: .logic-flow data-title="한쪽 비밀만 아는 공격자"}

이 실험은 증명이 아니라 그림이다. 무작위 추측 한 번이 틀린 것을 보여 줄 뿐이다. 실제 안전성 근거는 따로 있다. RFC 9954는 고정 길이 비밀을 이어 붙여 해시 기반 KDF에 넣는 구성이 Bindel 등의 연구가 분석한 dual-PRF 결합기에 해당하고, 해시 함수가 dual-PRF라면 한쪽이 안전할 때 결과도 안전하다고 설명한다. RFC 10024는 여기에 더해 이 분석이 TLS 1.3의 메시지 트랜스크립트에 결정적으로 기대고 있어서, 같은 방식이 다른 프로토콜에서도 안전하다고 가정할 수 없다고 적는다.

## 순진하게 섞으면 안 되는 이유

두 비밀을 섞는 가장 쉬운 생각은 XOR다. 길이도 32바이트로 줄고 코드도 한 줄이다. 또 하나는 아예 한쪽만 쓰는 것이다. 둘 다 피해야 한다.

예제는 같은 무작위 값 `delta`를 두 비밀 모두에 XOR해서, 원래 쌍과 다른 두 번째 쌍을 만든다. 그리고 두 결합 방식에 넣어 본다.

```text
== 4. 순진한 결합 방식과 비교 ==
서로 다른 두 입력 쌍: True
XOR 결합 결과 같음: True
연결 후 HKDF 결과 같음: False
XOR는 순서를 구분하지 못함: True
연결은 순서를 구분함: True
같은 공유 비밀, 다른 트랜스크립트 -> 다른 키: True
```

XOR는 입력이 달라도 결과가 같아질 수 있는 대수적 구조를 그대로 남긴다. 두 입력을 같은 값으로 함께 바꾸면 결과가 변하지 않고, 순서를 바꿔도 결과가 같다. 결과 키가 어떤 입력에서 나왔는지를 묶어 두지 못한다는 뜻이다. 실제 프로토콜에서 공격자가 두 비밀을 마음대로 고를 수는 없으니, 이 출력은 XOR가 깨진다는 증명이 아니라 XOR에 그런 구조가 남아 있다는 예시다. 반면 이어 붙인 뒤 HKDF를 거치면 입력 쌍이 조금만 달라도, 순서만 바뀌어도 전혀 다른 키가 나온다.

표준 문서가 이어 붙이기를 고른 이유는 XOR와의 비교가 아니라 다른 데서 나온다. RFC 9954가 드는 근거는 세 가지다.

- **길이 필드가 필요 없다** 각 비밀의 길이가 고정이라 단순히 이어 붙여도 경계가 분명하다
- **FIPS 승인 방식이다** NIST SP 800-56C가 한쪽이 승인 방식일 때 이어 붙이기를 하이브리드 공유 비밀 생성 방법으로 인정한다
- **분석된 결합기다** dual-PRF 결합기로서 한쪽이 안전하면 결과도 안전하다는 분석이 있다
{: .card-grid}

트랜스크립트 묶기도 같은 맥락이다. 마지막 출력 줄처럼 공유 비밀이 같아도 주고받은 메시지가 다르면 다른 키가 나와야 한다. TLS 1.3은 키 일정의 라벨에 트랜스크립트 해시를 넣어 이를 해결하고, X-Wing은 TLS 같은 바깥 프로토콜이 없을 수 있으므로 X25519의 공개 값과 라벨을 결합 해시 안에 직접 넣는다.

한쪽만 쓰는 실수는 더 단순하다. 두 알고리즘을 다 실행해 놓고 키 유도에는 ML-KEM 비밀만 넣으면, 그건 크기와 시간만 더 쓰는 단독 방식이다. 거꾸로 X25519 비밀만 넣으면 양자 내성이 전혀 없다. 코드 리뷰에서 "두 비밀이 모두 KDF 입력에 들어가는가"를 꼭 확인해야 하는 이유다.

## 서명의 하이브리드: 합성 서명과 이중 인증서

서명에서 하이브리드는 키 교환과 논리가 반대다. 키 교환은 두 비밀을 섞어 하나의 키를 만들지만, 서명은 두 서명을 **둘 다** 검증해야 한다. 하나라도 실패하면 전체가 실패한다(AND). 둘 중 하나만 통과해도 받아 주면(OR) 약한 쪽 하나만 깨도 위조가 되므로 하이브리드의 의미가 사라진다.

방법은 크게 두 가지다.

| 항목 | 합성 서명 (Composite) | 이중 인증서 (병렬 체인) |
| --- | --- | --- |
| 구조 | 공개 키 하나, 서명 값 하나 안에 두 알고리즘을 담는다 | 고전 인증서와 PQC 인증서를 따로 발급한다 |
| 검증 규칙 | 표준이 모든 구성 요소가 통과해야 유효하다고 정한다 | 두 인증서를 모두 확인할지는 프로토콜과 정책이 정해야 한다 |
| 떼어 내기 대응 | 라벨과 접두어로 서명을 합성 알고리즘에 묶는다 | 두 체인이 따로 놀므로 한쪽만 확인하도록 낮추는 길이 생기기 쉽다 |
| 기존 시스템 호환 | 새 알고리즘 식별자를 이해해야 한다 | 기존 검증기는 고전 인증서만 보고 지나갈 수 있다 |
{: .compare}

합성 서명 표준은 IETF LAMPS 작업반의 draft-ietf-lamps-pq-composite-sigs다. datatracker의 이전 판 페이지는 이 초안이 **RFC 10073**(Proposed Standard)으로 나왔다고 표시한다. 마지막 초안은 19판(2026년 4월)이다. 정의된 조합에는 `id-MLDSA65-Ed25519-SHA512`, `id-MLDSA65-ECDSA-P256-SHA512`처럼 ML-DSA-65와 고전 서명을 짝지은 것들이 있다.

초안 19판 기준으로 합성 서명은 메시지를 바로 서명하지 않고, 먼저 다음과 같은 메시지 대표값을 만든다.

```text
M' = Prefix || Label || len(ctx) || ctx || PH(M)
```

`Prefix`는 ASCII 문자열 `CompositeAlgorithmSignatures2025`이고, `Label`은 조합마다 정해진 문자열(예: `COMPSIG-MLDSA65-Ed25519-SHA512`)이며, `PH(M)`은 메시지의 해시(이 조합은 SHA-512)다. 두 구성 요소가 `M'`에 서명하고, 합성 서명 값은 ML-DSA 서명 뒤에 고전 서명을 붙인 것이다. ML-DSA-65 서명이 3309바이트로 고정이라 그 위치에서 자르면 된다.

떼어 내기(stripping) 공격은 합성 서명에서 한쪽 서명만 뽑아, 그 알고리즘의 단독 서명인 것처럼 내미는 공격이다. 초안은 합성 서명이 "약한 분리 불가능성(weak non-separability)"을 갖는다고 설명한다. 공격자가 구성 요소 서명 하나를 흔적 없이 떼어 낼 수 없다는 성질이다. 초안은 Label이 서명을 특정 합성 알고리즘에 묶어 구성 요소 서명이 떼어져 다른 맥락에서 쓰이는 것을 막는 데 도움이 되고, Prefix는 합성 서명을 구성 요소로 다시 쪼개는 것에 대한 추가 보호가 된다고 적는다.

### 이중 서명 실습

예제 7번은 Ed25519와 ML-DSA-65로 같은 값에 서명한다. 서명 대상은 예제 전용 라벨 뒤에 메시지의 SHA-512 해시를 붙인 값이다. **이 형식은 RFC 10073의 합성 서명 형식이 아니다.** 접두어, 길이 필드, ctx가 없고 식별자도 다르다. AND 검증과 도메인 라벨이 왜 필요한지 보여 주기 위한 단순화다.

```python
LABEL = b"yep-demo dual-sig v1"
m_prime = LABEL + hashlib.sha512(msg).digest()
dual_sig = pq_sk.sign(m_prime) + ed_sk.sign(m_prime)   # ML-DSA 먼저, Ed25519 뒤

def verify_dual(sig, message):
    mp = LABEL + hashlib.sha512(message).digest()
    pq_ok = ok(lambda: pq_pk.verify(sig[:PQ_SIG_LEN], mp))
    ed_ok = ok(lambda: ed_pk.verify(sig[PQ_SIG_LEN:], mp))
    return pq_ok and ed_ok   # 둘 다 통과해야 유효
```

```text
== 7. Ed25519 + ML-DSA-65 이중 서명 (RFC 10073 형식 아님) ==
공개 키: Ed25519 32, ML-DSA-65 1952 바이트
서명: ML-DSA-65 3309 + Ed25519 64 = 3373 바이트
정상 서명: True
Ed25519 부분 1비트 변조: False
ML-DSA 부분 1비트 변조: False
다른 메시지: False
ML-DSA 부분만 떼어 원문 단독 서명으로 검증: False
Ed25519 부분만 떼어 원문 단독 서명으로 검증: False
```

1. **서명 길이로 자른다** 앞 3309바이트는 ML-DSA-65, 뒤 64바이트는 Ed25519
2. **ML-DSA-65 검증**
   - 아니오: 전체 실패
   - 예: 다음 단계로
3. **Ed25519 검증**
   - 아니오: 전체 실패
   - 예: 다음 단계로
4. **유효** 두 서명이 모두 통과했다
{: .logic-flow data-title="이중 서명 검증 (AND)"}

어느 한쪽을 1비트만 바꿔도 전체가 실패한다. 마지막 두 줄이 떼어 내기 실험이다. 한쪽 서명만 뽑아 원래 메시지에 대한 단독 서명으로 내밀면 통과하지 않는다. 두 서명 모두 원문이 아니라 라벨이 붙은 값에 서명했기 때문이다. 이 실험은 같은 키를 다른 용도에 쓰지 않는다는 전제에서의 그림이고, 실제 보장은 표준 형식과 그 보안 분석에서 나온다.

{% include viz/bars.html title="서명과 공개 키 크기" data="Ed25519 서명:64|ML-DSA-65 서명:3309|이중 서명:3373|Ed25519 공개 키:32|ML-DSA-65 공개 키:1952" unit="바이트" note="pq_hybrid_demo.py 7번 출력, cryptography 50.0.1" %}

서명에서도 하이브리드가 더하는 양은 작다. ML-DSA-65 서명 3309바이트에 Ed25519의 64바이트가 붙는다. 인증서 체인처럼 서명과 공개 키가 여러 번 나오는 곳에서는 PQC 자체의 크기가 훨씬 큰 문제다.

## 언제 무엇을 고르나

표준 기관의 입장은 한 방향으로 모이지 않는다. 직접 열어 본 문서가 말하는 내용만 옮긴다.

| 기관과 문서 | 날짜 | 하이브리드에 대한 내용 |
| --- | --- | --- |
| NIST IR 8547 | 2026년 10월 | 하이브리드를 수용한다. 키 교환은 승인 방식 하나만 포함하면 다른 입력이 승인되지 않은 알고리즘이어도 FIPS 140 검증이 가능하다. 서명은 하나 이상이 승인 알고리즘이면 이중 서명을 수용한다 |
| NIST IR 8547 전환 일정 | 2026년 10월 | ECDSA, EdDSA, RSA 서명과 ECDH·유한체 DH는 2030년 이후 사용 중단 권고(deprecated), 2035년 이후 금지(disallowed) |
| NSA CNSA 2.0 FAQ | 2024년 12월 (2.1판) | 국가 안보 시스템 개발자에게 하이브리드 인증 제품을 요구하지 않는다. 예외로 IKEv2 프로파일은 기존 키 교환에 ML-KEM-1024를 더한다 |
| ANSSI(프랑스) | 2022년 1월 | 1, 2단계 동안 키 교환과 서명 모두 하이브리드가 필수다. 해시 기반 서명은 예외. 단독 PQC는 3단계(2030년 이후로 예상)에서 선택 사항 |
{: .compare}

정리하면 이렇다. 프랑스 ANSSI는 전환기 동안 하이브리드를 요구한다. 미국 NSA는 하이브리드를 요구하지 않고, 국가 안보 시스템에서는 표준화되지 않은 하이브리드를 쓰지 말라고 한다. NIST는 그 사이에서 하이브리드를 허용하고, 2035년이라는 고전 알고리즘의 끝을 정했다. 어느 쪽이든 고전 알고리즘만 쓰는 상태에서 벗어나야 한다는 점은 같다.

1. **양자 이후에도 오래 지켜야 하는 데이터인가?**
   - 예: 지금 PQC를 넣는다. "지금 수집해 나중에 복호화" 공격 대상이다
   - 아니오: 일정에 맞춰 준비한다
2. **따라야 할 규정이 알고리즘 구성을 정해 두었는가?** (예: 미국 국가 안보 시스템의 CNSA 2.0)
   - 예: 규정이 정한 구성을 따른다
   - 아니오: 다음 단계로
3. **표준화된 하이브리드가 있는가?** (예: TLS 1.3의 X25519MLKEM768)
   - 예: 그 하이브리드를 쓴다. 결합 방식을 직접 만들지 않는다
   - 아니오: 라이브러리가 제공하는 표준 결합기를 기다리거나, 검토된 설계를 따른다
{: .logic-flow data-title="키 교환 방식을 고르는 흐름"}

## 실제 배포 현황

직접 확인한 사실 두 가지만 적는다.

- Google은 2024년 9월 13일 보안 블로그에서 Chrome 131부터 TLS 하이브리드 코드포인트를 Kyber768+X25519(0x6399)에서 ML-KEM768+X25519(0x11EC)로 바꾸고, 기존 하이브리드 Kyber는 더 지원하지 않는다고 밝혔다.
- Cloudflare는 2026년 9월 29일 블로그에서, 방문자와 Cloudflare 사이의 연결 중 브라우저가 만든 트래픽의 약 70%가 X25519MLKEM768 같은 하이브리드 ML-KEM으로 보호된다고 Radar 집계를 인용했다.

즉 웹에서 하이브리드 키 교환은 이미 기본값이다. 브라우저와 서버가 같은 그룹을 지원하면 개발자가 따로 하는 일 없이 쓰인다. 앱이나 자체 프로토콜에서 직접 키 교환을 설계할 때 이 글의 내용이 필요해진다.

## 흔한 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| 두 공유 비밀을 XOR로 섞는다 | 입력을 묶지 못하는 대수 구조가 남고, 표준이 분석한 결합 방식이 아니다 | 고정 길이 비밀을 정해진 순서로 이어 붙여 KDF에 넣는다 |
| 두 알고리즘을 실행하고 한쪽 비밀만 KDF에 넣는다 | 하이브리드처럼 보이지만 실제로는 단독이거나 양자 내성이 없다 | 두 비밀이 모두 KDF 입력에 들어가는지 테스트로 확인한다 |
| X25519MLKEM768에서 X25519를 앞에 둔다 | RFC 10024의 순서는 ML-KEM 먼저다. 상대와 키가 달라진다 | 그룹마다 정해진 순서를 따른다. P-256, P-384 그룹은 ECDHE가 먼저다 |
| 이중 서명에서 하나만 통과해도 받아 준다 | OR 검증이면 약한 쪽 하나만 깨도 위조된다 | 모든 구성 요소가 통과해야 유효로 처리한다 |
| 두 구성 요소가 원문에 그대로 서명한다 | 한쪽을 떼어 단독 서명으로 쓰는 길이 열린다 | 합성 서명 표준(RFC 10073) 형식을 쓴다 |
| X-Wing 결합기를 다른 KEM에 그대로 쓴다 | 암호문 생략은 ML-KEM-768의 구조에 기댄다 | 해당 KEM에 맞게 분석된 결합기를 쓴다 |
| TLS의 결합 방식을 다른 프로토콜에 복사한다 | RFC 10024의 분석은 TLS 1.3 트랜스크립트에 기댄다 | 트랜스크립트를 직접 묶거나 X-Wing 같은 독립 KEM 결합기를 쓴다 |
{: .compare}

## 정리

- 하이브리드는 고전 알고리즘과 PQC를 함께 써서 둘 중 하나만 안전해도 전체가 안전하게 만든다. 단독은 PQC 하나에 기댄다.
- TLS 1.3의 X25519MLKEM768(RFC 10024)은 ML-KEM 몫을 앞에, X25519 몫을 뒤에 붙이고, 64바이트 공유 비밀을 키 일정에 그대로 넣는다.
- 하이브리드가 단독보다 더 쓰는 양은 키 교환 64바이트, Ed25519 서명 64바이트 정도로 작다.
- 키 교환은 이어 붙인 뒤 KDF로 섞고, 서명은 모든 구성 요소가 통과해야 한다. XOR나 OR 검증은 피한다.
- 기관 입장은 다르다. ANSSI는 전환기 하이브리드 필수, NSA는 요구하지 않음, NIST는 허용하며 고전 알고리즘을 2035년 이후 금지한다.
{: .summary}

## 참고

- [RFC 10024: Post-Quantum Traditional (PQ/T) Hybrid Key Agreement Mechanisms for TLS 1.3](https://rfc-editor.org/info/rfc10024/)
- [draft-ietf-tls-ecdhe-mlkem (datatracker, RFC 10024로 발행)](https://datatracker.ietf.org/doc/draft-ietf-tls-ecdhe-mlkem/)
- [draft-ietf-tls-hybrid-design (datatracker, RFC 9954로 발행)](https://datatracker.ietf.org/doc/draft-ietf-tls-hybrid-design/)
- [draft-ietf-tls-mlkem: 단독 ML-KEM TLS 그룹](https://datatracker.ietf.org/doc/draft-ietf-tls-mlkem/)
- [draft-connolly-cfrg-xwing-kem: X-Wing](https://datatracker.ietf.org/doc/draft-connolly-cfrg-xwing-kem/)
- [draft-ietf-lamps-pq-composite-sigs: Composite ML-DSA (RFC 10073로 발행)](https://datatracker.ietf.org/doc/html/draft-ietf-lamps-pq-composite-sigs)
- [NIST IR 8547: Transition to Post-Quantum Cryptography Standards](https://csrc.nist.gov/pubs/ir/8547/final) ([PDF](https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf))
- [NSA CNSA 2.0 FAQ (2.1판)](https://media.defense.gov/2022/Sep/07/2003071836/-1/-1/0/CSI_CNSA_2.0_FAQ_.PDF)
- [ANSSI views on the Post-Quantum Cryptography transition](https://messervices.cyber.gouv.fr/guides/en-anssi-views-post-quantum-cryptography-transition)
- [Google Security Blog: A new path for Kyber on the web](https://security.googleblog.com/2024/09/a-new-path-for-kyber-on-web.html)
- [Cloudflare: Is your domain using post-quantum encryption?](https://blog.cloudflare.com/post-quantum-visibility/)
- [cryptography의 ML-KEM 문서](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/mlkem/)
