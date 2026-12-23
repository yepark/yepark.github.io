---
title: "Web3 지갑의 키와 서명: 니모닉에서 SIWE·계정 추상화까지"
description: "BIP-39 니모닉에서 BIP-32/44 경로로 이더리움 주소를 직접 유도해 공식 테스트 벡터와 맞추고, EIP-191·EIP-712·트랜잭션 서명의 차이, low-s, Sign-In with Ethereum 서버 검증, ERC-4337과 패스키 서명자를 오프라인 실행 결과로 정리합니다."
parent: "보안"
study_group: identity
nav_order: 22.5
permalink: /pki/web3-wallet/
date: 2026-12-17
first_written: 2026-12-17
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
seo:
  type: BlogPosting
tags: [PKI, Web3, Ethereum, 지갑, BIP-39, BIP-32, EIP-712, SIWE, ERC-4337, 패스키]
---

# Web3 지갑의 키와 서명: 니모닉에서 SIWE·계정 추상화까지
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/2a21e9a8-f3d5-4c45-87ea-f54db3c56f8f/artifact/a5f61e21-8266-45f6-b700-bff6cb7aaf23" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 26분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

지갑 앱은 화면에 열두 단어를 보여 주고 "안전한 곳에 적어 두라"고 한다. 그 열두 단어가 어떻게 `0x`로 시작하는 주소가 되는지, 지갑이 "서명"을 누를 때 실제로 어떤 바이트에 서명하는지, 서버는 그 서명으로 무엇을 믿어도 되는지를 이 글에서 차례로 따라간다.

[Web3의 실행 경계](/pki/web3/) 글은 로컬 EVM에서 컨트랙트를 배포하고 호출했다. [블록체인](/pki/blockchain/) 글은 해시 연결과 머클 트리를 다뤘다. 이 글은 그 앞단, 즉 **키와 서명**만 본다. 모든 예제는 오프라인에서 실행하며 RPC를 부르지 않고 트랜잭션도 보내지 않는다. 투자나 자산 운용 이야기는 하지 않는다.

## 계정 두 종류: EOA와 컨트랙트 계정

이더리움 계정은 두 종류다. ethereum.org의 계정 문서는 둘을 이렇게 나눈다.

- **EOA(외부 소유 계정)** 개인 키를 가진 사람이 통제한다. 만드는 데 비용이 들지 않고, 트랜잭션을 먼저 시작할 수 있다. 이 글에서 니모닉으로 만드는 계정이 이것이다.
- **컨트랙트 계정** 키가 아니라 코드가 통제한다. 배포에 비용이 들고, 받은 트랜잭션에 반응해서만 움직인다. 개인 키가 없다.
{: .card-grid}

두 계정 모두 nonce, balance, codeHash, storageRoot 네 필드를 가진다. nonce는 EOA라면 보낸 트랜잭션 수이고, 같은 트랜잭션을 다시 실행하는 재전송 공격을 막는다. EOA의 codeHash는 빈 문자열의 해시다. 단, 아래에서 볼 EIP-7702로 코드를 위임한 EOA는 codeHash 자리에 위임 표시가 들어간다.

### 공개 키에서 주소를 만든다

EOA 주소는 공개 키에서 계산한다. 이더리움은 비트코인과 같은 secp256k1 곡선을 쓴다.

1. **개인 키** 32바이트 정수
2. **공개 키** 곡선 위의 점 (x, y), 64바이트
3. **Keccak-256** 32바이트 해시
4. **마지막 20바이트** 주소
5. **EIP-55** 대소문자로 체크섬 표시
{: .flow}

주의할 점이 둘 있다. 첫째, 해시는 NIST의 SHA3-256이 아니라 그 전 단계 제안인 Keccak-256이다. 패딩 규칙이 달라 결과가 다르다. 둘째, 공개 키는 압축 형식이나 앞에 붙는 `0x04` 바이트 없이 x와 y만 이어 붙인 64바이트를 해시한다.

컨트랙트 주소는 공개 키에서 나오지 않는다. `CREATE`는 만든 계정의 주소와 nonce로, `CREATE2`는 만든 계정의 주소, salt, 생성 코드 해시로 계산한다.

### EIP-55: 대소문자로 만든 체크섬

주소 40글자 중 a부터 f까지의 문자를 대문자로 쓸지 소문자로 쓸지를 체크섬으로 쓴다. 소문자 주소 문자열을 Keccak-256으로 해시하고, 같은 위치의 해시 16진 숫자가 8 이상이면 그 글자를 대문자로 쓴다. 숫자는 그대로 둔다. 길이가 늘지 않으니 기존 시스템과 호환된다. EIP-55 문서는 무작위로 잘못 입력한 주소가 우연히 체크섬을 통과할 확률을 0.0247%로 제시한다.

모두 소문자이거나 모두 대문자인 주소는 "체크섬 없음"으로 보는 구현이 많다. 하지만 EIP-55의 테스트 주소 중에는 계산 결과가 우연히 전부 대문자이거나 전부 소문자인 것도 있다. 실행 결과 4절에서 그 경우를 볼 수 있다.

## 열두 단어에서 키까지: BIP-39, BIP-32, BIP-44

지갑은 키를 하나씩 따로 저장하지 않는다. 시드 하나에서 필요한 만큼 키를 만든다. 이 과정은 비트코인 개선 제안(BIP) 세 개가 나눠 맡는다. 세 문서 모두 github.com/bitcoin/bips에서 Status가 Deployed다.

```mermaid
flowchart TD
    E["엔트로피 128비트"] --> M["니모닉 12단어<br/>체크섬 4비트 포함"]
    M -->|"PBKDF2-HMAC-SHA512<br/>2048회"| S["시드 64바이트"]
    P["passphrase<br/>선택"] -.-> S
    S -->|"HMAC-SHA512<br/>키: Bitcoin seed"| MK["마스터 키 m"]
    MK --> A["m/44' 목적"]
    A --> B["m/44'/60' 이더리움"]
    B --> C["m/44'/60'/0' 계정 0"]
    C --> D["m/44'/60'/0'/0 외부 체인"]
    D --> I0["/0 첫 주소"]
    D --> I1["/1 두 번째 주소"]
    D --> I2["/2 ..."]
```

### BIP-39: 단어와 시드

니모닉은 엔트로피(무작위 비트)를 사람이 옮겨 적기 쉬운 단어로 바꾼 것이다. 128비트 엔트로피의 SHA-256 해시에서 앞 4비트를 체크섬으로 떼어 붙이면 132비트가 된다. 이를 11비트씩 12조각으로 자르고, 각 조각을 2048단어 목록의 번호로 읽는다.

| 엔트로피 | 체크섬 | 단어 수 |
| --- | --- | --- |
| 128비트 | 4비트 | 12 |
| 160비트 | 5비트 | 15 |
| 192비트 | 6비트 | 18 |
| 224비트 | 7비트 | 21 |
| 256비트 | 8비트 | 24 |
{: .compare}

시드는 단어 자체에서 만든다. 비밀번호 자리에 니모닉 문장을, salt 자리에 `"mnemonic"` 뒤에 사용자의 passphrase를 붙인 문자열을 넣고 PBKDF2-HMAC-SHA512를 2048번 돌려 64바이트를 얻는다. 두 문자열 모두 유니코드 NFKD로 정규화한다. passphrase를 비워 두면 빈 문자열을 쓴다.

여기서 두 가지가 나온다.

- **passphrase가 다르면 완전히 다른 지갑이 된다.** 틀린 passphrase를 넣어도 오류가 나지 않는다. 그냥 다른, 텅 빈 지갑이 열린다.
- **체크섬은 오타만 잡는다.** 12번째 단어의 일부 비트가 체크섬이라 단어를 하나 바꾸면 대개 검사에 걸린다. 하지만 체크섬이 맞는다고 그 니모닉이 안전하게 만들어졌다는 뜻은 아니다.

### BIP-32: 시드에서 키 나무를 만든다

BIP-32는 시드 하나로 키를 나무처럼 만든다. 시드를 `"Bitcoin seed"`를 키로 HMAC-SHA512에 넣으면 64바이트가 나온다. 왼쪽 32바이트가 마스터 개인 키, 오른쪽 32바이트가 체인 코드다. 체인 코드는 자식 키를 만들 때 섞는 추가 비밀이다. 이더리움 지갑도 이 문자열을 그대로 쓴다.

자식 키는 부모 키와 체인 코드, 자식 번호로 만든다. 번호가 2^31 이상이면 강화(hardened) 유도, 미만이면 일반 유도다. 경로에서 `'`나 `H`가 붙은 번호가 강화 유도다.

| 구분 | HMAC 입력 | 공개 키만으로 자식 공개 키 계산 | 유출 시 위험 |
| --- | --- | --- | --- |
| 강화 (i ≥ 2^31) | `0x00` ‖ 부모 개인 키 ‖ i | 불가능 | 자식 키가 새도 부모는 안전 |
| 일반 (i < 2^31) | 부모 압축 공개 키 ‖ i | 가능 | 부모 xpub + 자식 개인 키 하나로 부모 개인 키 복원 |
{: .compare}

두 경우 모두 HMAC 결과의 왼쪽 32바이트(I_L)를 부모 개인 키에 더해 자식 개인 키를 만든다. 일반 유도에서는 I_L이 공개 정보(부모 공개 키, 체인 코드)만으로 계산된다. 그래서 부모의 확장 공개 키(xpub)가 공개된 상태에서 일반 자식 개인 키 하나가 새면, `부모 개인 키 = 자식 개인 키 - I_L`로 부모 개인 키가 그대로 나온다. 실행 결과 5절에서 이 계산을 실제로 한다.

### BIP-44: 경로에 의미를 붙인다

BIP-44는 나무의 층마다 뜻을 정한다.

```text
m / purpose' / coin_type' / account' / change / address_index
m / 44'      / 60'        / 0'       / 0      / 0
```

purpose는 44로 고정이고, coin_type은 SatoshiLabs의 SLIP-44 목록에서 정한다. 이더리움은 60(강화 성분 `0x8000003C`), 비트코인은 0이다. 앞의 세 층은 강화 유도, change와 address_index는 일반 유도다. 그래서 계정 단위 xpub을 감시용 서버에 주면 서버는 개인 키 없이도 그 계정의 주소를 계속 만들 수 있다. 위 표의 위험이 이 설계의 대가다.

## 예제 실행

[예제 전체 다운로드](/assets/examples/pki/web3-wallet.zip)를 풀고 실행한다. Python 3.13.18과 eth-account 0.13.7(같이 설치되는 eth-keys 0.8.0, eth-utils 6.0.0, eth-abi 6.0.0, pycryptodome 3.24.1)에서 확인했다. BIP-39 시드, BIP-32 유도, 주소, EIP-55, EIP-712 해시는 표준 라이브러리 `hashlib`, `hmac`과 eth-keys의 곡선 연산으로 직접 구현하고, eth-account 결과와 비교한다.

```sh
python3 -m pip install -r requirements.txt
python3 wallet_demo.py
```

니모닉은 BIP-39 공개 테스트 벡터인 `abandon` 11개 + `about`을 쓴다. 이 니모닉의 주소와 개인 키는 누구나 계산할 수 있으므로 **여기에 자산을 넣으면 즉시 잃는다.** 실제 지갑의 니모닉은 이런 스크립트에 넣지 않는다. 서명은 RFC 6979 결정적 서명이라 출력은 실행할 때마다 같다.

### 테스트 벡터로 구현을 맞춘다

```text
== 1. BIP-39 니모닉 체크섬과 시드 ==
단어 수: 12 / 엔트로피: 00000000000000000000000000000000
체크섬 비트: 0011 기대값: 0011 일치: True
마지막 단어를 above로 바꾸면 체크섬 일치: False
passphrase TREZOR 시드 앞 16바이트: c55257c360c07c72029aebc1b53c05ed
공식 테스트 벡터와 일치: True
마스터 xprv 일치: True

== 2. BIP-32 테스트 벡터 1 ==
m    : True
m/0H : True
```

BIP-39 문서가 가리키는 trezor/python-mnemonic의 `vectors.json`은 모든 벡터에 passphrase `TREZOR`를 쓴다. 엔트로피 0인 첫 벡터의 시드와 마스터 xprv가 직접 구현과 같다. BIP-32 테스트 벡터 1(시드 `000102...0f`)의 `m`과 강화 자식 `m/0H` 확장 개인 키도 같다. 이 두 검사가 통과해야 아래 주소 계산을 믿을 수 있다.

### 주소까지

```text
== 3. BIP-44 경로 m/44'/60'/0'/0/0 에서 이더리움 주소 ==
eth-account 문서 예제 주소와 일치: True
공개 키(접두 없는 64바이트) 길이: 64
keccak256(공개 키) 마지막 20바이트: 0x9858effd232b4033e47d90003d41ec34ecaeda94
EIP-55 체크섬 주소: 0x9858EfFD232B4033E47d90003D41EC34EcaEda94
직접 구현 == eth-account: True
m/44'/60'/0'/0/1: 0x6Fac4D18c912343BF86fa7049364Dd4E424Ab9C0
m/44'/60'/0'/0/2: 0xb6716976A3ebe8D39aCEB04372f22Ff8e6802D7A
passphrase 'TREZOR'를 더하면: 0x9c32F71D4DB8Fb9e1A58B0a80dF79935e7256FA6
```

eth-account 문서의 `from_mnemonic` 예제(`health embark ...` 니모닉, 기본 경로)가 문서에 적힌 주소 `0x61Cc...8195`와 같게 나온다. 테스트 니모닉의 첫 주소는 직접 구현과 eth-account가 둘 다 `0x9858EfFD...EcaEda94`로 계산했다. passphrase 하나만 더해도 전혀 다른 주소가 나온다.

{% include viz/bars.html title="단계별 데이터 길이" data="엔트로피:16|시드:64|공개 키:64|Keccak-256:32|주소:20" unit="바이트" note="wallet_demo.py 1·3절과 BIP-39 규격, 12단어 기준" %}

### EIP-55 체크섬

```text
== 4. EIP-55 체크섬 ==
0x52908400098527886E0F7030069857D2E4169EE7 -> 0x52908400098527886E0F7030069857D2E4169EE7 | 체크섬 주소인가: True
0xde709f2102306220921060314715629080e2fb77 -> 0xde709f2102306220921060314715629080e2fb77 | 체크섬 주소인가: True
한 글자 대소문자만 바꾼 주소: 0x9858efFD232B4033E47d90003D41EC34EcaEda94
체크섬 통과: False
```

EIP-55 문서의 테스트 주소 두 개는 체크섬을 계산해도 그대로다. 앞의 것은 전부 대문자, 뒤의 것은 전부 소문자가 정답이다. 그래서 "소문자 주소는 체크섬이 없다"고 단정하지 말고, 사용자에게 받은 주소는 항상 다시 계산해 비교한다. 세 번째 줄처럼 한 글자의 대소문자만 바뀌어도 검사에 걸린다.

### xpub 유출 실험

```text
== 5. 강화 유도와 일반 유도: xpub 유출 실험 ==
xpub만으로 만든 /0 주소: 0x9858EfFD232B4033E47d90003D41EC34EcaEda94
개인 키로 만든 주소와 같음: True
강화 자식 공개 유도: 공개 키만으로는 강화(hardened) 자식을 만들 수 없다
자식 개인 키 + 부모 xpub으로 부모 개인 키 복원: True
복원한 부모 키로 형제 /5 키 계산 == 실제 /5: True
```

`m/44'/60'/0'/0`의 공개 키와 체인 코드만으로 `/0` 주소를 만들었다. 감시 전용 지갑이 쓰는 방식이다. 같은 정보에 `/0`의 개인 키 하나가 더해지자 부모 개인 키가 복원됐고, 그 키로 형제인 `/5`의 개인 키까지 계산했다. 일반 유도 아래의 주소 하나가 새면 그 층 전체가 샌 것과 같다.

## 무엇에 서명하는가: 트랜잭션, EIP-191, EIP-712

지갑의 서명 요청은 크게 세 종류다. 셋 다 같은 secp256k1 키로 서명하지만 서명하는 바이트가 다르다. 바이트가 다르게 설계된 이유는 하나다. **한 용도로 받은 서명을 다른 용도로 쓰지 못하게** 하려는 것이다.

| 항목 | 트랜잭션 서명 | EIP-191 personal_sign | EIP-712 typed data |
| --- | --- | --- | --- |
| 첫 바이트 | `0x02`(EIP-1559 타입) | `0x19`, 버전 `0x45`('E') | `0x19`, 버전 `0x01` |
| 서명 대상 | 타입 바이트 ‖ RLP(chain_id, nonce, ...) | 접두어 ‖ 메시지 길이 ‖ 메시지 | domainSeparator ‖ hashStruct(메시지) |
| 체인 묶기 | chain_id 필드 | 없음, 메시지 안에 적어야 함 | 도메인의 chainId |
| 앱 묶기 | 받는 주소 | 없음, 메시지 안에 적어야 함 | name, version, verifyingContract |
| 사람이 읽기 | 지갑이 필드를 풀어 보여 줌 | 문자열은 읽힘, 의미는 앱이 정함 | 필드 이름과 값이 구조로 보임 |
| 재사용 차단 | 계정 nonce가 체인에서 강제됨 | 앱이 직접 | 앱이 직접(메시지에 nonce·기한) |
{: .compare}

`0x19`라는 첫 바이트에는 이유가 있다. 트랜잭션의 직렬화 형식인 RLP에서 `0x00`부터 `0x7f`까지의 한 바이트는 그 자체가 완결된 값이다. 그러므로 `0x19`로 시작하는 바이트열은 하나의 RLP 구조가 될 수 없고, 서명된 메시지가 트랜잭션으로 오해될 일이 없다. EIP-191 문서가 이 근거를 설명한다.

### EIP-191 personal_sign

```text
== 6. EIP-191 personal_sign ==
서명 대상 바이트: b'\x19Ethereum Signed Message:\n5hello'
서명 길이: 65 바이트 (r 32 + s 32 + v 1)
r 앞 8바이트: 22f6b9cd7ff4f321 / v: 28
복원 주소 == 서명자: True
메시지 한 글자 바꿔 복원: 0x8a2493c6bD4E330d62Be0bF2d9ec395832c56168 | 서명자와 같음: False
```

`hello` 앞에 `\x19Ethereum Signed Message:\n`과 바이트 길이 `5`가 붙는다. 이 전체를 Keccak-256으로 해시해 서명한다.

서명은 r, s, v 세 값이다. r과 s는 ECDSA 서명 자체이고, v는 복원 식별자다. 이더리움은 공개 키를 따로 보내지 않는다. 해시와 (r, s)에서 공개 키 후보가 둘 나오는데, v가 그중 어느 것인지 알려 준다. 그래서 검증은 "이 공개 키로 맞는가"가 아니라 **"복원한 주소가 기대한 주소와 같은가"**로 한다. 컨트랙트의 `ecrecover`도 같은 방식이다.

마지막 줄이 중요하다. 메시지를 한 글자 바꾸면 검증이 "실패"하지 않는다. 다른 주소가 정상적으로 복원된다. 복원된 주소를 기대값과 비교하지 않고 "복원에 성공했으니 통과"로 처리하면 아무 서명이나 받아들이게 된다.

### low-s: 같은 메시지에 서명이 둘

ECDSA에서는 (r, s)가 유효하면 (r, n - s)도 유효하다. n은 곡선의 위수다. v만 뒤집으면 같은 주소가 복원된다.

```text
== 7. low-s 규칙 (EIP-2) ==
s <= n/2: True
s를 n-s로, v를 뒤집은 서명으로 복원: 0x9858EfFD232B4033E47d90003D41EC34EcaEda94 | 서명자와 같음: True
eth-account recover_message: 통과
```

EIP-2는 Homestead 이후 s가 n/2보다 큰 **트랜잭션** 서명을 무효로 정했다. 서명을 바꿔 트랜잭션 해시를 달리 만드는 문제를 막기 위해서다. 하지만 같은 문서가 `ecrecover` 프리컴파일은 바꾸지 않고 큰 s를 계속 받는다고 적었다. 실행 결과에서도 eth-account의 메시지 복원이 큰 s 서명을 통과시켰다. 서명 바이트를 "이미 처리한 요청"의 키로 쓰는 앱이라면, 검증 코드에서 s ≤ n/2를 직접 검사하거나 서명이 아니라 메시지 해시·nonce로 중복을 판단해야 한다.

### 트랜잭션 서명

```text
== 8. 트랜잭션 서명 (전송하지 않음) ==
raw 트랜잭션 첫 바이트: 0x02 (EIP-1559 타입 2) / 길이: 110
복원한 송신자 == 서명자: True
chainId만 10으로 바꾼 트랜잭션 해시가 같은가: False
```

EIP-1559 트랜잭션은 `0x02` 뒤에 RLP 목록이 오며, 그 목록의 첫 필드가 chain_id다. 서명은 서명 필드 셋을 뺀 나머지 전체를 덮는다. 그래서 체인 1에서 서명한 트랜잭션을 체인 10에 그대로 내도 다른 해시가 되어 서명이 맞지 않는다. 이 트랜잭션은 만들기만 했고 어디에도 보내지 않았다.

## EIP-712: 구조를 보여 주고 도메인에 묶는다

personal_sign은 문자열에 서명한다. 앱이 "주문 7번 승인" 같은 의미를 문자열에 넣어도 지갑은 그 의미를 모른다. EIP-712는 메시지를 타입이 있는 구조체로 보내고, 서명 대상에 **도메인**을 섞는다.

```text
digest = keccak256(0x19 0x01 ‖ domainSeparator ‖ hashStruct(message))

domainSeparator = hashStruct(EIP712Domain{name, version, chainId, verifyingContract, salt})
hashStruct(s)   = keccak256(typeHash ‖ encodeData(s))
typeHash        = keccak256("Approval(address owner,string action,uint256 nonce,uint256 deadline)")
```

도메인 필드는 필요한 것만 골라 넣되 순서는 지킨다. name은 앱 이름, version은 서명 형식의 주 버전, chainId는 체인 번호, verifyingContract는 서명을 검증할 컨트랙트 주소다. EIP-712는 지갑이 현재 연결된 체인과 chainId가 다르면 서명을 거부해야 한다고 적는다. `string`이나 `bytes` 같은 가변 길이 값은 그 해시를 32바이트 칸에 넣는다.

예제는 `Approval(owner, action, nonce, deadline)` 구조체에 서명한 뒤, 검증하는 쪽의 도메인만 바꿔 같은 서명을 복원한다.

```text
== 9. EIP-712 구조화 데이터 ==
domainSeparator 앞 8바이트: 5c24d9d0287852df
직접 계산한 digest == eth-account: True
같은 도메인에서 복원 == 서명자: True
chainId 10 검증자에서 복원: 0x48521Bdc... | 서명자와 같음: False
verifyingContract 다름 검증자에서 복원: 0x57EB05eC... | 서명자와 같음: False
name 다름 검증자에서 복원: 0x4B0ba300... | 서명자와 같음: False
nonce를 8로 바꿔 복원 == 서명자: False
같은 메시지·서명을 두 번 검증: True -> 재사용 차단은 nonce를 기록하는 쪽의 몫
```

1. **서명 수신** 구조체와 서명 65바이트
2. **자기 도메인으로 digest 계산** name, version, chainId, verifyingContract는 검증자 자신의 값
3. **복원 주소 == 구조체의 owner?**
   - 예: 다음 단계로
   - 아니오: 다른 체인·다른 앱용 서명이거나 위조다
4. **deadline이 지나지 않았나?**
   - 예: 다음 단계로
   - 아니오: 만료로 거부
5. **nonce를 아직 쓰지 않았나?**
   - 예: nonce를 쓴 것으로 기록하고 실행
   - 아니오: 같은 서명의 재사용으로 거부
{: .logic-flow data-title="EIP-712 서명을 검증하는 순서"}

결과를 정확히 읽어야 한다. 도메인이 바뀌면 같은 서명에서 다른 주소가 복원된다. 그래서 다른 체인이나 다른 앱(다른 verifyingContract)에서 받은 서명은 이 검증자에서 통과하지 못한다. 하지만 EIP-712 문서는 이 규격이 **재전송 방지를 포함하지 않는다**고 분명히 적는다. 도메인 분리는 서로 다른 앱의 똑같은 구조체가 충돌하지 않게 할 뿐이다. 마지막 줄처럼 같은 도메인 안에서 같은 서명은 몇 번이고 다시 검증된다. 한 번만 써야 하는 승인이라면 메시지에 nonce와 deadline을 넣고, 검증자가 쓴 nonce를 기록해야 한다.

## Sign-In with Ethereum: 서명을 로그인으로 쓰기

지갑 연결 버튼을 누르면 앱은 주소를 알게 된다. 그것은 로그인이 아니다. 주소는 공개 정보라 누구나 그 주소를 "내 주소"라고 보낼 수 있다. 로그인은 그 주소의 키로 **이 서비스, 이 시점, 이 요청**에 서명했음을 서버가 검증해야 성립한다. ERC-4361(Sign-In with Ethereum, SIWE)은 이 메시지의 형식을 정한다. eips.ethereum.org에서 Status Final이다.

SIWE 메시지는 사람이 읽을 수 있는 텍스트이고, EIP-191 personal_sign으로 서명한다. 예제가 만든 메시지는 다음과 같다.

```text
app.example.com wants you to sign in with your Ethereum account:
0x9858EfFD232B4033E47d90003D41EC34EcaEda94

Sign in to Yep Demo.

URI: https://app.example.com/login
Version: 1
Chain ID: 1
Nonce: k3Pq9ZxT4mWa
Issued At: 2026-12-17T03:00:00Z
Expiration Time: 2026-12-17T03:05:00Z
```

| 필드 | 뜻 | 서버가 확인할 것 |
| --- | --- | --- |
| 첫 줄 도메인 | 서명을 요청한 사이트 | 내 도메인과 같은가 |
| 주소 | 로그인할 계정, EOA라면 EIP-55 형식 | 복원 주소와 같은가 |
| URI | 로그인 대상 리소스 | 내 출처 아래인가 |
| Chain ID | 계정이 있는 체인 | 내가 받는 체인인가 |
| Nonce | 서버가 발급한 일회용 값, 영숫자 8자 이상 | 내가 발급했고 아직 안 썼는가 |
| Issued At, Expiration Time | 발급·만료 시각 | 지금이 그 사이인가 |
{: .compare}

```mermaid
sequenceDiagram
    participant U as 사용자
    participant W as 지갑
    participant A as 웹 앱
    participant S as 서버
    A->>S: nonce 요청
    S-->>A: nonce 발급 후 저장
    A->>W: SIWE 메시지 서명 요청
    W->>U: 도메인과 내용 표시
    U->>W: 승인
    W-->>A: 서명 65바이트
    A->>S: 메시지 + 서명
    S->>S: 도메인, nonce, 시각, 서명자 검증
    S-->>A: 세션 쿠키 발급
```

ERC-4361은 지갑이 요청을 보낸 페이지의 출처와 메시지의 도메인을 비교해, 호스트가 다르면 개발자 모드가 아닌 한 요청을 거부해야 한다(MUST)고 정한다. 그래도 서버는 같은 검사를 다시 한다. 모든 지갑이 규격을 지킨다고 가정할 수 없기 때문이다. 피싱 사이트가 사용자를 속여 받아 낸 서명은 첫 줄에 피싱 사이트의 도메인이 들어가므로, 진짜 서버가 도메인을 비교하면 막힌다.

예제의 서버는 학습용으로 필수 필드만 정규식으로 읽는다. 주소 형식은 규격의 필드 정의가 EIP-55를 권고(SHOULD)하고 ABNF 주석은 EOA에 대해 따르라고 적는데, 예제 서버는 엄격하게 체크섬 주소만 받도록 했다. 실행 결과는 다음과 같다. 시각은 고정한 값(03:00:30, 만료 시험만 03:06:00)을 넣었다.

```text
정상 로그인: 성공: 세션 주체 0x9858EfFD...
같은 메시지 재전송: 이미 쓴 nonce
다른 도메인에서 받은 서명: 도메인 불일치(app-example.evil.test)
만료 뒤 제출: 만료
문구를 바꿔 제출: 서명자 불일치
만들어 낸 nonce: 발급하지 않은 nonce
주소를 소문자로: EIP-55 주소 아님
원래 메시지를 기한 안에 제출: 성공: 세션 주체 0x9858EfFD...
그 메시지를 한 번 더: 이미 쓴 nonce
```

1. **메시지 형식이 규격에 맞나?**
   - 아니오: 형식 오류로 거부
2. **도메인과 URI가 내 서비스인가?**
   - 아니오: 다른 사이트에서 받은 서명이다
3. **주소가 EIP-55 형식인가?**
   - 아니오: 거부
4. **nonce를 내가 발급했고 아직 안 썼나?**
   - 아니오: 재전송이거나 위조
5. **지금이 발급과 만료 사이인가?**
   - 아니오: 만료
6. **복원 주소가 메시지의 주소와 같은가?**
   - 예: nonce를 쓴 것으로 기록하고 세션 발급
   - 아니오: 메시지가 바뀌었거나 다른 키의 서명
{: .logic-flow data-title="SIWE 서버 검증 순서"}

검증이 끝나면 SIWE의 역할도 끝난다. 이후의 요청은 서버가 발급한 세션으로 처리한다. 매 요청마다 지갑 서명을 받는 구조는 사용자를 서명 요청에 무감각하게 만든다. ERC-4361은 세션을 바뀔 수 있는 리소스가 아니라 주소에 묶으라고 권한다.

컨트랙트 계정(멀티시그나 아래의 스마트 계정)은 개인 키가 없어 `ecrecover`로 검증할 수 없다. 이때는 ERC-1271의 `isValidSignature(bytes32, bytes)`를 그 계정 컨트랙트에 호출하고, 반환값이 `0x1626ba7e`이면 유효로 본다. ERC-4361은 이 결과가 체인 상태에 따라 바뀔 수 있으므로 관련 상태가 바뀌면 세션을 무효화하라고 적는다. 이 검증은 RPC가 필요해 이 글의 예제에서는 실행하지 않았다.

OAuth와 비교하면 차이가 분명해진다. [OpenID Connect](/pki/openid-connect/)에서는 ID 공급자가 서명한 ID 토큰을 받아 iss, aud, nonce, exp를 검증한다. SIWE에서는 사용자 자신의 키가 서명하고, 도메인·nonce·만료를 같은 원리로 검증한다. 신뢰할 대상이 공급자의 공개 키에서 사용자의 주소로 옮겨 갈 뿐, 검사 목록은 거의 같다. 주소가 특정 사람이나 [DID](/pki/did/)와 같다는 보증은 SIWE가 주지 않는다.

## 계정 추상화: ERC-4337

EOA의 규칙은 체인에 고정돼 있다. secp256k1 서명 하나, 개인 키 하나다. 키를 잃으면 계정을 잃고, 다른 서명 방식이나 여러 서명자를 쓸 수 없다. 계정 추상화는 "이 요청이 유효한가"를 판단하는 로직을 컨트랙트 계정의 코드로 옮긴다.

ERC-4337은 합의 규칙을 바꾸지 않고 이를 구현한다. eips.ethereum.org에서 Status Final이다. 사용자는 트랜잭션 대신 **UserOperation**이라는 객체를 별도의 대기열(mempool)에 낸다.

- **UserOperation** sender, nonce, callData, 가스 한도·요금, 선택적 factory·paymaster, signature를 담은 요청
- **Bundler** UserOperation을 모아 검증하고 `handleOps` 트랜잭션 하나로 묶어 낸다
- **EntryPoint** 모든 계정이 공유하는 단일 컨트랙트. 검증 단계와 실행 단계를 나눠 돌린다
- **Account** 스마트 계정. `validateUserOp`에서 서명을 자기 방식대로 검사한다
- **Paymaster** 가스를 대신 내 주는 컨트랙트. 자기 조건으로 승인한다
- **Factory** 계정이 아직 없으면 첫 요청 때 배포한다
{: .card-grid}

```mermaid
flowchart LR
    U["사용자 기기<br/>UserOperation 서명"] --> MP["UserOp 대기열"]
    MP --> B["번들러"]
    B -->|"handleOps"| EP["EntryPoint"]
    EP -->|"1. validateUserOp"| AC["스마트 계정"]
    EP -->|"검증"| PM["페이마스터"]
    EP -->|"2. callData 실행"| AC
    AC --> T["대상 컨트랙트"]
```

EntryPoint는 먼저 모든 UserOperation의 검증 루프를 돈다. 계정이 없으면 만들고, `validateUserOp`를 부르고, 예치금이 최대 비용을 감당하는지 확인한다. 그다음 실행 루프에서 각 계정을 callData로 호출한다.

서명 대상인 userOpHash는 signature를 뺀 UserOperation 필드에 **EntryPoint 주소와 chainId**를 더해 만든다. ERC-4337 문서는 서명이 둘 다에 의존해야 다른 체인이나 다른 EntryPoint 버전에서 재사용되지 않는다고 적는다. EIP-712 도메인과 같은 생각이다.

### 패스키로 서명하는 스마트 계정

[패스키](/pki/passkey/)는 WebAuthn으로 P-256(secp256r1) 곡선 서명을 만든다. 기기의 보안 칩이 키를 지키고, 키를 동기화하는 경우도 있다. 그런데 EOA는 secp256k1만 받는다. 스마트 계정이라면 `validateUserOp` 안에서 P-256 서명을 검증하면 된다.

OpenZeppelin의 WebAuthn 스마트 계정 문서는 이 연결을 이렇게 보여 준다. 클라이언트는 EntryPoint에서 받은 userOpHash를 WebAuthn의 challenge로 넣어 서명한다. 계정 컨트랙트는 서명 r, s와 함께 authenticatorData, clientDataJSON, 그리고 clientDataJSON 안에서 challenge와 type이 있는 위치를 받아 검증한다. 패스키 서명이 무엇을 덮는지는 [패스키](/pki/passkey/) 글에서 직접 실행해 확인했다.

남은 문제는 비용이다. P-256 검증을 Solidity로 하면 가스가 많이 든다. 그래서 프리컴파일(체인에 내장된 함수)이 나왔다.

| 문서 | 상태 | 주소 | 가스 |
| --- | --- | --- | --- |
| RIP-7212 (롤업용) | Final, 2023-06-22 작성 | `0x100` | 3450 |
| EIP-7951 (이더리움 본체) | Final, 2025-05-27 작성 | `0x100` | 6900 |
{: .compare}

{% include viz/bars.html title="P256VERIFY 호출 가스" data="RIP-7212:3450|EIP-7951:6900" unit="gas" note="각 규격 문서에 적힌 값" %}

두 프리컴파일은 입력과 출력이 같다. 입력은 메시지 해시, r, s, 공개 키 x, y를 32바이트씩 이은 160바이트다. 서명이 맞으면 값 1인 32바이트를, 틀리거나 입력이 잘못되면 빈 출력을 돌려준다. 되돌리기(revert)는 하지 않는다. EIP-7951은 RIP-7212를 대체한다며 두 가지를 고쳤다. 복원 과정의 점이 무한원점인지 검사하고, r 비교를 n에 대한 나머지로 한다. base의 webauthn-sol 라이브러리는 RIP-7212 프리컴파일을 먼저 시도하고, 실패하면 Solidity 구현(FreshCryptoLib)으로 넘어간다고 설명한다.

프리컴파일은 "빈 출력"으로 실패를 알린다는 점이 중요하다. 호출이 성공했다는 사실만 보고 통과로 처리하면 모든 서명을 받아들인다. 출력이 32바이트이고 값이 1인지까지 확인해야 한다.

### EIP-7702: EOA에 코드를 위임한다

EIP-7702는 EOA가 컨트랙트 코드를 위임받게 한다. eips.ethereum.org에서 Status Final(Core)이다. 새 트랜잭션 타입 `0x04`에 `[chain_id, address, nonce, y_parity, r, s]` 형식의 권한 목록을 담고, 각 항목은 EOA 키가 `keccak(0x05 ‖ rlp([chain_id, address, nonce]))`에 서명한다. 그러면 그 EOA의 코드 자리에 `0xef0100 ‖ 위임 주소`가 기록되고, 이후 그 EOA를 호출하면 위임한 코드가 실행된다.

이 서명은 위험도가 다르다. EIP-7702 문서는 위임받은 코드가 계정에 무제한으로 접근하므로 지갑이 이 서명을 일반 서명 화면처럼 제공하면 안 된다고 적는다. 또 chain_id를 0으로 두면 모든 체인에서 유효한 권한이 된다. 웹사이트가 요청하는 "한 번 서명"이 계정 전체를 넘기는 서명일 수 있다는 뜻이다.

## 니모닉과 서명에서 흔히 생기는 위험

- **12단어** 니모닉 하나가 모든 주소의 개인 키를 만든다
- **2048회** PBKDF2 반복은 무작위 단어를 전제로 한 값이다
- **65바이트** r, s, v. 서명은 받은 곳 밖에서도 그대로 쓰일 수 있다
- **0.0247%** EIP-55가 잡지 못하는 무작위 오타의 비율
{: .stat-grid}

PBKDF2 반복 2048회는 [Argon2id](/pki/argon2id-password-storage/) 같은 비밀번호 해시에 비하면 아주 가볍다. 니모닉이 128비트 이상의 무작위 엔트로피에서 나온다는 전제가 있기 때문이다. 사람이 고른 단어나 유명한 문장으로 니모닉을 만들면 이 전제가 깨진다. 이 글의 테스트 니모닉이 바로 그런 예다.

니모닉이 새는 경로는 대개 암호학이 아니다. 화면 캡처, 클라우드 사진·메모 동기화, 클립보드, "지갑 복구를 도와주겠다"는 지원 사칭이 흔하다. 앱을 만든다면 니모닉을 표시하는 화면은 캡처와 화면 녹화를 막고, 클립보드 복사를 제공하지 않고, 로그와 크래시 리포트에 절대 남기지 않는다.

## 흔한 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| `ecrecover` 결과를 기대 주소와 비교하지 않는다 | 아무 서명이나 어떤 주소로든 복원된다 | 복원 주소 == 기대 주소를 검사한다 |
| SIWE에서 도메인과 nonce를 검사하지 않는다 | 피싱 사이트가 받은 서명, 재전송한 서명이 통과한다 | 도메인·URI·nonce·만료를 서버에서 검사하고 nonce를 소모한다 |
| EIP-712 도메인이 있으니 재전송이 막힌다고 생각한다 | 규격은 재전송 방지를 포함하지 않는다 | 메시지에 nonce와 deadline을 넣고 검증자가 기록한다 |
| 서명 바이트로 중복 요청을 판별한다 | (r, n-s) 서명도 같은 주소로 복원된다 | low-s를 강제하거나 메시지 해시·nonce로 판별한다 |
| 일반 유도 경로의 xpub을 공유한 채 자식 키를 내보낸다 | 부모 개인 키와 형제 키가 모두 계산된다 | 자식 키를 내보내는 경로는 강화 유도로 나눈다 |
| P-256 프리컴파일 호출 성공만 확인한다 | 실패도 빈 출력으로 정상 반환된다 | 출력 길이 32바이트와 값 1을 확인한다 |
| 컨트랙트 계정 로그인을 `ecrecover`로 검증한다 | 컨트랙트에는 개인 키가 없다 | ERC-1271 `isValidSignature`를 호출한다 |
| EIP-7702 권한 서명을 일반 서명처럼 받는다 | 계정 전체가 위임 코드에 넘어간다 | 지갑 수준에서 별도 절차로만 다룬다 |
{: .compare}

## 정리

- 주소는 secp256k1 공개 키 64바이트의 Keccak-256에서 마지막 20바이트이고, EIP-55는 대소문자로 체크섬을 표시한다.
- 니모닉은 PBKDF2-HMAC-SHA512 2048회로 시드가 되고, BIP-32/44가 `m/44'/60'/0'/0/i` 경로로 키를 만든다. 일반 유도 아래의 키 하나와 xpub이 새면 그 층 전체가 샌다.
- 트랜잭션, EIP-191, EIP-712는 서명 대상 바이트가 달라 서로 섞이지 않는다. EIP-712 도메인은 체인과 앱을 묶지만, 재사용은 nonce로 막아야 한다.
- SIWE 로그인은 서버가 도메인, nonce, 시각, 복원 주소를 모두 검사해야 성립한다.
- ERC-4337 스마트 계정은 검증 로직을 코드로 옮기고, P-256 프리컴파일(RIP-7212, EIP-7951)로 패스키 서명을 체인에서 검증할 수 있다.
{: .summary}

## 참고

- [BIP-39: 니모닉 코드](https://raw.githubusercontent.com/bitcoin/bips/master/bip-0039.mediawiki) (Status: Deployed)
- [BIP-39 테스트 벡터 vectors.json](https://github.com/trezor/python-mnemonic/blob/master/vectors.json)
- [BIP-32: 계층적 결정적 지갑](https://raw.githubusercontent.com/bitcoin/bips/master/bip-0032.mediawiki) (Status: Deployed)
- [BIP-44: 다중 계정 계층 구조](https://raw.githubusercontent.com/bitcoin/bips/master/bip-0044.mediawiki) (Status: Deployed)
- [SLIP-0044: 코인 타입 등록 목록](https://github.com/satoshilabs/slips/blob/master/slip-0044.md)
- [ethereum.org 계정 문서](https://ethereum.org/developers/docs/accounts/)
- [ERC-55: 대소문자 체크섬 주소](https://eips.ethereum.org/EIPS/eip-55) (Final)
- [EIP-2: Homestead와 low-s](https://eips.ethereum.org/EIPS/eip-2) (Final)
- [ERC-191: 서명 데이터 표준](https://eips.ethereum.org/EIPS/eip-191) (Final)
- [EIP-712: 타입이 있는 구조화 데이터 서명](https://eips.ethereum.org/EIPS/eip-712) (Final)
- [EIP-1559: 타입 2 트랜잭션](https://eips.ethereum.org/EIPS/eip-1559) (Final)
- [ERC-1271: 컨트랙트 서명 검증](https://eips.ethereum.org/EIPS/eip-1271) (Final)
- [ERC-4361: Sign-In with Ethereum](https://eips.ethereum.org/EIPS/eip-4361) (Final)
- [ERC-4337: 계정 추상화](https://eips.ethereum.org/EIPS/eip-4337) (Final)
- [RIP-7212: secp256r1 프리컴파일](https://github.com/ethereum/RIPs/blob/master/RIPS/rip-7212.md) (Final)
- [EIP-7951: secp256r1 프리컴파일](https://eips.ethereum.org/EIPS/eip-7951) (Final)
- [EIP-7702: EOA 코드 위임](https://eips.ethereum.org/EIPS/eip-7702) (Final)
- [OpenZeppelin: WebAuthn 스마트 계정](https://docs.openzeppelin.com/contracts/5.x/learn/webauthn-smart-accounts)
- [base webauthn-sol](https://www.github.com/base-org/webauthn-sol)
- [eth-account API 문서](https://eth-account.readthedocs.io/en/stable/eth_account.html)
