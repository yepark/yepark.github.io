---
title: "DID: 탈중앙 신원 증명"
description: "W3C DID 표준의 구조와 DID Document, Verifiable Credential의 발급·검증 흐름, PKI 인증서와의 차이를 설명합니다."
parent: "보안"
study_group: identity
nav_order: 23
permalink: /pki/did/
last_modified_at: 2026-12-15
seo:
  type: BlogPosting
date: 2026-11-25
first_written: 2026-11-25
last_modified_date: 2026-12-15
tags: [PKI, DID, SSI, Verifiable-Credential, W3C, 블록체인]
---

# DID: 탈중앙 신원 증명
{: .no_toc }

{% include article-toc.md %}

인증서는 "이 공개 키는 github.com의 것이다"라고 CA(인증 기관)가 보증하는 구조다. 신뢰가 CA에 집중된다. CA가 실수하거나 침해를 당하면 그 CA를 신뢰하는 모든 연결이 위험해진다.

**DID(Decentralized Identifier, 탈중앙 식별자)**는 식별자와 그 검증 방법을 연결하는 데이터 모델을 정의한다. 2022년 W3C 권고안으로 공개됐다. 이 글은 DID를 해석해 검증 방법을 찾는 일과 VC로 속성을 증명하는 일이 어떻게 다른 역할을 맡는지 설명한다.

## 키 식별과 속성 증명의 역할을 나눈다

X.509 인증서는 공개 키와 주체 정보를 발급자의 서명으로 연결하며, TLS뿐 아니라 개인·조직의 전자서명에도 사용된다. DID와 VC를 읽을 때는 공개 키를 찾는 절차, 발급자가 서명한 속성, 보유자가 그 속성을 제시하는 방식을 나눠야 한다.

| 검토할 조건 | 구분할 내용 |
| --- | --- |
| 발급자 신뢰 | 인증서나 VC의 서명을 확인하는 일과 그 발급자를 신뢰하는 업무 정책은 별도다 |
| 키 관리 | X.509에서도 가입자가 키를 직접 보관할 수 있다. DID에서도 controller와 키 수탁 정책을 확인해야 한다 |
| 사용 이력 노출 | 상태 조회 등 네트워크 요청에서 무엇이 드러나는지는 채택한 프로토콜과 운영 방식에 달려 있다 |
| 선택적 공개 | X.509 서명은 TBSCertificate 전체를 보호한다. 일부 속성만 공개하면서 검증하려면 그 목적을 지원하는 별도의 증명 방식이 필요하다 |

DID는 식별자와 검증 방법을 연결하는 공통 모델을 제공한다. 생성·등록·갱신의 권한과 신뢰 기반은 DID method에 따라 달라진다. 선택적 공개는 DID 자체가 아니라 VC에 사용하는 증명 방식에서 설계해야 한다.

## DID의 구조

DID는 세 부분으로 이루어진 문자열이다.

```text
did:method:method-specific-id

예시:
did:web:yepark.github.io
did:key:z6MkhaXgBZDvotDkL5257faiztiGiC2QtKLGpbnnEGta2doK
did:ion:EiAnKD8-jfdd0MDcZUjAbRgaThBrMxPTFOxcnfJhI7Idrw
```

- `did` — 고정 접두사
- `method` — DID를 어디에 어떻게 등록하고 조회하는지 정의하는 방식 이름
- `method-specific-id` — 해당 method 안에서 유일한 식별자

`method`마다 등록 저장소와 조회 방법이 다르다. 블록체인을 쓰는 방식도 있고, 웹 서버를 쓰는 방식도 있다.

### 주요 DID Method

| Method | 저장소 | 특징 |
| --- | --- | --- |
| `did:web` | 웹 서버 | 도메인에 JSON 파일 배포. 가장 단순 |
| `did:key` | 없음 | 공개 키 자체가 DID. 등록 불필요 |
| `did:ion` | Bitcoin 블록체인 | Microsoft가 개발에 참여. 오프라인 생성 가능. Microsoft Entra Verified ID에서는 선택 항목에서 빠졌다 |
| `did:ethr` | Ethereum | 스마트 컨트랙트로 관리 |
| `did:peer` | 없음 | 두 주체 사이에서만 유효한 P2P DID |
{: .compare}

## DID Document

DID를 조회하면 **DID Document**를 받는다. 이 문서에는 DID 주체의 공개 키, 인증 방법, 서비스 엔드포인트 등이 담겨 있다.

```json
{
  "@context": ["https://www.w3.org/ns/did/v1"],
  "id": "did:web:yepark.github.io",
  "verificationMethod": [
    {
      "id": "did:web:yepark.github.io#key-1",
      "type": "JsonWebKey2020",
      "controller": "did:web:yepark.github.io",
      "publicKeyJwk": {
        "kty": "EC",
        "crv": "P-256",
        "x": "...",
        "y": "..."
      }
    }
  ],
  "authentication": [
    "did:web:yepark.github.io#key-1"
  ],
  "service": [
    {
      "id": "did:web:yepark.github.io#credential-service",
      "type": "CredentialService",
      "serviceEndpoint": "https://yepark.github.io/credentials"
    }
  ]
}
```

`verificationMethod`는 공개 키 등 검증 방법을 정의한다. 각 방법의 `controller`는 DID 주체와 다를 수 있으므로 모두 주체가 직접 소유한 키라고 해석하지 않는다. `authentication`은 DID 주체의 인증에 허용한 검증 방법과의 관계를 나타낸다. 검증자는 인증에 사용한 방법이 이 관계에 포함되어 있는지 확인한다.

DID Document의 등록·갱신·조회 규칙은 method마다 다르다. 문서 자체에 X.509 CA의 서명이 필수인 것은 아니지만, `did:web`의 조회는 HTTPS 인증서 검증과 도메인·서버 관리의 신뢰에 의존한다. DID를 사용했다는 이유로 기존 웹의 신뢰 조건이 모두 사라지는 것은 아니다.

## did:web 직접 만들어 보기

`did:web`은 웹 서버에 JSON 파일을 올리는 방식이다. GitHub Pages를 쓴다면 별도 인프라 없이 DID를 운영할 수 있다.

`https://yepark.github.io/.well-known/did.json` 경로에 DID Document를 배포하면 DID는 `did:web:yepark.github.io`가 된다.

```bash
# EC 키 쌍 생성 (P-256)
openssl ecparam -name prime256v1 -genkey -noout -out private.pem
openssl ec -in private.pem -pubout -out public.pem

# 공개 키의 곡선과 좌표를 텍스트로 확인
openssl ec -in public.pem -pubin -text -noout
```

마지막 명령의 출력은 JWK JSON이 아니다. 위 DID Document의 `publicKeyJwk`에 넣으려면 키의 곡선·좌표를 JWK 규칙으로 변환해야 한다. 이 절은 키 생성과 파일 경로를 설명하며, JWK 변환·파일 배포·DID resolution의 전체 실행을 검증한 예제는 아니다.

완성한 DID Document를 `.well-known/did.json`으로 배포하면 resolver는 method의 HTTPS 조회 규칙에 따라 가져온다. 가져온 문서의 식별자와 사용할 검증 방법의 관계도 확인해야 한다.

{: .note }
`did:web`의 신뢰는 도메인·HTTPS와 서버 운영에 의존한다. 변경 이력이나 과거 키 검증이 필요하면 선택한 method의 갱신·해석·버전 조회 규칙과 운영 정책을 확인한다. 블록체인을 사용한다는 설명만으로 과거 문서 조회나 필요한 확정성이 보장되지는 않는다.

## Verifiable Credential

DID가 "나는 did:web:yepark.github.io다"를 증명하는 수단이라면, **VC(Verifiable Credential)**는 그 주체에 대한 속성을 제3자가 발급하는 증명서다.

현실 세계로 비유하면 이렇다.
- **DID** = 주민등록번호 (고유 식별자)
- **VC** = 운전면허증, 학위증, 재직증명서 (속성을 담은 증명서)
- **VP(Verifiable Presentation)** = 지갑에서 꺼내 보여 주는 행위

### VC의 구조

아래는 W3C VC Data Model 1.1의 필드 예이며, 발급자와 주체를 DID로 식별하는 경우다. VC가 모든 구성에서 DID를 필수로 요구하는 것은 아니다. `jws`는 설명용으로 줄였다.

```json
{
  "@context": ["https://www.w3.org/2018/credentials/v1"],
  "type": ["VerifiableCredential", "UniversityDegreeCredential"],
  "issuer": "did:web:university.example",
  "issuanceDate": "2026-06-01T00:00:00Z",
  "credentialSubject": {
    "id": "did:web:yepark.github.io",
    "degree": {
      "type": "BachelorDegree",
      "name": "컴퓨터공학"
    }
  },
  "proof": {
    "type": "JsonWebSignature2020",
    "created": "2026-06-01T00:00:00Z",
    "verificationMethod": "did:web:university.example#key-1",
    "jws": "eyJhbGciOiJFUzI1NiJ9..."
  }
}
```

- `issuer` — 발급자의 DID
- `credentialSubject.id` — 이 VC가 설명하는 주체의 DID
- `proof` — 발급자가 개인 키로 서명한 증명. 발급자의 DID Document에서 공개 키를 가져와 검증한다

## 발급·보관·검증 흐름

세 역할이 등장한다.

- **Issuer (발급자)**: 대학, 병원, 정부 기관 등. VC를 발급하고 서명한다.
- **Holder (보유자)**: 개인. VC를 받아 디지털 지갑에 보관하고 필요할 때 제출한다.
- **Verifier (검증자)**: 서비스, 기업 등. 제출된 VC를 검증한다.

```text
[발급 단계]
Holder → Issuer: "학위 VC 발급 요청"
Issuer: VC 생성 + 개인 키로 서명
Issuer → Holder: 서명된 VC 전달
Holder: 디지털 지갑에 저장

[검증 단계]
Verifier → Holder: "학위 증명을 제출하세요"
Holder: 지갑에서 VC 선택 → VP(Verifiable Presentation) 생성 + 서명
Holder → Verifier: VP 제출

Verifier:
  1. VP의 Holder 서명 검증 (Holder의 DID Document에서 공개 키 조회)
  2. VC의 Issuer 서명 검증 (Issuer의 DID Document에서 공개 키 조회)
  3. 발급일, 만료일, 폐기 여부 확인
  4. 제출한 사람이 이 VC를 제시할 권한이 있는지 확인
```

이 흐름은 Holder가 본인의 학위 증명서를 직접 제출하는 예다. 누가 누구를 대신해 제시할 수 있는지는 서비스의 정책이 정한다. 검증자는 서명 외에 발급자를 신뢰할 수 있는지, 필요한 경우 폐지 상태를 확인한다. DID Document 조회만으로는 폐지 여부를 알 수 없다.

검증자가 VP를 받은 뒤 확인하는 순서는 이렇다.

1. **VP 수신** Holder가 지갑에서 VC를 골라 VP를 만들고 서명해 제출한다
2. **VP의 Holder 서명이 맞나?** Holder의 DID Document에서 공개 키를 조회해 검증한다
   - 성공: 다음 단계로
3. **VC의 Issuer 서명이 맞나?** Issuer의 DID Document에서 공개 키를 조회해 검증한다
   - 성공: 다음 단계로
4. **기간과 상태** 발급일, 만료일, 폐기 여부를 확인한다. DID Document 조회만으로는 폐지 여부를 알 수 없다
5. **제출한 사람이 이 VC를 제시할 권한이 있나?** 누가 누구를 대신해 제시할 수 있는지는 서비스 정책이 정한다
6. **발급자 신뢰** 서명 외에 발급자를 신뢰할 수 있는지 확인한다
{: .logic-flow data-title="Verifier가 VP를 검증하는 흐름"}

## 선택적 공개

나이 확인이 필요한 서비스에는 운전면허 VC 전체 대신 필요한 속성만 보낼 수 있다. **선택적 공개(Selective Disclosure)**는 발급자가 공개할 수 있게 만든 속성 중에서 제출할 항목을 고르는 방식이다. 예를 들어 발급자가 `age_over_19: true`라는 속성에 서명했다면 그 값만 공개할 수 있다.

**SD-JWT(Selective Disclosure for JSON Web Tokens)**에서 발급자는 JSON 객체의 속성 하나마다 `[무작위 salt, 이름, 값]` 배열을 만든다. 이 배열의 UTF-8 바이트를 Base64url로 인코딩한 공개 자료를 **Disclosure**라고 한다. 발급자는 Disclosure를 해시한 값을 JWT에 담아 서명하고, 서명된 토큰과 각 Disclosure를 보유자에게 전달한다.

보유자는 서명된 토큰과 공개할 속성의 Disclosure만 검증자에게 보낸다. 검증자는 서명을 확인하고, 받은 Disclosure의 해시가 서명된 목록에 포함되는지 확인한다. 감춘 속성의 salt는 보내지 않는다. 속성별로 독립적인 무작위 salt가 있어야 후보가 적은 나이나 참·거짓 값도 추측하기 어렵다.

1. **Disclosure 생성** 발급자가 속성마다 `[무작위 salt, 이름, 값]` 배열을 만들고 Base64url로 인코딩한다
2. **발급** Disclosure의 해시를 JWT에 담아 서명하고, 토큰과 각 Disclosure를 보유자에게 전달한다
3. **제출** 보유자는 서명된 토큰과 공개할 속성의 Disclosure만 보낸다
4. **서명이 맞나?** 검증자가 토큰의 서명을 확인한다
5. **받은 Disclosure의 해시가 서명된 목록에 있나?**
   - 있다: 공개한 속성이 발급자가 서명한 값으로 확인된다
6. **결과** 감춘 속성은 salt가 없어 추측하기 어렵다
{: .logic-flow data-title="SD-JWT 선택적 공개 흐름"}

발급자가 정확한 생년월일만 넣었다면 SD-JWT의 선택적 공개만으로 나이 조건을 새로 증명할 수는 없다. 이 경우 발급자가 나이 조건 자체를 속성으로 넣거나, 별도로 조건을 증명할 수 있는 방식이 필요하다.

## PKI 인증서와의 비교

| 항목 | X.509 인증서 | DID + VC |
| --- | --- | --- |
| 신뢰 근거 | 신뢰 경로·용도와 업무 정책 | 서명 검증과 발급자를 신뢰하는 업무 정책 |
| 생성·등록 | CA가 인증서 발급 | DID controller가 method의 생성·등록 규칙에 따라 수행 |
| 폐기 | CRL / OCSP 등 프로파일의 상태 확인 | 채택한 VC 형식의 상태 확인. DID 비활성화와 VC 폐기는 별도 |
| 선택적 공개 | 인증서의 일부 필드만 제시하는 표준 기능은 없음 | SD-JWT 등 선택적 공개를 지원하는 증명 방식 필요 |
| 주요 용도 | TLS와 전자서명의 키·주체 연결 | 식별자 해석과 디지털 속성 증명 |
| 표준 | IETF RFC 5280 | W3C DID Core, VC Data Model |
{: .compare}

TLS 인증서를 DID로 대체하는 것이 아니다. 서버 인증은 여전히 X.509가 적합하다. DID와 VC는 사람·조직·기기의 속성 증명에 맞는 도구다.

## 실제 적용 사례

**모바일 운전면허증 (mDL)**  
ISO/IEC 18013-5 표준 기반. 엄밀히는 W3C DID·VC와 다른 표준이지만, 발급자가 서명한 신원 정보를 사용자가 보관하고 필요한 항목만 보여 준다는 목표는 같다. Apple Wallet과 Google Wallet에서 운전면허증을 디지털로 저장하고 공항·주류 구매 현장에서 제시할 수 있다. 필요한 정보만 선택 공개한다.

**EU 디지털 신원 지갑 (EUDI Wallet)**  
유럽연합이 추진 중인 범유럽 디지털 신원 체계. 학위, 처방전, 여권 등을 VC 형태로 하나의 지갑에 보관한다.

**Microsoft Entra Verified ID**  
기업 환경에서 사원증·자격증을 VC로 발급하고 파트너사가 검증하는 B2B 신원 시스템. `did:web` 방식으로 운영된다.

## 구현 시 주의할 점

**키 복구 정책은 method와 운영 설계에 달려 있다.**

인증서 재발급과 DID 제어권 복구에는 각각 해당 체계의 규칙이 있다. 복구 권한이나 다른 제어 수단이 없는 상태에서 제어 키를 모두 잃으면 해당 DID를 제어하지 못할 수 있다. 여러 키의 서명을 요구하는 다중 키 제어, 별도의 복구 키, 권한 위임 가운데 어떤 방식을 method가 지원하는지 사전에 확인해야 한다. DID를 사용한다는 이유로 개인 보관이나 복구 불가를 일괄 가정하지 않는다.

**Method 선택이 신뢰 모델을 결정한다.**  
`did:web`은 서버 운영자를 신뢰해야 하고, 블록체인 기반 method는 체인의 가용성에 의존한다. 용도에 맞는 method를 선택한다.

**폐기를 설계한다.**  
VC가 유출됐거나 발급 조건이 바뀌었을 때 폐기할 방법이 있어야 한다. W3C는 상태 목록 표준으로 [Bitstring Status List](https://www.w3.org/TR/vc-bitstring-status-list/)를 정의한다(2025년 5월 권고안). 폐기 엔드포인트를 Verifier가 반드시 확인하도록 명세를 잡는다.

**상호 운용성을 먼저 확인한다.**  
DID method와 VC 형식, 서명 알고리즘의 조합이 많다. 연동할 상대방이 지원하는 조합을 먼저 확인한다. DIF(Decentralized Identity Foundation)의 호환성 테스트 도구를 활용한다.

## 정리

DID는 method의 규칙에 따라 식별자를 해석하고 검증 방법 등을 찾는 구조다. VC 검증에서는 문서에서 키를 찾는 것과 그 발급자의 주장을 받아들일지 결정하는 것을 구분한다. 서명뿐 아니라 허용한 발급자·증명 형식·유효 기간·상태·제시 권한을 서비스 정책에 맞게 검사해야 한다. DID Document 조회만으로 발급자의 권위나 자격 주장의 진실성이 확인되지는 않는다.

선택적 공개는 채택한 증명 방식이 지원해야 하며, DID만 사용한다고 자동으로 생기지 않는다. 이 글의 형식 예시와 실제 서명·상태 검증이 완성된 연동은 다른 범위다.

## 참고

- [W3C VC Data Model 2.0의 신뢰 모델](https://www.w3.org/TR/vc-data-model-2.0/#trust-model)
- [RFC 5280 §4.1.1.3의 인증서 서명 대상](https://www.rfc-editor.org/rfc/rfc5280.html#section-4.1.1.3)
- [W3C DID Core의 검증 방법과 검증 관계](https://www.w3.org/TR/did-core/#verification-methods)
- [did:web method의 HTTPS 조회와 보안 조건](https://w3c-ccg.github.io/did-method-web/)
- [W3C DID Core 1.0](https://www.w3.org/TR/did-core/)
- [W3C Verifiable Credentials Data Model 2.0](https://www.w3.org/TR/vc-data-model-2.0/)
- [RFC 9901, Selective Disclosure for JSON Web Tokens](https://www.rfc-editor.org/rfc/rfc9901.html)
- [W3C Verifiable Credentials Data Model 2.0](https://www.w3.org/TR/vc-data-model-2.0/)
- [DIF: Decentralized Identity Foundation](https://identity.foundation/)
- [Microsoft Entra Verified ID](https://learn.microsoft.com/en-us/azure/active-directory/verifiable-credentials/)
