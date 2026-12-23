---
title: "DID: 스펙부터 구현까지, did:key·did:web와 VC 검증"
description: "W3C DID Core의 문법·DID 문서·해석 결과를 읽고, Python으로 did:key와 did:web를 만들어 VC를 JWT로 발급·제시·검증합니다. 변조·다른 키·만료·nonce 재사용·폐지가 어디서 거부되는지 실제 출력으로 확인합니다."
parent: "보안"
study_group: identity
nav_order: 23
permalink: /pki/did/
date: 2026-11-25
first_written: 2026-11-25
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
seo:
  type: BlogPosting
tags: [PKI, DID, SSI, Verifiable-Credential, W3C, did-key, did-web, SD-JWT, OpenID4VP]
---

# DID: 스펙부터 구현까지, did:key·did:web와 VC 검증
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/ab0f95ec-b0d3-4202-8f86-e91f1c0d4dc5/artifact/058cad47-b930-470f-8b35-f025f94a2fbc" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 25분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

[X.509 인증서](/pki/x509/)는 "이 공개 키는 이 이름의 것이다"를 CA(인증 기관)가 서명으로 보증한다. 키를 찾는 일과 그 키를 믿는 근거가 한 문서에 묶여 있다.

**DID(Decentralized Identifier, 탈중앙 식별자)**는 이 둘을 나눈다. DID는 식별자에서 공개 키 같은 검증 방법을 찾아가는 규칙만 정한다. "이 사람은 19세 이상이다" 같은 속성은 **VC(Verifiable Credential, 검증 가능한 자격 증명)**가 따로 담는다. 이 글은 W3C 명세를 문법부터 읽고, Python으로 did:key와 did:web를 만든 뒤 VC를 발급·제시·검증한다. 마지막에는 검증이 실패해야 하는 경우를 하나씩 만들어 어디서 거부되는지 확인한다.

## 표준 지도: 무엇이 확정됐고 무엇이 진행 중인가

DID와 VC는 여러 문서로 나뉘어 있다. 2026년 12월 17일에 각 문서의 공식 페이지에서 확인한 상태다.

| 문서 | 다루는 것 | 상태 |
| --- | --- | --- |
| DID Core 1.0 (W3C) | DID 문법, DID 문서, 해석 인터페이스 | 권고안, 2022년 7월 19일 |
| DID v1.1 (W3C) | DID Core 개정. 해석은 별도 문서로 분리 | 후보 권고안 초안(CRD), 2026년 12월 16일 |
| DID Resolution v1 (W3C) | `resolve()`, `dereference()`, 오류 코드 | 후보 권고안 초안(CRD), 2026년 11월 30일 |
| Controlled Identifiers v1.0 (W3C) | `Multikey`·`JsonWebKey` 검증 방법 형식 | 권고안, 2025년 5월 15일 |
| VC Data Model 2.0 (W3C) | VC·VP 데이터 모델 | 권고안, 2025년 5월 15일 |
| VC Data Integrity 1.0, EdDSA Cryptosuites v1.0 (W3C) | 문서 안에 넣는 증명(`proof`) | 둘 다 권고안, 2025년 5월 15일 |
| VC-JOSE-COSE (W3C) | VC를 JWT·COSE로 감싸는 증명 | 권고안, 현재 판 2026년 10월 13일 |
| Bitstring Status List v1.0 (W3C) | 폐지·정지 상태 목록 | 권고안, 2025년 5월 15일 |
| RFC 9901 SD-JWT (IETF) | JWT 선택적 공개 | 표준 트랙 RFC, 2025년 11월 |
| SD-JWT VC (IETF) | SD-JWT로 만든 자격 증명 형식 | draft-28, RFC 편집 대기열 |
| OpenID4VCI 1.0, OpenID4VP 1.0 | 지갑으로 발급·제시하는 프로토콜 | Final, 2025년 9월 16일 / 2025년 7월 9일 |
{: .compare}

DID v1.1과 DID Resolution은 아직 권고안이 아니다. 둘 다 구현 피드백을 받는 단계라 세부 사항이 바뀔 수 있다. 확정된 기준이 필요하면 DID Core 1.0을 따르고, v1.1의 변경점은 참고로 본다.

## 키 식별과 속성 증명의 역할을 나눈다

DID와 VC를 읽을 때 가장 먼저 나눌 것은 세 질문이다.

- **이 키는 누구의 것인가** DID를 해석해 DID 문서에서 검증 방법을 찾는다. DID의 일이다
- **이 주장에 누가 서명했나** VC의 서명을 발급자 DID의 키로 확인한다. VC 증명 방식의 일이다
- **그 발급자를 믿을 것인가** 어느 기관의 어떤 자격 증명을 받을지는 검증자의 정책이다. 어떤 명세도 대신 정해 주지 않는다
{: .card-grid}

X.509에서도 이 구분은 있다. 서명이 맞는지와 그 CA를 신뢰 앵커로 둘지는 다른 문제다. DID를 쓴다고 이 판단이 사라지지 않는다. 판단하는 위치가 CA 목록에서 검증자의 발급자 정책으로 옮겨 갈 뿐이다.

## DID 문법

DID Core 1.0의 ABNF(문법 규칙)는 짧다.

```text
did                = "did:" method-name ":" method-specific-id
method-name        = 1*method-char
method-char        = %x61-7A / DIGIT          ; 소문자와 숫자만
method-specific-id = *( *idchar ":" ) 1*idchar
idchar             = ALPHA / DIGIT / "." / "-" / "_" / pct-encoded
```

1. **`did:`** 고정 접두사
2. **method 이름** 소문자·숫자. `key`, `web`, `peer` 등
3. **method별 식별자** 콜론으로 구간을 나눌 수 있다
{: .flow}

`method-name`은 소문자와 숫자만 허용한다. 그래서 `did:Key:...`는 문법 오류다. 예제의 해석기도 이 규칙으로 `INVALID_DID`를 돌려준다.

### DID URL: 경로, 쿼리, 프래그먼트

DID 뒤에 URI처럼 경로·쿼리·프래그먼트를 붙이면 **DID URL**이 된다.

```text
did-url = did path-abempty [ "?" query ] [ "#" fragment ]

did:example:123456/path          경로
did:example:123456?versionId=1   쿼리. DID 매개변수에 쓴다
did:example:123456#public-key-0  프래그먼트. DID 문서 안의 항목을 가리킨다
```

실무에서 가장 많이 보는 것은 프래그먼트다. JWT 헤더의 `kid`(키 식별자)에 `did:web:issuer.example#key-1`처럼 적으면, 검증자는 DID 문서를 받아 그 `id`를 가진 검증 방법을 찾는다. 이처럼 DID URL로 문서 안의 항목을 꺼내는 과정을 **역참조(dereferencing)**라고 한다.

## DID 문서

DID를 해석하면 **DID 문서**가 나온다. DID Core가 정의하는 주요 속성은 다음과 같다.

| 속성 | 뜻 |
| --- | --- |
| `id` | 필수. 이 문서가 설명하는 DID |
| `controller` | 선택. 이 DID 문서를 바꿀 권한이 있는 DID |
| `alsoKnownAs` | 선택. 같은 주체를 가리킨다고 주장하는 다른 URI. 주장일 뿐 증명은 아니다 |
| `verificationMethod` | 선택. 공개 키 등 검증 방법 목록 |
| `service` | 선택. 주체와 상호 작용할 엔드포인트 |
{: .compare}

검증 방법을 어디에 쓸 수 있는지는 **검증 관계(verification relationship)**가 정한다. 같은 키라도 어느 관계에 들어 있느냐에 따라 허용되는 용도가 다르다.

- **authentication** 주체 본인임을 인증할 때. 로그인이나 제시물 서명
- **assertionMethod** 주장을 표현할 때. VC 발급 서명이 대표적이다
- **keyAgreement** 공유 키를 협상할 때. 암호화 통신 준비
- **capabilityInvocation** 권한을 행사할 때. 보호된 API 호출 등
- **capabilityDelegation** 권한을 다른 주체에게 넘길 때
{: .card-grid}

검증자는 서명이 맞는지만 보지 않는다. 그 키가 요구한 관계에 등록돼 있는지도 확인한다. VC 서명이면 발급자 문서의 `assertionMethod`에 있어야 한다. 이 글의 예제는 VP 서명 키를 보유자 문서의 `authentication`에서 찾는다. 한 관계에 등록된 키를 다른 관계의 용도로 자동 허용하지 않는다.

```mermaid
flowchart LR
    D["DID<br/>did:web:issuer.example"] -->|"resolve()"| DOC["DID 문서"]
    DOC --> VM["verificationMethod<br/>#key-1 공개 키"]
    DOC --> AM["assertionMethod<br/>#key-1 참조"]
    K["JWT 헤더 kid<br/>...#key-1"] -->|"역참조"| VM
    AM -.->|"VC 서명에 허용"| VM
```

## DID 해석: resolve()가 돌려주는 것

DID Resolution 명세는 해석을 추상 함수로 정의한다. 구현 언어나 전송 방식과 상관없이 입력과 출력의 모양이 같아야 한다는 뜻이다.

```text
resolve(did, resolutionOptions)
  → « didResolutionMetadata, didDocument, didDocumentMetadata »

dereference(didUrl, dereferenceOptions)
  → « dereferencingMetadata, contentStream, contentMetadata »
```

| 결과 | 성공 | 실패 |
| --- | --- | --- |
| `didResolutionMetadata` | 해석 과정 정보 | `error` 필수 |
| `didDocument` | DID 문서 | `null` |
| `didDocumentMetadata` | `created`, `updated`, `versionId`, `deactivated` 등 | 비어 있음 |
{: .compare}

오류 코드는 `INVALID_DID`(문법 위반), `METHOD_NOT_SUPPORTED`(지원하지 않는 method), `NOT_FOUND`(없는 DID), `INVALID_OPTIONS`, `INTERNAL_ERROR` 등이다. 비활성화된 DID는 오류가 아니다. 문서는 `null`이고 `didDocumentMetadata.deactivated`가 `true`로 나온다. 검증자는 오류와 비활성화를 구분해 처리해야 한다.

해석 단계의 흐름은 이렇다.

1. **DID 문법이 맞나?**
   - 아니오: `INVALID_DID`
   - 예: 다음 단계로
2. **이 method를 지원하나?**
   - 아니오: `METHOD_NOT_SUPPORTED`
   - 예: 다음 단계로
3. **method 규칙으로 문서를 찾았나?** did:key는 식별자에서 계산하고, did:web는 HTTPS로 받는다
   - 아니오: `NOT_FOUND`
   - 예: 다음 단계로
4. **비활성화됐나?**
   - 예: 문서 `null`, `deactivated: true`
   - 아니오: 다음 단계로
5. **결과** DID 문서와 두 메타데이터를 돌려준다
{: .logic-flow data-title="resolve()가 결과를 만드는 흐름"}

## DID method 비교

DID 문법은 공통이지만, 생성·조회·갱신·비활성화 방법은 method가 정한다. 신뢰 모델도 method마다 다르다.

| Method | 문서를 얻는 곳 | 갱신 | 맞는 용도 |
| --- | --- | --- | --- |
| `did:key` | 식별자 자체에서 계산 | 불가. 키를 바꾸면 다른 DID | 짧게 쓰는 보유자 키, 테스트 |
| `did:web` | HTTPS로 `did.json` 조회 | 서버 파일 교체 | 도메인을 가진 발급자·검증자 |
| `did:peer` | 당사자끼리 주고받음. 원장 불필요 | method의 numalgo 규칙 | 소수 당사자 사이의 비공개 관계 |
| 원장 기반 method | 블록체인 등 공유 원장 | 원장 트랜잭션 | 변경 이력이 원장에 남아야 할 때 |
{: .compare}

did:peer는 DIF(Decentralized Identity Foundation)의 v1.0 초안 명세다. 하나의 키에서 바로 만드는 numalgo 0, 여러 키와 서비스를 담는 numalgo 2, 긴 형식의 해시를 짧은 형식으로 쓰는 numalgo 4 등이 있다. 원장 기반 method는 원장의 가용성과 확정성에 의존한다는 점만 기억하고, 이 글에서는 다루지 않는다. 블록체인 실행 경계는 [Web3](/pki/web3/) 글에서 다뤘다.

### did:key: 공개 키가 곧 식별자

did:key 명세(W3C CCG, v0.9)와 Controlled Identifiers v1.0의 `Multikey` 규칙에 따르면 Ed25519 공개 키는 이렇게 식별자가 된다.

1. **공개 키** Ed25519 32바이트
2. **헤더 붙이기** multicodec `ed25519-pub`(0xed)의 varint 표현 `0xed01`
3. **34바이트** 헤더 2 + 키 32
4. **base58btc** Bitcoin식 58진 인코딩
5. **`z` 접두** multibase에서 base58btc를 뜻하는 글자
{: .flow}

결과는 `did:key:z6Mk...` 모양이다. Ed25519 did:key가 모두 `z6Mk`로 시작하는 것은 같은 `0xed01` 헤더가 앞에 오기 때문이다. 해석은 거꾸로 한다. `z`를 떼고 base58을 풀어 앞 2바이트가 `ed01`이고 전체가 34바이트인지 확인한 뒤, 나머지 32바이트를 공개 키로 쓴다. 문서를 어디서 받아 올 필요가 없으니 네트워크도 필요 없다.

대신 문서가 식별자에서 계산되므로 문서를 바꿀 방법이 없다. 키를 교체하면 다른 DID가 된다. 오래 유지할 발급자 식별자로는 맞지 않는다.

### did:web: 도메인의 HTTPS가 신뢰 근거

did:web는 식별자를 URL로 바꿔 `did.json`을 받는다. 명세의 변환 규칙은 다음과 같다.

1. **콜론을 슬래시로** method별 식별자의 `:`를 `/`로 바꾼다
2. **포트 복원** 도메인의 `%3A`를 `:`로 되돌린다
3. **`https://` 붙이기**
4. **경로가 있나?**
   - 아니오: `/.well-known`을 붙인다
   - 예: 그대로 둔다
5. **`/did.json` 붙이기**
{: .logic-flow data-title="did:web 식별자를 URL로 바꾸는 규칙"}

```text
did:web:w3c-ccg.github.io              → https://w3c-ccg.github.io/.well-known/did.json
did:web:w3c-ccg.github.io:user:alice   → https://w3c-ccg.github.io/user/alice/did.json
did:web:example.com%3A3000:user:alice  → https://example.com:3000/user/alice/did.json
```

did:web의 신뢰는 도메인 소유와 HTTPS 인증서 검증, 서버 운영에 달려 있다. 서버를 장악한 사람은 문서를 바꿀 수 있고, 과거 버전을 증명할 수단도 기본으로는 없다. 정적 사이트에 파일 하나만 올려도 운영할 수 있다는 점이 장점이고, 그 장점이 곧 한계다.

## VC Data Model 2.0

VC는 발급자가 주체에 대해 한 주장(claim)을 담고, 위조를 알아챌 수 있게 보호한 데이터다. 세 역할이 있다.

```mermaid
flowchart LR
    I["발급자 Issuer<br/>VC에 서명"] -->|"VC 발급"| H["보유자 Holder<br/>지갑에 보관"]
    H -->|"VP 제시"| V["검증자 Verifier<br/>정책으로 판단"]
    V -.->|"DID 해석<br/>발급자 공개 키"| I
    V -.->|"상태 목록 조회"| S["상태 목록<br/>발급자가 게시"]
```

- **VC** 발급자가 서명한 주장 묶음. 보유자가 받아 보관한다
- **VP(Verifiable Presentation)** 보유자가 하나 이상의 VC를 골라 감싸고 자기 키로 서명한 제시물. 검증자가 준 nonce를 넣어 재사용을 막는다
{: .card-grid}

2.0의 기본 컨텍스트는 `https://www.w3.org/ns/credentials/v2`이고 `@context`의 첫 항목이어야 한다. `type`과 `issuer`는 필수다. 유효 기간은 `validFrom`·`validUntil`로 나타낸다. 1.1 예시에 쓰던 `issuanceDate`나 `https://www.w3.org/2018/credentials/v1` 컨텍스트를 그대로 옮기면 2.0 문서와 필드가 어긋난다.

### 증명을 붙이는 두 방식

VC 자체는 그냥 JSON이다. 위조를 막으려면 증명을 붙여야 하고, VC 2.0은 두 계열을 소개한다.

| 항목 | 내장 증명 (Data Integrity) | 감싸는 증명 (VC-JOSE-COSE) |
| --- | --- | --- |
| 모양 | VC JSON 안에 `proof` 객체 | VC JSON 전체가 JWT·COSE의 페이로드 |
| 대표 방식 | `DataIntegrityProof` + `eddsa-rdfc-2022`, `eddsa-jcs-2022` | `vc+jwt`, `vc+cose`, `vc+sd-jwt` |
| 서명 대상 | 정규화한 문서의 해시 | 인코딩한 헤더와 페이로드 바이트 |
| 정규화 | RDF 정규화 또는 JCS(RFC 8785) | 필요 없음. 받은 바이트를 그대로 검증 |
| 키 지정 | `proof.verificationMethod` | 헤더의 `kid` |
{: .compare}

`eddsa-rdfc-2022`는 문서를 RDF 데이터셋 정규화 알고리즘으로 바꾼 뒤 SHA-256으로 해시하고 Ed25519로 서명한다. `eddsa-jcs-2022`는 정규화만 JSON 방식(JCS)으로 한다. ECDSA·BBS용 cryptosuite 명세도 따로 있다. 증명의 `proofPurpose`에는 `assertionMethod` 같은 목적을 적어, 다른 용도의 증명으로 재사용되는 것을 막는다.

VC-JOSE-COSE에서는 VC JSON이 그대로 JWS 페이로드가 된다. `vc`나 `vp`라는 JWT 클레임 안에 넣지 않으며, 이 두 클레임 이름은 쓰면 안 된다. 헤더의 `typ`는 `vc+jwt`, VP는 `vp+jwt`를 권장한다. JWT의 `iat`·`exp`는 서명의 발급·만료 시각이라 VC의 `validFrom`·`validUntil`과 뜻이 다르다. VP 안에 JWT로 된 VC를 넣을 때는 `EnvelopedVerifiableCredential` 타입과 `data:application/vc+jwt,...` URL을 쓴다. 이 글의 예제는 이 감싸는 방식을 직접 구현한다. 정규화 구현이 필요 없어 원리를 보기 쉽기 때문이다.

### 선택적 공개: SD-JWT

나이 확인에는 "19세 이상"만 필요하다. 이름과 주소까지 보낼 이유가 없다. **선택적 공개(Selective Disclosure)**는 발급자가 공개 가능하게 만든 속성 중에서 보유자가 제출할 항목을 고르는 방식이다.

RFC 9901의 SD-JWT에서 발급자는 속성마다 `[무작위 salt, 이름, 값]` 배열을 만들고 base64url로 인코딩한다. 이것이 **Disclosure**다. 발급자는 Disclosure 문자열의 해시를 `_sd` 배열에 넣어 JWT에 서명한다. 보유자는 서명된 JWT 뒤에 공개할 Disclosure만 `~`로 이어 붙여 보낸다.

```text
<발급자 서명 JWT>~<Disclosure 1>~<Disclosure 3>~<KB-JWT>
```

1. **Disclosure 생성** 속성마다 `[salt, 이름, 값]`을 base64url로 인코딩한다
2. **발급** Disclosure 해시를 `_sd`에 담아 서명하고, JWT와 모든 Disclosure를 보유자에게 준다
3. **제시** 보유자는 공개할 Disclosure만 붙이고, 마지막에 KB-JWT를 붙인다
4. **발급자 서명이 맞나?**
   - 아니오: 거부
   - 예: 다음 단계로
5. **받은 Disclosure의 해시가 `_sd`에 있나?**
   - 아니오: 거부
   - 예: 그 속성은 발급자가 서명한 값이다
6. **KB-JWT의 nonce·aud·sd_hash가 맞나?**
   - 아니오: 거부
   - 예: 지금 이 검증자에게 보유자 키로 제시한 것이 확인된다
{: .logic-flow data-title="SD-JWT 선택적 공개와 키 바인딩"}

**KB-JWT(Key Binding JWT)**는 `typ`가 `kb+jwt`이고 `iat`, `aud`, `nonce`, `sd_hash`를 담는다. `sd_hash`는 앞쪽 SD-JWT 부분 전체의 해시라서, 제시한 뒤 공개 항목을 빼거나 더하면 KB-JWT가 맞지 않는다. 숨긴 속성은 salt가 전달되지 않으므로, 값의 후보가 적은 참·거짓이나 나이도 해시만으로 추측하기 어렵다.

자격 증명 형식으로서의 **SD-JWT VC**는 IETF OAuth WG의 draft-ietf-oauth-sd-jwt-vc다. 2026년 12월 17일 확인 시 draft-28이 RFC 편집 대기열(RFC Ed Queue)에 있었다. 미디어 타입은 `application/dc+sd-jwt`, `typ`는 `dc+sd-jwt`이고, 자격 증명 종류를 `vct` 클레임으로 나타낸다. W3C의 `vc+sd-jwt`와는 다른 형식이니 섞지 않는다.

발급자가 생년월일만 넣었다면 선택적 공개로 "19세 이상"을 새로 만들 수는 없다. 생년월일을 통째로 공개하거나, 발급자가 처음부터 나이 조건 속성을 넣어야 한다. 선택적 공개는 발급할 때 설계하는 것이다.

### 폐지: Bitstring Status List

발급한 VC를 취소하려면 검증자가 상태를 확인할 곳이 있어야 한다. Bitstring Status List는 VC마다 비트 하나를 배정한다.

- VC의 `credentialStatus`에 `BitstringStatusListEntry` 타입, `statusPurpose`(`revocation`, `suspension` 등), `statusListIndex`, `statusListCredential`(목록 URL)을 넣는다
- 목록 자체도 발급자가 서명한 VC다. `credentialSubject.encodedList`에 비트열을 GZIP으로 압축하고 multibase base64url로 인코딩해 담는다
- 비트열은 압축 전 최소 16KB, 131,072비트다. 발급자는 인덱스를 무작위로 배정하는 것이 권장된다
- 0번 비트는 가장 왼쪽이다. 읽은 비트가 1이면 그 목적(폐지 등)에 해당한다

## 직접 구현하기: did:key, did:web, VC-JWT

[전체 소스 다운로드](/assets/examples/pki/did.zip)를 풀고 `did` 폴더에서 실행한다. Python 3.13.18과 cryptography 50.0.1에서 2026년 12월 17일 확인했다. 외부 패키지는 Ed25519 서명용 cryptography 하나다. base58, base64url, JWT 조립은 원리를 보이려고 표준 라이브러리로 직접 짰다. 네트워크는 쓰지 않는다. did:web 문서와 상태 목록은 메모리 사전에 넣어 두고 HTTPS 응답 대신 읽는다.

```bash
python3 -m pip install -r requirements.txt
python3 did_vc_demo.py
```

키는 실행할 때마다 새로 만든다. 아래 출력에서 `z6Mk` 뒤의 글자는 실행마다 다르고, 길이와 검증 결과는 같다.

### 1단계: did:key 만들기와 해석

핵심은 헤더 2바이트를 붙이고 base58로 바꾸는 것이다.

```python
ED25519_PUB_HEADER = b"\xed\x01"  # multicodec ed25519-pub(0xed)의 varint 표현

def did_key_from_public(pub: Ed25519PublicKey) -> str:
    multikey = "z" + b58encode(ED25519_PUB_HEADER + raw_pub(pub))
    return "did:key:" + multikey
```

먼저 직접 짠 base58이 맞는지, did:key 명세의 예시 DID를 풀었다가 다시 인코딩해 본다.

```text
== 1. did:key 만들기 ==
명세 예시 디코드: 길이 34 앞 2바이트 ed01
다시 인코드해 같은가: True
새 보유자 DID 앞부분: did:key:z6MknaXY... 길이 56
```

명세 예시도 34바이트에 `ed01`로 시작한다. 새로 만든 DID는 56자다. 해석하면 DID 문서가 나온다. 출력에서는 긴 식별자를 앞 8자만 남겼다.

```text
== 2. did:key 해석 ==
didResolutionMetadata: {}
문서 id가 DID와 같음: True
{
  "@context": [
    "https://www.w3.org/ns/did/v1.1"
  ],
  "id": "did:key:z6MknaXY...",
  "verificationMethod": [
    {
      "id": "did:key:z6MknaXY...#z6MknaXY...",
      "type": "Multikey",
      "controller": "did:key:z6MknaXY...",
      "publicKeyMultibase": "z6MknaXY..."
    }
  ],
  "authentication": [
    "did:key:z6MknaXY...#z6MknaXY..."
  ],
  "assertionMethod": [
    "did:key:z6MknaXY...#z6MknaXY..."
  ],
  "capabilityInvocation": [
    "did:key:z6MknaXY...#z6MknaXY..."
  ],
  "capabilityDelegation": [
    "did:key:z6MknaXY...#z6MknaXY..."
  ]
}
검증 관계: ['authentication', 'assertionMethod', 'capabilityInvocation', 'capabilityDelegation']
did:key:abc -> {'error': 'INVALID_DID'}
did:Key:z6Mk -> {'error': 'INVALID_DID'}
did:example:123 -> {'error': 'METHOD_NOT_SUPPORTED'}
```

검증 방법의 `id`는 DID 뒤에 `#`와 같은 multibase 값을 붙인 것이다. 네 관계가 모두 이 키를 가리킨다. `keyAgreement`는 없다. did:key 명세는 Ed25519 키를 X25519 키로 바꿔 `keyAgreement`에 넣는 것을 옵션으로 두고 있고, 이 예제는 그 옵션을 켜지 않았다. 문서의 `@context`는 did:key 명세의 예시를 따랐다.

- **34바이트** 헤더 2바이트 + Ed25519 공개 키 32바이트
- **56자** 예제가 만든 did:key 전체 길이
- **4개** did:key 문서에 들어간 검증 관계 수
{: .stat-grid}

### 2단계: did:web 발급자

발급자는 `did:web:issuer.example`이고, 키는 Controlled Identifiers의 `JsonWebKey` 형식으로 적었다.

```text
== 3. did:web URL 규칙 ==
did:web:w3c-ccg.github.io
  -> https://w3c-ccg.github.io/.well-known/did.json
did:web:w3c-ccg.github.io:user:alice
  -> https://w3c-ccg.github.io/user/alice/did.json
did:web:example.com%3A3000:user:alice
  -> https://example.com:3000/user/alice/did.json
발급자 문서 위치: https://issuer.example/.well-known/did.json
발급자 해석 결과 키 형식: JsonWebKey
did:web:nobody.example -> {'error': 'NOT_FOUND'}
```

세 변환 결과는 did:web 명세의 예시와 같다. 해석기는 받은 문서의 `id`가 요청한 DID와 같은지도 확인한다. 다른 DID의 문서를 돌려주는 서버를 그대로 믿지 않기 위해서다.

### 3단계: 상태 목록과 VC 발급

발급자는 먼저 비어 있는 상태 목록 VC를 게시한다.

```text
== 4. 상태 목록 VC 발급 ==
encodedList 길이: 69 앞부분: uH4sIA
압축 전 비트 수: 131072 바이트: 16384
```

16,384바이트가 전부 0이라 GZIP으로 69자까지 줄었다. `u`는 base64url multibase 접두이고, `H4sI`는 GZIP 헤더가 base64url로 보인 모양이다. 명세 예시의 값도 `uH4s`로 시작한다.

- **131,072비트** 상태 목록의 최소 길이
- **16,384바이트** 압축 전 크기
- **69자** 모두 0일 때 인코딩한 `encodedList`
{: .stat-grid}

다음은 보유자에게 줄 VC다. 페이로드가 VC JSON 그대로다.

```text
== 5. VC 발급 (vc+jwt) ==
JWT 세 부분 길이: 90 635 86 (서명 64바이트 -> base64url 86 자)
헤더: {'alg': 'EdDSA', 'kid': 'did:web:issuer.example#key-1', 'typ': 'vc+jwt'}
{
  "@context": [
    "https://www.w3.org/ns/credentials/v2"
  ],
  "type": [
    "VerifiableCredential",
    "AgeCredential"
  ],
  "issuer": "did:web:issuer.example",
  "validFrom": "2026-11-17T00:00:00Z",
  "validUntil": "2027-12-17T00:00:00Z",
  "credentialSubject": {
    "id": "did:key:z6MknaXY...",
    "ageOver19": true
  },
  "credentialStatus": {
    "type": "BitstringStatusListEntry",
    "statusPurpose": "revocation",
    "statusListIndex": "94567",
    "statusListCredential": "https://issuer.example/status/1"
  }
}
```

`AgeCredential`과 `ageOver19`는 예제용 이름이다. 실제로 쓰려면 이 용어를 정의한 컨텍스트를 추가해야 한다. 인덱스 94567은 Bitstring Status List 명세 예시의 숫자를 빌렸다. 실제 발급에서는 무작위로 배정한다. 검증 시각은 결과를 고정하려고 2026-12-17T00:00:00Z로 고정했다.

### 4단계: 보유자가 VP를 만든다

보유자는 검증자가 준 nonce와 검증자 식별자(`aud`)를 넣어 VP를 만들고 자기 did:key로 서명한다. VC는 `EnvelopedVerifiableCredential`의 `data:` URL로 들어간다.

```python
vp = {
    "@context": ["https://www.w3.org/ns/credentials/v2"],
    "type": ["VerifiablePresentation"], "holder": did,
    "verifiableCredential": [{
        "@context": ["https://www.w3.org/ns/credentials/v2"],
        "type": "EnvelopedVerifiableCredential",
        "id": "data:application/vc+jwt," + vc_token,
    }],
    "nonce": nonce, "aud": aud,
}
```

nonce와 aud를 VP JWT의 최상위 클레임으로 둔 것은 이 예제의 선택이다. 실제로는 제시 형식과 프로토콜이 위치를 정한다. 예를 들어 SD-JWT는 KB-JWT 안에 둔다.

```text
== 6. 보유자가 VP를 만든다 (vp+jwt) ==
nonce 길이: 22 VP JWT 길이: 1859
```

{% include viz/bars.html title="예제가 만든 토큰 길이" data="VC 헤더:90|VC 서명:86|VC 페이로드:635|VP 전체:1859" unit="자" note="Python 3.13.18, cryptography 50.0.1. base64url 문자 수" %}

VP는 VC JWT 전체를 다시 base64url로 감싸므로 길이가 크게 늘어난다. QR 코드처럼 용량이 작은 전송로에서는 이 크기가 문제가 될 수 있다.

### 5단계: 검증자가 확인하는 순서

검증 함수는 아래 순서로 확인한다. 하나라도 실패하면 바로 거부한다.

1. **VP 서명이 보유자 DID의 `authentication` 키로 맞나?** `kid`를 역참조해 키를 찾는다
   - 아니오: 거부
   - 예: 다음 단계로
2. **aud가 나인가? nonce가 내가 준 것이고 처음 쓰였나?**
   - 아니오: 거부
   - 예: nonce를 사용 처리하고 다음 단계로
3. **VC 서명이 발급자 DID의 `assertionMethod` 키로 맞나? 서명 키의 DID가 `issuer`와 같나?**
   - 아니오: 거부
   - 예: 다음 단계로
4. **VP의 `holder`가 VC의 `credentialSubject.id`와 같나?**
   - 아니오: 거부
   - 예: 다음 단계로
5. **지금이 `validFrom` 이후, `validUntil` 이전인가?**
   - 아니오: 거부
   - 예: 다음 단계로
6. **상태 목록 VC의 서명과 발급자가 맞고, 해당 비트가 0인가?**
   - 아니오: 거부
   - 예: 통과. 이제 발급자 신뢰 정책을 적용한다
{: .logic-flow data-title="검증자가 VP를 검증하는 순서"}

```text
== 7. 검증 성공 ==
통과. ageOver19 = True
```

3단계의 "서명 키의 DID와 issuer가 같은가"는 빠뜨리기 쉽다. 서명만 확인하면 누구나 자기 did:key로 서명하고 `issuer`에는 남의 DID를 적을 수 있다. 아래 실패 사례의 발급자 사칭이 그 경우다.

## 검증이 실패해야 하는 경우

같은 검증 함수에 하나씩 어긋난 입력을 넣었다.

```text
== 8. 실패 사례 ==
재전송한 VP: 거부 - 이미 쓴 nonce (재전송)
VC 클레임 변조: 거부 - 서명 불일치
다른 키로 서명: 거부 - 서명 불일치
자기 DID 키로 발급자 사칭: 거부 - 서명 키의 DID와 issuer가 다름
남의 VC 제시: 거부 - holder와 credentialSubject.id 불일치
aud가 다른 VP: 거부 - aud 불일치
모르는 nonce: 거부 - 발급한 적 없는 nonce
만료된 VC: 거부 - 유효 기간 만료(validUntil)
폐지 후 94567번 비트: 1 / 94566번 비트: 0
폐지된 VC: 거부 - 상태 목록에서 revocation 비트가 1
상태 목록 바꿔치기: 거부 - 서명 불일치
```

| 공격·사고 | 만든 방법 | 막은 검사 |
| --- | --- | --- |
| VP 재전송 | 성공한 VP를 그대로 다시 보냄 | 사용한 nonce 기록 |
| 클레임 변조 | 페이로드에 `name`을 추가하고 서명은 그대로 둠 | 발급자 서명 |
| 다른 키 | 공격자 키로 서명하고 `kid`는 발급자 것으로 적음 | 발급자 문서의 공개 키로 서명 확인 |
| 발급자 사칭 | 공격자 did:key로 정상 서명, `issuer`만 발급자 DID | `kid`의 DID와 `issuer` 비교 |
| 남의 VC 제시 | 다른 사람이 자기 키로 VP를 만들어 같은 VC를 넣음 | `holder`와 `credentialSubject.id` 비교 |
| 다른 검증자용 VP | `aud`를 다른 사이트로 둠 | aud 확인 |
| 지어낸 nonce | 검증자가 준 적 없는 값 | 발급한 nonce 목록 |
| 만료 | `validUntil`을 1초 전으로 | 유효 기간 |
| 폐지 | 발급자가 94567번 비트를 1로 | 상태 목록 비트 |
| 목록 바꿔치기 | 서명된 목록의 비트열만 0으로 교체 | 상태 목록 VC의 서명 |
{: .compare}

폐지 실험에서 94567번 비트만 1이 되고 바로 옆 94566번은 0으로 남았다. 바이트 안의 비트 순서를 거꾸로 읽으면 엉뚱한 VC가 폐지된 것처럼 보인다. 명세는 0번을 가장 왼쪽 비트로 정한다.

## 모바일 지갑과 연결하기

실제 서비스에서 VC는 휴대폰 지갑 앱에 저장되고, 발급과 제시는 표준 프로토콜로 오간다.

```mermaid
sequenceDiagram
    participant W as 지갑 앱
    participant I as 발급자
    participant V as 검증자
    I->>W: Credential Offer (링크·QR)
    W->>I: 토큰 요청 (인가 코드 또는 사전 인가 코드)
    W->>I: Credential 요청 + 보유자 키 증명 (aud, c_nonce)
    I-->>W: 자격 증명
    V->>W: 인가 요청 (dcql_query, nonce, client_id)
    W-->>V: vp_token
    V->>V: 서명·nonce·상태 검증
```

**OpenID4VCI 1.0**(2025년 9월 16일 Final)은 발급 프로토콜이다. 발급자는 링크나 QR 코드로 Credential Offer를 보낸다. 지갑은 사용자 인증을 거치는 인가 코드 흐름이나, 발급자가 미리 준비한 사전 인가 코드 흐름으로 액세스 토큰을 받는다. 사전 인가 코드는 가진 사람 누구나 쓸 수 있으므로 명세는 별도 채널로 받는 거래 코드(`tx_code`) 같은 보호를 두라고 한다. Credential 엔드포인트에 요청할 때 지갑은 보유자 키로 서명한 증명을 보내며, 여기에는 발급자 식별자(`aud`)와 발급자가 준 `c_nonce`가 들어간다. 위 예제의 VP nonce와 같은 역할이다.

**OpenID4VP 1.0**(2025년 7월 9일 Final)은 제시 프로토콜이다. 검증자는 `client_id`, `response_type=vp_token`, `nonce`, 그리고 원하는 자격 증명을 기술하는 `dcql_query`를 보낸다. 지갑은 `vp_token`으로 응답한다. nonce는 제시물을 이 거래에 묶어 재전송을 막는다. 형식은 W3C VC, ISO mdoc, IETF SD-JWT VC를 모두 지원하고, 부록에서 W3C Digital Credentials API를 통한 사용을 정의한다.

**ISO/IEC 18013-5**는 모바일 운전면허(mDL)의 국제 표준이다. ISO 페이지에 따르면 2021년 9월 제1판이 발행됐고, mDL과 리더 사이, 리더와 발급 기관 인프라 사이의 인터페이스를 정한다. 다른 발급자나 해외 검증자도 데이터를 기계로 받아 보유자와 연결하고, 출처와 무결성을 검증할 수 있게 하는 것이 목적이다. 보유자 동의를 받는 방법과 데이터·개인 키 저장 요구 사항은 범위에서 빠져 있다. 제2판은 DIS(국제 표준안) 단계로 개발 중이다. mDL은 W3C DID·VC와 다른 데이터 형식(mdoc)을 쓰지만, 발급자 서명·보유자 보관·필요한 항목만 제시한다는 구조는 같다.

## X.509 인증서와 비교

| 항목 | X.509 인증서 | DID + VC |
| --- | --- | --- |
| 키를 찾는 법 | 인증서에 공개 키가 들어 있음 | DID 해석 후 검증 방법을 역참조 |
| 신뢰 근거 | 신뢰 앵커까지의 인증 경로 | 서명 검증 + 검증자의 발급자 정책 |
| 생성·갱신 | CA가 발급·재발급 | method 규칙에 따라 controller가 수행 |
| 폐지 | CRL, OCSP | VC는 상태 목록. DID 비활성화는 별도 |
| 일부 속성만 제시 | 서명이 TBSCertificate 전체를 보호해 불가 | SD-JWT 같은 방식을 발급 때 선택해야 가능 |
| 주요 용도 | TLS 서버 인증, 전자서명 | 사람·조직의 속성 증명 |
{: .compare}

DID가 TLS 인증서를 대체하는 것은 아니다. did:web부터가 HTTPS 인증서 검증에 기대고 있다. 웹 로그인용 공개 키 인증은 [패스키](/pki/passkey/)가 다루는 영역이고, DID·VC는 "누가 이 속성을 보증했나"를 들고 다니는 데 맞는 도구다.

## 운영에서 결정할 것

- **키 복구** did:key는 복구 수단이 없다. 키를 잃으면 DID를 잃는다. 오래 쓸 식별자라면 method가 controller 변경, 복수 키, 복구 키를 지원하는지 먼저 확인한다
- **method 선택이 신뢰 모델을 정한다** did:web는 도메인과 서버 운영을, 원장 기반 method는 원장의 가용성과 확정성을 믿는 것이다
- **폐지 설계** 상태 목록 URL을 검증자가 반드시 조회하도록 정하고, 조회 실패 시 거부할지 허용할지도 정책으로 정한다
- **상호 운용성** method, 증명 방식, 서명 알고리즘, 전송 프로토콜의 조합이 많다. 연동 상대가 지원하는 조합을 먼저 맞춘다
{: .card-grid}

## 흔한 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| VC 서명만 확인하고 `issuer`와 서명 키의 DID를 비교하지 않는다 | 누구나 자기 키로 서명하고 `issuer`에 남의 DID를 적을 수 있다 | `kid`의 DID가 `issuer`와 같은지 확인한다 |
| 키가 DID 문서에 있기만 하면 허용한다 | `keyAgreement`용 키로 VC를 서명해도 통과한다 | VC 서명 키는 `assertionMethod`에 있는지 본다 |
| VP에 nonce를 넣지 않거나 재사용을 기록하지 않는다 | 가로챈 VP를 다시 보내면 통과한다 | 검증자가 nonce를 발급하고 한 번만 받는다 |
| `holder`와 `credentialSubject.id`를 비교하지 않는다 | 남의 VC를 자기 키로 감싸 제시할 수 있다 | 제시 권한 정책을 정하고 확인한다 |
| VC 1.1 예시를 2.0 문서에 섞는다 | 컨텍스트와 유효 기간 필드가 어긋난다 | 2.0 컨텍스트와 `validFrom`·`validUntil`을 쓴다 |
| JWT `exp`를 VC 만료로 착각한다 | VC-JOSE-COSE에서 `exp`는 서명의 만료다 | VC 유효 기간은 `validUntil`로 표현한다 |
| 상태 목록의 비트열만 읽고 목록 VC의 서명을 확인하지 않는다 | 중간에서 목록을 바꿔치기하면 폐지가 숨겨진다 | 목록 VC의 서명과 발급자, `statusPurpose`를 먼저 검증한다 |
| DID 해석 오류와 비활성화를 같은 것으로 처리한다 | 일시 오류로 정상 DID를 거부하거나, 비활성화를 놓친다 | `error`와 `deactivated`를 따로 처리한다 |
| did:key를 장기 발급자 식별자로 쓴다 | 키 교체·폐기 수단이 없다 | 발급자는 갱신이 되는 method를 쓴다 |
{: .compare}

## 정리

- DID는 식별자에서 검증 방법을 찾는 규칙이고, VC는 발급자가 서명한 주장이다. 발급자를 믿을지는 검증자의 정책이다.
- DID Core 1.0은 2022년 권고안이고, v1.1과 DID Resolution은 2026년 12월 현재 후보 권고안 초안이다. VC 2.0 계열은 2025년 권고안이다.
- did:key는 `0xed01` + 공개 키를 base58btc로 바꾼 값이라 네트워크 없이 해석되지만 갱신이 없다. did:web는 콜론을 슬래시로 바꾼 URL의 `did.json`을 HTTPS로 받는다.
- 검증자는 서명뿐 아니라 검증 관계, `issuer`와 서명 키의 일치, holder, 유효 기간, nonce·aud, 서명된 상태 목록을 모두 확인해야 한다. 예제에서 각 검사는 서로 다른 공격을 막았다.
- 지갑 연동은 OpenID4VCI·OpenID4VP가, 모바일 운전면허는 ISO/IEC 18013-5가 맡는다. 선택적 공개는 SD-JWT처럼 발급 때 고른 방식이 지원해야 한다.
{: .summary}

## 참고

- [W3C Decentralized Identifiers (DIDs) v1.0](https://www.w3.org/TR/did-core/)
- [W3C Decentralized Identifiers (DIDs) v1.1, 최신 초안](https://www.w3.org/TR/did/upcoming)
- [W3C DID Resolution v1](https://www.w3.org/TR/did-resolution/)
- [W3C Controlled Identifiers v1.0](https://www.w3.org/TR/cid-1.0/)
- [The did:key Method v0.9 (W3C CCG)](https://w3c-ccg.github.io/did-key-spec)
- [did:web Method Specification (W3C CCG)](https://w3c-ccg.github.io/did-method-web/)
- [Peer DID Method Specification (DIF)](https://identity.foundation/peer-did-method-spec/)
- [W3C Verifiable Credentials Data Model v2.0](https://www.w3.org/TR/vc-data-model-2.0/)
- [W3C Verifiable Credential Data Integrity 1.0](https://www.w3.org/TR/vc-data-integrity/)
- [W3C Data Integrity EdDSA Cryptosuites v1.0](https://www.w3.org/TR/vc-di-eddsa/)
- [W3C Securing Verifiable Credentials using JOSE and COSE](https://www.w3.org/TR/vc-jose-cose/)
- [W3C Bitstring Status List v1.0](https://www.w3.org/TR/vc-bitstring-status-list/)
- [RFC 9901: Selective Disclosure for JSON Web Tokens](https://www.rfc-editor.org/rfc/rfc9901.html)
- [draft-ietf-oauth-sd-jwt-vc (IETF Datatracker)](https://datatracker.ietf.org/doc/draft-ietf-oauth-sd-jwt-vc/)
- [OpenID for Verifiable Credential Issuance 1.0](https://openid.net/specs/openid-4-verifiable-credential-issuance-1_0.html)
- [OpenID for Verifiable Presentations 1.0](https://openid.net/specs/openid-4-verifiable-presentations-1_0.html)
- [ISO/IEC 18013-5:2021 (ISO)](https://www.iso.org/standard/69084.html)
- [ISO/IEC DIS 18013-5 제2판 (ISO)](https://www.iso.org/standard/91081.html)
