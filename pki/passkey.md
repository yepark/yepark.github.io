---
title: "패스키: WebAuthn 등록·로그인 검증과 iOS 구현"
description: "패스키가 비밀번호, 보안 키와 어떻게 다른지 정리하고, 등록과 로그인 과정의 clientDataJSON·authenticatorData·서명을 Python 소프트웨어 인증기로 직접 만들어 검증한다. 잘못된 출처, rpId, 재전송, UV, 서명 변조, signCount가 어디서 막히는지 실행 결과로 보고 iOS AuthenticationServices 구현을 정리한다."
parent: "보안"
study_group: login
nav_order: 14.5
permalink: /pki/passkey/
date: 2026-12-17
first_written: 2026-12-17
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
seo:
  type: BlogPosting
tags: [Security, Passkey, WebAuthn, FIDO2, iOS, Python]
---

# 패스키: WebAuthn 등록·로그인 검증과 iOS 구현
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/8641bdb4-8bbc-492a-87d8-59464ae81326/artifact/2e8d9065-80d9-42f9-a28f-1803d9b752ae" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 15분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

비밀번호 로그인은 서버와 사용자가 같은 비밀을 나눠 가진다. 서버는 [Argon2id](/pki/argon2id-password-storage/) 같은 해시로 그 비밀을 지키고, 사용자는 그 비밀을 가짜 사이트에 입력하지 않기를 바랄 뿐이다. 패스키는 이 구조를 바꾼다. 서버는 공개 키만 갖고, 비밀 키는 사용자의 기기 밖으로 나가지 않는다. 로그인은 서버가 낸 문제(challenge)에 기기가 서명하는 일이 된다.

이 글은 패스키가 무엇인지 정리한 뒤, 등록과 로그인 과정에서 오가는 바이트를 Python으로 직접 만들어 본다. 소프트웨어 인증기와 최소한의 서버 검증기를 짜고, 같은 응답을 검증 라이브러리에도 넣어 결과가 같은지 확인한다. 마지막으로 iOS에서 같은 일을 하는 AuthenticationServices API와 Associated Domains 설정을 정리한다.

## 패스키는 무엇인가

**WebAuthn**은 W3C가 정한 웹 API다. 웹 앱이 사용자의 기기에 공개 키 쌍을 만들게 하고, 나중에 그 키로 서명하게 한다. 이때 키를 만들고 보관하는 쪽을 **인증기**(authenticator), 키를 등록받아 로그인을 확인하는 서버를 **RP**(Relying Party, 신뢰 당사자)라고 부른다. 휴대폰의 Face ID나 지문 센서, 노트북의 Touch ID, USB 보안 키가 모두 인증기가 될 수 있다.

WebAuthn Level 3는 2026년 8월 25일 W3C Recommendation(정식 표준)이 됐다. w3.org의 발행 이력 페이지에서 확인했다. 지금 `w3.org/TR/webauthn/` 주소는 다음 판인 Level 4를 가리키며, 2026년 9월 15일 First Public Working Draft로 공개 검토를 시작한 상태다. 이 글은 Recommendation인 Level 3를 기준으로 한다.

**패스키**는 이 WebAuthn 자격 증명 가운데 **discoverable credential**을 부르는 이름이다. discoverable credential은 서버가 자격 증명 ID 목록을 주지 않아도, 인증기가 "이 사이트에 쓸 수 있는 내 키"를 스스로 찾아 쓸 수 있는 자격 증명이다. 그래서 사용자는 아이디를 먼저 입력하지 않고 바로 패스키를 고를 수 있다. FIDO Alliance는 패스키를 휴대폰, 컴퓨터, 하드웨어 보안 키에 저장되는 FIDO 기반 자격 증명이라고 설명하고, 클라우드로 동기화되는 것을 **동기화 패스키**(synced passkey), 한 기기에만 머무는 것을 **기기 결합 패스키**(device-bound passkey)로 나눈다.

FIDO 규격의 계보(UAF, U2F, CTAP)는 별도 글에서 다룬다. 이 글에서는 웹 쪽 규격인 WebAuthn과 그 결과물인 패스키에 집중한다.

- **비밀번호** 서버와 사용자가 같은 비밀을 안다. 서버 DB가 새면 해시가 공격 대상이 되고, 사용자가 가짜 사이트에 입력하면 그대로 넘어간다.
- **동기화 패스키** 비밀 키는 기기에 있고, iCloud 키체인이나 Google 비밀번호 관리자 같은 서비스가 종단 간 암호화로 사용자의 다른 기기에 복사한다. 휴대폰을 잃어도 새 기기에서 계속 쓸 수 있다.
- **기기 결합 키** USB·NFC 보안 키처럼 한 장치에만 있는 키다. 복사되지 않으므로 그 장치를 가진 사람만 쓸 수 있지만, 잃어버리면 그 키로는 다시 들어갈 수 없다.
{: .card-grid}

| 항목 | 비밀번호 | 동기화 패스키 | 기기 결합 키 |
| --- | --- | --- | --- |
| 서버가 저장하는 것 | 비밀번호 해시 | 공개 키 | 공개 키 |
| 서버 DB 유출의 영향 | 해시 무차별 대입 가능 | 공개 키만 나가므로 로그인에 못 쓴다 | 공개 키만 나가므로 로그인에 못 쓴다 |
| 가짜 사이트에 입력 | 그대로 넘어간다 | 브라우저가 출처별로 키를 나눠 막는다 | 브라우저가 출처별로 키를 나눠 막는다 |
| 기기를 잃었을 때 | 영향 없음 | 동기화된 다른 기기로 계속 쓴다 | 등록해 둔 다른 수단이 필요하다 |
| 플래그 BE / BS | 해당 없음 | 보통 1 / 1 | 0 / 0 |
{: .compare}

FIDO Alliance 페이지는 패스키가 하드웨어에 묶였는지와 관계없이 로그인 시점의 피싱 저항성은 같다고 설명한다. 다만 같은 페이지는 동기화되는 패스키가 탈취에 취약할 수 있다고 적고, 최신 하드웨어 보안 키의 기기 결합 패스키가 가장 높은 보증을 준다고 설명한다. 동기화 패스키의 안전성은 동기화 계정의 보호 수준에 함께 기댄다는 뜻이다.

## 피싱을 막는 원리: 키는 사이트마다 따로 있다

패스키가 피싱에 강한 이유는 사용자의 주의력이 아니라 브라우저가 출처를 직접 확인하기 때문이다.

- **rpId** 키를 등록할 때 정한 사이트 도메인이다. `example.com`에 등록한 키는 `example.com`이나 그 하위 도메인에서만 쓸 수 있다. MDN 문서에 따르면 rpId는 현재 페이지 도메인과 같거나 그 상위 도메인이어야 하고, 등록한 rpId와 같은 rpId로만 쓸 수 있다.
- **origin** 브라우저는 서명할 데이터(clientDataJSON)에 현재 페이지의 실제 주소를 적는다. 페이지 스크립트가 이 값을 바꿀 수 없다.
- **rpIdHash** 인증기는 rpId의 SHA-256 해시를 서명 대상(authenticatorData)의 맨 앞에 넣는다.
{: .card-grid}

`examp1e.com`(l 대신 숫자 1) 같은 가짜 사이트는 `example.com`을 rpId로 요청할 수 없고, 자기 rpId에는 사용자의 키가 없다. 설령 중간에서 응답을 만들어 넘기더라도 서버가 origin과 rpIdHash를 확인하면 거부된다. 아래 예제의 실패 사례에서 이 두 검사가 각각 어떤 오류를 내는지 본다.

## 등록 과정 (registration ceremony)

WebAuthn은 등록과 로그인을 각각 **ceremony**(의식)라고 부른다. 기계끼리만 주고받는 프로토콜이 아니라 사용자의 확인 동작이 끼어드는 절차라는 뜻이다.

```mermaid
sequenceDiagram
    participant S as RP 서버
    participant B as 브라우저 또는 OS
    participant A as 인증기
    B->>S: 패스키 만들기 요청
    S-->>B: 옵션 (challenge, rp.id, user.id, pubKeyCredParams)
    B->>B: rp.id가 현재 도메인과 맞는지 확인
    B->>A: clientDataHash, rpId, user 정보
    Note over A: 사용자 확인 (Face ID, 지문, PIN)
    A->>A: 새 키 쌍 생성, 비밀 키 보관
    A-->>B: attestationObject (authData + 공개 키)
    B-->>S: clientDataJSON + attestationObject
    S->>S: challenge, origin, rpIdHash, 플래그 검증
    S->>S: credential ID와 공개 키 저장
```

서버가 보내는 옵션의 핵심 필드는 다음과 같다. 값의 의미는 MDN의 `PublicKeyCredentialCreationOptions` 문서를 따랐다.

| 필드 | 뜻 | 예제 값 |
| --- | --- | --- |
| `challenge` | 서버가 만든 무작위 값. 이번 등록 한 번에만 쓴다 | 32바이트 무작위 |
| `rp.id` | 키를 묶을 도메인 | `example.com` |
| `user.id` | 계정 식별자. 최대 64바이트, 사용자에게 보이지 않는다 | 16바이트 무작위 |
| `pubKeyCredParams` | 허용할 서명 알고리즘(COSE 번호), 선호 순서대로 | `-7`(ES256), `-257`(RS256) |
| `authenticatorSelection.residentKey` | discoverable credential을 요구하는지 | `required` |
| `authenticatorSelection.userVerification` | 생체·PIN 확인을 요구하는지 | `required` |
| `attestation` | 인증기 증명을 원하는지. 기본값은 `none` | `none` |
{: .compare}

`user.id`에는 이메일 대신 무작위 바이트를 넣었다. 이 값은 인증기에 저장되고 로그인 때 `userHandle`로 그대로 돌아온다. 이메일은 바뀔 수 있지만 계정 연결 키는 바뀌지 않아야 하므로, 서버가 만든 변하지 않는 값을 쓰는 편이 안전하다.

### clientDataJSON

브라우저가 만드는 JSON이다. 예제에서는 `type`, `challenge`, `origin`, `crossOrigin` 네 키를 담았다. 등록이면 `type`이 `webauthn.create`, 로그인이면 `webauthn.get`이다. 인증기에는 이 JSON 자체가 아니라 SHA-256 해시(clientDataHash)가 전달된다.

### authenticatorData

인증기가 만드는 바이트열이다. MDN의 Authenticator data 문서 기준으로 앞의 37바이트는 위치가 고정돼 있다.

| 오프셋 | 길이 | 필드 | 내용 |
| --- | --- | --- | --- |
| 0 | 32 | `rpIdHash` | rpId의 SHA-256 |
| 32 | 1 | `flags` | 아래 비트 표 |
| 33 | 4 | `signCount` | 서명 카운터, big-endian |
| 37 | 가변 | `attestedCredentialData` | AT 비트가 켜졌을 때만: aaguid 16, credentialIdLength 2, credentialId, COSE 공개 키 |
| 그 뒤 | 가변 | `extensions` | ED 비트가 켜졌을 때만, CBOR 맵 |
{: .compare}

| 비트 | 이름 | 켜졌을 때 뜻 |
| --- | --- | --- |
| 0 (`0x01`) | UP | 사용자 존재(User Presence). 버튼을 누르는 등 사람이 있었다 |
| 2 (`0x04`) | UV | 사용자 검증(User Verification). 생체나 PIN으로 본인을 확인했다 |
| 3 (`0x08`) | BE | 백업 가능(Backup Eligibility). 이 자격 증명은 다른 기기로 복사될 수 있다 |
| 4 (`0x10`) | BS | 백업 상태(Backup State). 지금 실제로 백업돼 있다 |
| 6 (`0x40`) | AT | 뒤에 attestedCredentialData가 붙어 있다 |
| 7 (`0x80`) | ED | 뒤에 확장 데이터가 붙어 있다 |
{: .compare}

비트 1과 5는 예약돼 있다. 예제의 등록 응답은 플래그가 `0x5d`로, UP·UV·BE·BS·AT가 켜져 있다. `0x01 + 0x04 + 0x08 + 0x10 + 0x40 = 0x5d`다.

### attestation: none과 그 밖의 형식

등록 응답은 `attestationObject`라는 CBOR 맵에 담겨 온다. `fmt`(형식), `attStmt`(증명 서명), `authData` 세 키가 있다. **attestation**(증명)은 "이 공개 키는 어느 제조사의 어떤 인증기에서 만들어졌다"를 인증기 제조사의 키로 서명해 보여 주는 것이다.

- **none** RP가 증명을 원하지 않는다. `attStmt`는 빈 맵이다. 일반 소비자 서비스는 대부분 이것으로 충분하다. MDN 기준 기본값이다.
- **direct** 인증기가 만든 증명 서명을 그대로 받는다. 특정 인증기만 허용하는 정책이 있을 때 쓰고, 서버는 인증서 체인을 검증해야 한다.
- **indirect, enterprise** indirect는 증명을 어떻게 받을지 클라이언트에 맡긴다. enterprise는 기기를 식별할 수 있는 정보를 포함할 수 있어 관리되는 사내 배포용이다.
{: .card-grid}

iOS의 [App Attest](/ios/app-attest/)도 같은 authenticatorData 형식에 Apple 인증서 체인을 붙인 증명을 쓴다. 그 글의 인증서 체인 검증이 `direct` 증명 검증과 같은 종류의 작업이다.

## 로그인 과정 (authentication ceremony)

```mermaid
sequenceDiagram
    participant S as RP 서버
    participant B as 브라우저 또는 OS
    participant A as 인증기
    B->>S: 로그인 시작
    S-->>B: 옵션 (challenge, rpId, 빈 allowCredentials)
    B->>A: clientDataHash, rpId
    Note over A: rpId에 맞는 패스키 선택, 사용자 확인
    A->>A: authData + clientDataHash에 서명
    A-->>B: authenticatorData, signature, userHandle
    B-->>S: credential ID, clientDataJSON, authenticatorData, signature, userHandle
    S->>S: 저장된 공개 키로 서명 검증
    S->>S: challenge 폐기, signCount와 BS 갱신
```

`allowCredentials`를 비워 보내면 인증기가 rpId로 자기 자격 증명을 찾는다. 이것이 discoverable credential이 필요한 이유다. 응답의 `userHandle`은 등록 때 넣은 `user.id`이므로, 서버는 이 값으로 계정을 찾는다.

서명 대상은 `authenticatorData`에 `SHA-256(clientDataJSON)`을 이어 붙인 바이트열이다. MDN의 `AuthenticatorAssertionResponse.signature` 문서는 서명이 이 두 값을 함께 덮는다고 설명하고, py_webauthn 3.0.1의 검증 코드도 `authenticator_data_bytes + client_data_hash_bytes`로 같은 입력을 만든다. 로그인 때는 AT 비트가 꺼져 있어 authenticatorData가 고정 부분 37바이트뿐이므로, 서명 입력은 37 + 32 = 69바이트가 된다.

1. **authenticatorData** rpIdHash, flags, signCount
2. **clientDataJSON** type, challenge, origin
3. **SHA-256** clientDataJSON을 32바이트로
4. **서명 입력** authData 뒤에 해시를 붙인다
5. **ECDSA P-256 서명** 기기의 비밀 키로
{: .flow}

- **148바이트** 예제 등록 응답의 authenticatorData 길이
- **37바이트** 로그인 응답의 authenticatorData 길이
- **69바이트** 로그인 서명 입력 (37 + 32)
{: .stat-grid}

## 예제 실행

[예제 파일](/assets/examples/pki/passkey/passkey_demo.py)을 받거나 [전체 실습 폴더](/assets/examples/pki/passkey.zip)를 풀어 실행한다. Python 3.13.18, webauthn(py_webauthn) 3.0.1, cryptography 50.0.1, cbor2 6.3.0에서 실행했다. cbor2는 py_webauthn을 설치할 때 함께 설치되며, 예제의 인증기가 CBOR(COSE 키와 attestationObject)을 만들 때도 쓴다.

```bash
python3 -m pip install -r requirements.txt
python3 passkey_demo.py
```

예제는 세 부분으로 나뉜다.

- **SoftAuthenticator** 브라우저와 인증기를 한 객체로 흉내 낸다. P-256 키를 만들고, clientDataJSON과 authenticatorData를 규격 형식대로 만들어 서명한다. `synced=True`면 BE·BS를 켜고 카운터를 0으로 두며, `synced=False`면 둘 다 끄고 카운터를 올린다.
- **RelyingParty** 직접 짠 최소 서버 검증기다. challenge를 한 번만 쓰도록 저장하고, 등록과 로그인 응답을 검증한다.
- **py_webauthn 비교** 같은 응답을 `verify_registration_response`와 `verify_authentication_response`에 넣어 결과를 나란히 출력한다.
{: .card-grid}

키, challenge, credential ID, 서명은 실행할 때마다 새로 만들어지므로 매번 다르다. ECDSA 서명의 DER 길이도 값에 따라 70~72바이트 사이에서 달라질 수 있다. 아래 출력에서 길이, 참·거짓, 플래그와 오류 메시지는 매번 같다.

### 등록

```text
webauthn(py_webauthn) 3.0.1 / cryptography 50.0.1 / cbor2 6.3.0

== 1. 등록 옵션 (서버 -> 브라우저) ==
challenge 길이: 32 바이트 (무작위)
user.id 길이: 16 바이트 (무작위)
pubKeyCredParams: [-7, -257]
authenticatorSelection: {'residentKey': 'required', 'userVerification': 'required'}
attestation: none

== 2. 인증기가 돌려준 등록 응답 ==
clientDataJSON 키: ['type', 'challenge', 'origin', 'crossOrigin']
clientDataJSON type/origin: webauthn.create https://example.com
attestationObject 키: ['fmt', 'attStmt', 'authData'] fmt = none attStmt = {}
authData 길이: 148 바이트
  rpIdHash == SHA-256('example.com'): True
  flags: 0x5d (UP UV BE BS AT)
  signCount: 0
  aaguid: 00000000000000000000000000000000
  credentialId 길이: 16 바이트
  COSE 공개 키: 77바이트, kty=2 alg=-7 crv=1

== 3. 등록 검증 ==
직접 만든 검증기: 통과
py_webauthn: 통과 (device_type=multi_device, backed_up=True)
저장한 값: BE = True BS = True signCount = 0
```

등록 authenticatorData 148바이트는 고정 부분 37바이트에 aaguid 16, 길이 필드 2, credential ID 16, COSE 공개 키 77바이트를 더한 값이다. COSE 키의 `kty=2`는 타원곡선 키, `alg=-7`은 ES256, `crv=1`은 P-256을 뜻한다. `none` 증명이라 aaguid는 0으로 채웠다.

{% include viz/bars.html title="등록 authenticatorData의 구성" data="rpIdHash:32|flags:1|signCount:4|aaguid:16|credentialIdLength:2|credentialId:16|COSE 공개 키:77" unit="바이트" note="예제 실행 결과. 합계 148바이트. credentialId 길이는 인증기마다 다르다." %}

py_webauthn은 BE가 켜진 자격 증명을 `multi_device`, BS를 `backed_up=True`로 보고한다. 서버는 이 두 값을 credential 레코드에 저장해 둔다.

COSE 공개 키에는 길이 필드가 없다. 그래서 검증기는 CBOR 디코더로 객체 하나만 읽고, 디코더가 읽은 바이트 수로 키의 끝을 정한다.

```python
n = int.from_bytes(data[53:55], "big")
out["cred_id"] = data[55:55 + n]
stream = io.BytesIO(data[55 + n:])
out["cose_key"] = cbor2.CBORDecoder(stream).decode()
out["cose_key_bytes"] = data[55 + n:55 + n + stream.tell()]
```

### 로그인

```text
== 4. 로그인 (assertion) ==
allowCredentials: [] (비어 있음: discoverable credential)
authData 길이: 37 바이트, flags: 0x1d (UP UV BE BS) signCount: 0
서명 입력 = authData( 37 ) + SHA-256(clientDataJSON)(32) = 69 바이트
서명(DER) 길이: 72 바이트 (매번 다름)
userHandle == 등록 때 user.id: True
직접 만든 검증기: 통과
py_webauthn: 통과 (new_sign_count=0)
```

로그인 응답의 플래그는 `0x1d`다. 등록 때의 `0x5d`에서 AT(`0x40`)만 빠졌다. 공개 키는 이미 서버에 있으므로 다시 보내지 않는다.

## 서버 검증 순서

직접 만든 검증기의 로그인 검증은 아래 순서로 진행한다. 하나라도 실패하면 로그인을 거부한다. 등록 검증도 앞부분(type, challenge, origin, rpIdHash, 플래그)은 같고, 끝에서 서명 대신 AT 비트, 알고리즘, credential ID 중복을 확인한 뒤 공개 키를 저장한다.

1. **credential ID로 레코드를 찾았나?**
   - 아니오: 모르는 credential id로 거부
   - 예: `userHandle`이 그 레코드의 계정과 같은지 확인
2. **clientDataJSON의 type이 `webauthn.get`인가?**
   - 아니오: 거부 (등록 응답을 로그인에 재사용하는 경우)
3. **challenge가 발급 목록에 있나?** 있으면 목록에서 지운다
   - 아니오: 발급하지 않았거나 이미 쓴 challenge로 거부
4. **origin이 서비스 주소와 정확히 같은가?**
   - 아니오: 피싱 출처로 거부
5. **rpIdHash가 SHA-256(rpId)와 같은가?**
   - 아니오: 다른 사이트용 서명으로 거부
6. **UP가 켜졌고, 정책이 요구하면 UV도 켜졌나?**
   - 아니오: 사용자 확인 없음으로 거부
7. **BE 없이 BS만 켜지지 않았고, BE가 등록 때와 같은가?**
   - 아니오: 플래그 이상으로 거부
8. **저장된 공개 키로 authData + SHA-256(clientDataJSON) 서명이 맞는가?**
   - 아니오: 서명 검증 실패로 거부
9. **signCount가 0/0이거나, 저장값보다 커졌나?**
   - 아니오: 복제 의심으로 거부하거나 경고
   - 예: signCount와 BS를 저장하고 로그인 성공
{: .logic-flow data-title="로그인 응답을 검증하는 순서"}

핵심 함수는 짧다. challenge를 `pop`으로 꺼내 한 번 쓰면 사라지게 한 부분이 재전송을 막는다.

```python
def _consume_challenge(self, client: dict, purpose: str) -> None:
    if self.pending.pop(client["challenge"], None) != purpose:
        raise VerifyError("발급하지 않았거나 이미 쓴 challenge")

def _check_flags_and_rp(self, ad: dict) -> None:
    if ad["rp_id_hash"] != sha256(self.rp_id.encode()):
        raise VerifyError("rpIdHash 불일치")
    if not ad["flags"] & UP:
        raise VerifyError("UP(사용자 존재) 플래그 없음")
    if self.require_uv and not ad["flags"] & UV:
        raise VerifyError("UV(사용자 검증) 플래그 없음")
    if ad["flags"] & BS and not ad["flags"] & BE:
        raise VerifyError("BE 없이 BS만 켜짐")
```

예제는 challenge를 메모리 dict에 두었다. 실제 서버에서는 세션이나 DB에 만료 시각과 함께 저장하고, 검증과 폐기를 한 트랜잭션으로 처리해야 같은 응답이 동시에 두 번 들어와도 한 번만 통과한다.

## 실패 사례

```text
== 5. 실패 사례 ==
[출처가 다름]  직접: 거부: origin 불일치: https://examp1e.com
               py_webauthn: 거부: Unexpected client data origin "https://examp1e.com", expected "https://example.com"
[rpId가 다름]  직접: 거부: rpIdHash 불일치
               py_webauthn: 거부: Unexpected RP ID hash
[응답 재전송]  직접: 거부: 발급하지 않았거나 이미 쓴 challenge
               py_webauthn(같은 expected_challenge를 다시 넘김): 통과 (new_sign_count=0)
[UV 없음]      직접: 거부: UV(사용자 검증) 플래그 없음
               py_webauthn: 거부: User verification is required but user was not verified during authentication
[서명 변조]    직접: 거부: 서명 검증 실패
               py_webauthn: 거부: Could not verify authentication signature
[UV 비트 조작] 직접: 거부: 서명 검증 실패
               py_webauthn: 거부: Could not verify authentication signature
[BS만 켜짐]    직접: 거부: BE 없이 BS만 켜짐
               py_webauthn: 거부(InvalidBackupFlags): Single-device credential indicated that it was backed up, which should be impossible.
```

| 사례 | 만든 방법 | 막은 검사 |
| --- | --- | --- |
| 출처가 다름 | clientDataJSON의 origin을 `https://examp1e.com`으로 | origin 비교 |
| rpId가 다름 | 인증기가 `examp1e.com`의 해시로 authData를 만듦 | rpIdHash 비교 |
| 응답 재전송 | 성공한 로그인 응답을 그대로 다시 보냄 | challenge 1회 사용 (직접 만든 검증기만) |
| UV 없음 | 생체·PIN 없이 UP만 켬 | UV 요구 |
| 서명 변조 | 서명 마지막 바이트를 1비트 바꿈 | 서명 검증 |
| UV 비트 조작 | UV 없이 서명한 뒤 authData의 UV 비트를 켬 | 서명 검증 |
| BS만 켜짐 | 백업 불가인데 백업됐다고 보고하는 인증기 | 플래그 일관성 |
{: .compare}

눈여겨볼 결과는 두 가지다.

**재전송은 라이브러리가 막아 주지 않는다.** py_webauthn은 `expected_challenge`로 받은 값과 응답의 challenge가 같은지만 비교한다. 서버가 이미 쓴 challenge를 다시 넘기면 통과시킨다. 동기화 패스키는 signCount가 0이라 카운터로도 막히지 않는다. challenge를 저장하고, 한 번 쓰면 지우는 일은 서버 코드의 몫이다.

**플래그는 서명 안에 있다.** UV 비트 조작 사례에서 공격자가 UV를 켜도, 그 비트는 서명 대상인 authenticatorData의 일부라 서명 검증에서 걸린다. 그래서 검증 순서에서 플래그 검사보다 서명 검증을 먼저 하든 나중에 하든, 둘 다 하기만 하면 조작된 플래그는 통과하지 못한다.

출처와 rpId 사례는 서버 검사를 보여 주려고 인위적으로 만든 응답이다. 실제 브라우저에서는 가짜 사이트가 `example.com`을 rpId로 요청하는 단계에서 이미 거부되고, 가짜 사이트의 rpId에는 사용자의 패스키가 없다. 서버 검사는 브라우저를 거치지 않은 요청이나 앱처럼 브라우저 밖의 클라이언트에 대한 마지막 방어선이다.

## signCount와 동기화 패스키

**signCount**는 인증기가 서명할 때마다 올리는 카운터다. 서버는 마지막 값을 저장해 두었다가 새 값이 그보다 크지 않으면 키가 복제됐다고 의심할 수 있다. MDN 문서는 카운터를 지원하지 않는 인증기는 0을 보낸다고 설명한다. 동기화 패스키는 같은 키를 여러 기기가 나눠 쓰므로 하나의 증가하는 카운터를 유지하기 어렵다.

```text
== 6. signCount ==
동기화 패스키 로그인 3번의 signCount: [0, 0, 0] -> 모두 통과, 저장값 0
기기 결합 키 로그인 2번 후 저장된 signCount: [1, 2]
복제본이 보낸 signCount: 2
  직접: 거부: signCount가 늘지 않았다: 저장 2, 받은 값 2 (복제 의심)
  py_webauthn: 거부: Response sign count of 2 was not greater than current count of 2
```

py_webauthn 3.0.1의 규칙은 "받은 값이나 저장값 중 하나라도 0보다 크면, 받은 값이 저장값보다 커야 한다"다. 둘 다 0이면 검사를 건너뛴다. 직접 만든 검증기도 같은 규칙을 썼다. 그래서 동기화 패스키는 0, 0, 0으로 계속 통과하고, 카운터를 올리는 기기 결합 키는 복제본이 예전 카운터에서 이어서 서명하면 걸린다.

카운터가 줄었을 때 무조건 계정을 잠그면 정상 사용자가 막힐 수 있다. 실무에서는 거부와 함께 보안 이벤트로 기록하고, 추가 확인을 요구하는 식으로 정책을 정한다.

## 동기화와 백업: BE, BS, 그리고 기기 간 로그인

BE는 자격 증명을 만들 때 정해지고 바뀌지 않는다. BS는 그 순간의 백업 상태라 로그인 때마다 달라질 수 있다. 서버는 BE가 등록 때와 달라지면 이상으로 보고, BS는 로그인 때마다 갱신한다. BS를 보고 "이 사용자의 패스키는 이제 백업돼 있으니 비밀번호를 끄자고 제안해도 된다"는 식의 판단에 쓸 수 있다.

| 플래그 | 정해지는 때 | 서버가 할 일 |
| --- | --- | --- |
| BE = 0 | 등록 때, 이후 고정 | 기기 결합 키. 기기를 잃으면 이 키는 끝이므로 다른 수단 등록을 권한다 |
| BE = 1, BS = 0 | 로그인마다 바뀔 수 있음 | 백업 가능하지만 아직 백업 안 됨 |
| BE = 1, BS = 1 | 로그인마다 바뀔 수 있음 | 동기화됨. 기기 분실에도 살아남을 가능성이 높다 |
| BE = 0, BS = 1 | 있어서는 안 되는 조합 | 거부 |
{: .compare}

동기화 서비스는 플랫폼마다 다르다.

- **iCloud 키체인** Apple 지원 문서에 따르면 패스키는 iCloud 키체인으로 사용자의 기기 사이에 동기화되고, iCloud 키체인은 Apple이 모르는 키로 종단 간 암호화된다. iCloud 키체인을 쓰려면 Apple 계정에 이중 인증이 켜져 있어야 하고, 복구용 에스크로 기록은 10번 실패하면 파기된다.
- **Google 비밀번호 관리자** Google 보안 블로그(2022년 10월)는 패스키 비밀 키가 암호화된 형태로만 업로드되고 복호화 키는 사용자 기기에서만 쓸 수 있다고 설명한다. 새 기기에서 복구하려면 기존 기기의 화면 잠금이 필요하다. 2024년 9월 Google 블로그는 Windows, macOS, Linux, Android의 Chrome에서 패스키를 저장·동기화하고, 새 기기에서는 Google 비밀번호 관리자 PIN이나 Android 화면 잠금으로 쓸 수 있다고 발표했다.
{: .card-grid}

패스키가 없는 기기에서 로그인할 때는 **기기 간 인증**(cross-device authentication)을 쓴다. 이 방식을 흔히 hybrid라고 부르며, 등록 옵션의 `hints`에도 휴대폰 같은 범용 인증기를 권하는 값으로 `hybrid`가 있다(MDN). FIDO Alliance 패스키 페이지 기준 흐름은 다음과 같다.

1. **QR 코드** 노트북 브라우저가 QR을 띄운다
2. **휴대폰 스캔** 휴대폰 카메라로 읽는다
3. **BLE 근접 확인** 두 기기가 물리적으로 가까운지 블루투스로 확인한다
4. **휴대폰에서 서명** 휴대폰의 패스키로 사용자 확인 후 서명
5. **노트북 로그인** 결과가 노트북 브라우저로 전달된다
{: .flow}

FIDO 페이지는 블루투스(BLE)를 두 기기가 물리적으로 가까이 있는지 확인하는 데 쓴다고 설명한다. 멀리 있는 공격자가 QR 화면만 넘겨받아 피해자의 휴대폰으로 로그인을 진행시키기 어렵게 하는 장치다. 전송 계층의 세부는 CTAP 규격의 영역이라 이 글에서는 다루지 않는다. 서버 쪽에서 보면 hybrid로 들어온 응답도 위의 검증 순서와 똑같이 처리한다.

## iOS에서 구현하기

iOS에서는 AuthenticationServices 프레임워크의 `ASAuthorizationPlatformPublicKeyCredentialProvider`가 iCloud 키체인의 패스키를 다룬다. iOS 15부터 쓸 수 있다. 아래 Swift 코드는 Apple의 "Supporting passkeys" 문서와 API 문서를 바탕으로 정리한 것이며, 이 글을 쓴 환경에는 Mac과 Swift 도구가 없어 컴파일하거나 실행하지 않았다.

### 준비: Associated Domains

Apple 문서는 등록이나 로그인 요청을 할 때 `webcredentials` 서비스 유형의 associated domain이 없으면 요청이 오류를 낸다고 적고 있다. 앱과 웹사이트 양쪽에 설정이 필요하다.

앱 쪽은 Xcode의 Signing & Capabilities에서 Associated Domains를 추가하고 도메인을 `<service>:<fully qualified domain>` 형식으로 넣는다.

```text
webcredentials:example.com
```

웹 쪽은 `https://example.com/.well-known/apple-app-site-association` 파일을 둔다. 확장자 없는 파일 이름이고, 유효한 인증서의 HTTPS로 리다이렉트 없이 제공해야 한다. Apple 문서 예시에서 패스키에 필요한 부분만 남기면 다음과 같다.

```json
{
  "webcredentials": {
    "apps": [ "ABCDE12345.com.example.app" ]
  }
}
```

`apps`의 값은 `<Application Identifier Prefix>.<Bundle Identifier>` 형식이다. 하위 도메인마다 entitlement 항목과 파일이 따로 필요하다. iOS 14부터 기기는 이 파일을 웹 서버가 아니라 Apple이 관리하는 CDN에서 받아 오고, Apple 문서에 따르면 CDN은 24시간 안에 파일을 가져가며 기기는 설치 후 대략 일주일에 한 번 갱신을 확인한다. 개발 중 외부에서 접근할 수 없는 서버를 쓸 때는 entitlement 뒤에 `?mode=<alternate mode>`를 붙이는 alternate mode로 CDN을 건너뛸 수 있다.

```mermaid
flowchart LR
    APP["앱 entitlement<br/>webcredentials:example.com"] --> CDN["Apple CDN"]
    SITE["example.com<br/>/.well-known/apple-app-site-association"] --> CDN
    CDN --> DEV["기기: 앱과 도메인 연결 확인"]
    DEV --> RP["rpId example.com<br/>패스키 요청 허용"]
```

### 등록 요청

```swift
// Apple "Supporting passkeys" 문서 기반. 이 글에서 실행하지 않음.
let challenge: Data // 서버에서 받는다
let userID: Data    // 서버에서 받는다 (등록 옵션의 user.id)
let provider = ASAuthorizationPlatformPublicKeyCredentialProvider(
    relyingPartyIdentifier: "example.com")
let request = provider.createCredentialRegistrationRequest(
    challenge: challenge, name: "yep@example.com", userID: userID)
let controller = ASAuthorizationController(authorizationRequests: [request])
controller.delegate = self
controller.presentationContextProvider = self
controller.performRequests()
```

`relyingPartyIdentifier`는 서버의 rpId와 같아야 하고, associated domain으로 연결된 도메인이어야 한다. challenge와 userID는 앱이 만들지 않고 서버의 등록 옵션에서 받는다.

### 로그인 요청

```swift
// Apple "Supporting passkeys" 문서 기반. 이 글에서 실행하지 않음.
let challenge: Data // 서버에서 받는다
let provider = ASAuthorizationPlatformPublicKeyCredentialProvider(
    relyingPartyIdentifier: "example.com")
let request = provider.createCredentialAssertionRequest(challenge: challenge)
let controller = ASAuthorizationController(authorizationRequests: [request])
controller.delegate = self
controller.presentationContextProvider = self
controller.performRequests()
```

같은 배열에 비밀번호 요청이나 Sign in with Apple 요청을 함께 넣으면 시스템 시트가 기기에 있는 자격 증명을 모아 보여 준다.

### 결과 받기

delegate에서 결과의 타입으로 등록인지 로그인인지 구분하고, 받은 바이트를 그대로 서버로 보낸다. 아래 속성 이름은 Apple의 `ASPublicKeyCredential`, `ASAuthorizationPublicKeyCredentialRegistration`, `ASAuthorizationPublicKeyCredentialAssertion` 문서에서 확인했다.

```swift
// Apple API 문서의 속성 이름으로 정리. 이 글에서 실행하지 않음.
func authorizationController(controller: ASAuthorizationController,
                             didCompleteWithAuthorization authorization: ASAuthorization) {
    if let reg = authorization.credential
        as? ASAuthorizationPlatformPublicKeyCredentialRegistration {
        guard let attestation = reg.rawAttestationObject else { return }
        send(["id": reg.credentialID,
              "clientDataJSON": reg.rawClientDataJSON,
              "attestationObject": attestation])
    } else if let assertion = authorization.credential
        as? ASAuthorizationPlatformPublicKeyCredentialAssertion {
        send(["id": assertion.credentialID,
              "clientDataJSON": assertion.rawClientDataJSON,
              "authenticatorData": assertion.rawAuthenticatorData,
              "signature": assertion.signature,
              "userHandle": assertion.userID])
    }
}
```

`send`는 base64url로 인코딩해 서버에 보내는 자리표시 함수다. 서버는 이 값을 웹 브라우저에서 온 응답과 똑같이 검증한다. 위 예제의 `finish_registration`과 `finish_authentication`이 받는 필드와 하나씩 대응한다.

| iOS 속성 | 서버가 받는 필드 |
| --- | --- |
| `credentialID` | `rawId` |
| `rawClientDataJSON` | `response.clientDataJSON` |
| `rawAttestationObject` (등록) | `response.attestationObject` |
| `rawAuthenticatorData` (로그인) | `response.authenticatorData` |
| `signature` (로그인) | `response.signature` |
| `userID` (로그인) | `response.userHandle` |
{: .compare}

앱에서 만든 clientDataJSON의 origin 값은 브라우저의 페이지 주소와 다를 수 있다. 서버의 origin 허용 목록에 앱이 보내는 값을 넣어야 하므로, 실제 기기 응답의 clientDataJSON을 디코딩해 값을 확인한 뒤 정확히 그 문자열만 허용한다.

### AutoFill로 패스키 제안하기

아이디 입력 칸의 `textContentType`을 `.username`으로 지정하고, 로그인 요청으로 만든 controller에서 `performAutoFillAssistedRequests()`를 호출한다. 사용자가 입력 칸을 누르면 키보드 위에 이 앱용 패스키가 제안된다. 비밀번호 사용자와 패스키 사용자가 같은 화면을 쓸 수 있어 전환 기간에 유용하다. WKWebView 안의 웹 페이지라면 Apple 문서 기준 iOS 16.4부터 `isConditionalMediationAvailable()`로 AutoFill 지원 여부를 확인할 수 있다.

```swift
// Apple "Supporting passkeys" 문서 기반. 이 글에서 실행하지 않음.
usernameField.textContentType = .username
let controller = ASAuthorizationController(authorizationRequests: [assertionRequest])
controller.delegate = self
controller.presentationContextProvider = self
controller.performAutoFillAssistedRequests()
```

### 비밀번호 사용자에게 패스키 붙이기

iOS 18부터 `createCredentialRegistrationRequest(challenge:name:userID:requestStyle:)`에 `.conditional`을 넘길 수 있다. Apple 문서는 이 방식이 기존 비밀번호 계정에 패스키를 기회가 될 때 추가하는 용도라고 설명한다. 비밀번호로 로그인한 직후에 호출하고, 자격 증명 관리자의 내부 조건이 맞으면 사용자 조작 없이 진행되며, 조건이 맞지 않으면 화면 없이 오류만 돌려준다. 오류가 나면 다음 로그인 때 다시 시도하면 된다.

## 계정 복구와 전환

패스키 자체가 아무리 강해도, 계정 복구 경로가 약하면 공격자는 그쪽으로 들어온다. 전환을 설계할 때는 다음을 정한다.

- **계정당 여러 개** 한 계정에 credential 레코드를 여러 개 둘 수 있게 테이블을 만든다. 휴대폰 패스키, 노트북 패스키, 보안 키를 각각 등록할 수 있어야 한다. 등록 옵션의 `excludeCredentials`에 이미 등록된 ID를 넣으면 같은 인증기에 중복 등록하는 것을 막는다.
- **이름과 마지막 사용 시각** 레코드마다 사용자가 알아볼 이름, 등록 시각, 마지막 사용 시각, BE·BS를 저장해 설정 화면에서 보여 준다. 사용자가 잃어버린 기기의 키를 골라 지울 수 있어야 한다.
- **복구는 등록과 같은 무게로** 이메일 링크 하나로 새 패스키를 등록하게 하면 패스키의 강도는 이메일 계정의 강도로 내려간다. 복구에는 남은 다른 패스키, 보안 키, 또는 추가 본인 확인을 요구한다.
- **비밀번호는 바로 지우지 않는다** 패스키를 처음 만든 사용자에게서 비밀번호를 곧바로 없애면, 그 패스키가 기기 결합 키이거나 아직 백업되지 않았을 때 계정을 잃을 수 있다. BE·BS를 보고 동기화된 패스키가 확인된 뒤에 비밀번호 제거를 제안하는 식으로 단계를 둔다.
{: .card-grid}

Apple 문서는 같은 user ID로 다시 등록하면 사용자 기기의 기존 패스키를 덮어쓴다고 설명한다. 패스키를 재설정할 때는 새 공개 키를 서버에 저장하고 이전 공개 키를 지운다. 서버가 이전 레코드를 지우지 않으면 이전 키로 만든 서명이 계속 통과하므로, 재설정의 목적이 사라진다.

외부 로그인 제공자를 함께 쓴다면 [OpenID Connect의 ID 토큰 검증](/pki/openid-connect/)과 패스키 등록을 같은 계정 테이블에 묶게 된다. 이때도 계정 연결 키는 이메일이 아니라 `(iss, sub)`나 서버가 만든 `user.id`처럼 바뀌지 않는 값을 쓴다.

## 흔한 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| challenge를 저장하지 않거나 쓴 뒤 지우지 않는다 | 라이브러리는 넘겨받은 challenge와 같은지만 본다. 예제에서 재전송이 py_webauthn을 통과했다 | 만료 시각과 함께 저장하고, 검증과 폐기를 한 트랜잭션으로 처리한다 |
| origin을 접두어나 포함 여부로 비교한다 | `https://example.com.evil.net` 같은 주소가 통과할 수 있다 | 허용 목록과 문자열 전체를 정확히 비교한다 |
| UV를 요구한다고 해 놓고 서버에서 UV 비트를 보지 않는다 | 옵션의 `userVerification`은 요청일 뿐이고, 응답은 UP만 켜진 채 올 수 있다 | 서버 검증에서 UV 비트를 확인한다 |
| signCount가 0이면 오류로 본다 | 동기화 패스키는 0을 계속 보낼 수 있다 | 둘 다 0이면 건너뛰고, 하나라도 0보다 크면 증가를 요구한다 |
| `user.id`에 이메일을 넣는다 | 이메일이 바뀌면 계정 연결이 어긋나고, 식별 정보가 인증기에 저장된다 | 서버가 만든 무작위 바이트를 쓴다 |
| `webcredentials` 없이 iOS에서 요청한다 | Apple 문서 기준 요청이 오류를 낸다 | entitlement와 apple-app-site-association을 함께 배포한다 |
| 복구를 이메일 링크 하나로 연다 | 계정 보안이 이메일 수준으로 내려간다 | 다른 패스키나 보안 키, 추가 확인을 요구한다 |
{: .compare}

## 정리

- 패스키는 discoverable WebAuthn 자격 증명이다. 서버는 공개 키만 저장하고, 로그인은 challenge에 대한 서명이다.
- 피싱 저항성은 브라우저가 적는 origin과 인증기가 넣는 rpIdHash에서 나온다. 서버는 두 값을 모두 정확히 비교한다.
- 로그인 서명은 authenticatorData + SHA-256(clientDataJSON)을 덮는다. UP·UV·BE·BS 플래그도 서명 안에 있어 조작하면 서명 검증에서 걸린다.
- challenge의 1회 사용은 서버의 책임이다. 예제에서 py_webauthn은 같은 challenge를 다시 받으면 재전송을 통과시켰다.
- 동기화 패스키는 BE·BS가 켜지고 signCount가 0일 수 있다. 0/0은 통과, 그 밖에는 증가를 요구한다.
- iOS는 `ASAuthorizationPlatformPublicKeyCredentialProvider`와 `webcredentials` associated domain으로 같은 바이트를 만들고, 서버 검증 코드는 웹과 같다.
{: .summary}

## 참고

- [W3C Web Authentication Level 3 (W3C Recommendation, 2026-08-25)](https://www.w3.org/TR/webauthn-3/)
- [W3C Web Authentication Level 4 (First Public Working Draft, 2026-09-15)](https://w3.org/TR/webauthn/)
- [W3C 발행 이력: Web Authentication Level 3](https://www.w3.org/standards/history/webauthn-3/)
- [W3C 소식: WebAuthn Level 3 Recommendation 발행](https://www.w3.org/news/2026/web-authentication-an-api-for-accessing-public-key-credentials-level-3-is-now-a-w3c-recommendation/)
- [FIDO Alliance: Passkeys](https://fidoalliance.org/passkeys/)
- [MDN: Authenticator data](https://developer.mozilla.org/en-US/docs/Web/API/Web_Authentication_API/Authenticator_data)
- [MDN: PublicKeyCredentialCreationOptions](https://developer.mozilla.org/en-US/docs/Web/API/PublicKeyCredentialCreationOptions)
- [MDN: AuthenticatorAssertionResponse.signature](https://developer.mozilla.org/en-US/docs/Web/API/AuthenticatorAssertionResponse/signature)
- [Apple: About the security of passkeys](https://support.apple.com/en-gb/102195)
- [Apple: Supporting passkeys](https://developer.apple.com/documentation/authenticationservices/supporting-passkeys)
- [Apple: ASAuthorizationPlatformPublicKeyCredentialProvider](https://developer.apple.com/documentation/authenticationservices/asauthorizationplatformpublickeycredentialprovider)
- [Apple: Supporting associated domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains)
- [Google 보안 블로그: Security of Passkeys in the Google Password Manager (2022)](https://security.googleblog.com/2022/10/SecurityofPasskeysintheGooglePasswordManager.html)
- [Google 블로그: Google 비밀번호 관리자 패스키 동기화 (2024년 9월)](https://blog.google/technology/safety-security/google-password-manager-passkeys-update-september-2024/)
- [PyPI: webauthn 3.0.1 (py_webauthn)](https://pypi.org/project/webauthn/)
