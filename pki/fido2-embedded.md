---
title: "FIDO2·CTAP과 임베디드 인증기: CBOR 명령부터 FDO 기기 온보딩까지"
description: "FIDO2의 CTAP 2.x 명령, CBOR 프레임, GetInfo·MakeCredential 응답과 authData, 전송 방식, 보안 요소와 인증 등급, IoT 기기 온보딩 규격 FDO의 소유권 바우처를 Python 예제로 만들고 검증합니다."
parent: "보안"
study_group: login
nav_order: 14.7
permalink: /pki/fido2-embedded/
date: 2026-12-17
first_written: 2026-12-17
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
seo:
  type: BlogPosting
tags: [PKI, FIDO2, CTAP, CBOR, 보안키, FDO, IoT]
---

# FIDO2·CTAP과 임베디드 인증기: CBOR 명령부터 FDO 기기 온보딩까지
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/e5320a2d-431e-471f-bd10-6b1905e36abe/artifact/8ab9a934-d365-4cfb-94e2-46a9784e93fb" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 20분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

[FIDO UAF와 U2F](/pki/fido-uaf/)에서 본 것처럼 FIDO의 기본 생각은 "개인 키는 인증기 밖으로 나가지 않는다"이다. FIDO2는 이 생각을 웹 표준으로 옮겼다. 2019년 3월 4일 W3C 발표문은 FIDO2를 W3C의 **WebAuthn**과 FIDO 얼라이언스의 **CTAP**(Client to Authenticator Protocol)의 조합이라고 설명한다.

- **WebAuthn** 웹 서버(RP)와 브라우저 사이의 약속. `navigator.credentials.create()`와 `get()`으로 등록과 로그인을 한다. 절차는 [패스키](/pki/passkey/) 글에서 다룬다.
- **CTAP** 브라우저·운영체제(플랫폼)와 인증기 사이의 약속. USB 보안 키나 휴대폰 같은 외부 인증기에 명령을 보내는 형식이다.
{: .card-grid}

이 글은 CTAP 쪽을 본다. 인증기에 들어가는 명령과 응답을 CBOR 바이트로 직접 만들고 읽은 뒤, 하드웨어 인증기를 만들 때 중요한 보안 요소와 인증 등급, 그리고 같은 FIDO 얼라이언스의 IoT 기기 온보딩 규격 **FDO**(FIDO Device Onboard)의 소유권 바우처를 확인한다.

## 계층으로 나눠 보기

```mermaid
flowchart LR
    RP["RP 서버"] <-->|"WebAuthn<br/>JSON·HTTPS"| B["브라우저·OS<br/>플랫폼"]
    B <-->|"CTAP2<br/>CBOR 명령"| T{"전송"}
    T -->|"USB HID"| K1["보안 키"]
    T -->|"NFC"| K2["카드·보안 키"]
    T -->|"BLE"| K3["블루투스 인증기"]
    T -->|"hybrid"| K4["휴대폰"]
    B --- K5["내장 인증기<br/>플랫폼 인증기"]
```

RP 서버는 CTAP을 보지 않는다. 서버가 받는 것은 브라우저가 전달한 authenticator data와 서명이다. CTAP은 플랫폼과 인증기 사이에서만 오간다. 그래서 같은 서버 코드로 USB 키, NFC 카드, 휴대폰을 모두 받을 수 있다.

## CTAP 버전

FIDO 규격 다운로드 페이지에서 본 CTAP 목록이다.

| 버전 | 상태 | 날짜 |
| --- | --- | --- |
| 2.0 | Proposed Standard | 2019-01-30 |
| 2.1 | Proposed Standard | 2021-06-15 |
| 2.2 | Proposed Standard | 2025-07-14 |
| 2.3 | Proposed Standard | 2026-02-26 |
| 2.3.1 | Working Draft (작업 초안) | 2026-05-29 |
{: .compare}

2026년 12월 기준 최신 제안 표준은 CTAP 2.3이다. 한 가지 눈여겨볼 점이 있다. 인증기는 `authenticatorGetInfo` 응답의 `versions`로 지원 버전을 알리는데, 2.3 검토 초안(2025-10-23) 본문이 나열한 값은 `FIDO_2_3`, `FIDO_2_1`, `FIDO_2_0`, `FIDO_2_1_PRE`, `U2F_V2`다. 같은 본문은 `FIDO_2_2`가 정의된 적이 없으니 넣으면 안 된다고 적는다. 2.2 기능을 구현했다고 `FIDO_2_2`를 광고하면 규격 밖의 값이 된다.

## CTAP2 프레임과 CBOR

CTAP2 요청은 **명령 1바이트 + CBOR 맵**, 응답은 **상태 1바이트 + CBOR 맵**이다. 상태 0x00(`CTAP2_OK`)이 성공이고 나머지는 오류다. 예를 들어 0x12(`CTAP2_ERR_INVALID_CBOR`)는 CBOR를 해석하지 못했다는 뜻이다.

CBOR(Concise Binary Object Representation)는 JSON과 비슷한 자료 구조를 바이트로 짧게 적는 형식이다. CTAP은 맵 키로 문자열 대신 작은 정수(0x01, 0x02 ...)를 써서 크기를 줄인다.

| 명령 | 바이트 | 하는 일 |
| --- | --- | --- |
| `authenticatorMakeCredential` | 0x01 | 새 자격 증명(키 쌍) 만들기 |
| `authenticatorGetAssertion` | 0x02 | 로그인 서명 |
| `authenticatorGetInfo` | 0x04 | 지원 버전·기능·옵션 알리기 |
| `authenticatorClientPIN` | 0x06 | PIN 설정·변경, PIN/UV 토큰 받기 |
| `authenticatorReset` | 0x07 | 초기화 |
| `authenticatorGetNextAssertion` | 0x08 | 자격 증명이 여럿일 때 다음 결과 |
| `authenticatorBioEnrollment` | 0x09 | 지문 등록 관리 |
| `authenticatorCredentialManagement` | 0x0A | 저장된 자격 증명 조회·삭제 |
| `authenticatorSelection` | 0x0B | 여러 인증기 중 하나 고르기 |
| `authenticatorLargeBlobs` | 0x0C | 자격 증명에 딸린 큰 데이터 |
| `authenticatorConfig` | 0x0D | 인증기 설정 |
{: .compare}

CTAP2는 **정규(canonical) CBOR**를 요구한다. 같은 값은 언제나 같은 바이트가 되도록 하는 규칙이다. CTAP 2.0 본문의 규칙을 줄이면 다음과 같다.

- **정수와 길이는 가장 짧은 형식** 0~23은 첫 바이트 하나로 쓴다.
- **맵 키 정렬** 주 타입 순, 그다음 짧은 키 먼저, 길이가 같으면 바이트 순.
- **길이를 미리 적는 형식만** 길이를 모르는 채 시작하는 형식은 쓰지 않는다.
- **태그 금지, 중복 키 금지** 맵과 배열의 중첩은 4단계까지.
{: .card-grid}

정수 키는 양수(주 타입 0)가 음수(주 타입 1)보다 앞에 온다. 그래서 COSE 공개 키 `{1, 3, -1, -2, -3}`는 이 순서로 적힌다. 문자열 키는 짧은 것이 먼저라 `"rk"`, `"up"`이 `"plat"`보다, `"plat"`이 `"clientPin"`보다 앞에 온다.

## 예제 실행

[전체 소스 다운로드](/assets/examples/pki/fido2-embedded.zip)를 풀고 `fido2-embedded` 폴더에서 실행한다. Python 3.13.18, cryptography 50.0.1, cbor2 6.3.0에서 확인했다. cbor2는 CBOR 인코딩·디코딩을 위해 추가로 설치했다.

```bash
python3 -m pip install -r requirements.txt
python3 ctap2_demo.py
python3 fdo_voucher_demo.py
```

`ctap2_demo.py`의 소프트웨어 인증기는 CTAP 맵 키 번호, 상태 바이트, authenticator data 배치, COSE 키 라벨, packed 증명 형식을 규격대로 따른다. USB HID 패킷 분할이나 채널 같은 전송 계층은 생략했다. 키와 인증서는 실행할 때마다 새로 만들고, AAGUID `0123456789abcdef0123456789abcdef`는 실제 제품이 아닌 예제용 값이다.

cbor2의 정규 인코딩이 CTAP 규칙과 같은 순서를 내는지 먼저 확인한다.

```text
cbor2 정규 인코딩 예: {'up':T,'rk':T,'plat':F} -> a362726bf5627570f564706c6174f4
```

`a3`은 항목 3개짜리 맵, `62 726b`는 2바이트 문자열 `"rk"`, `f5`는 true다. 입력은 `up`, `rk`, `plat` 순이었지만 출력은 `rk`, `up`, `plat` 순이다.

## authenticatorGetInfo 응답 읽기

플랫폼은 인증기를 처음 만나면 GetInfo(0x04)로 무엇을 할 수 있는지 묻는다. 명령은 바이트 하나뿐이다.

```text
== 1. authenticatorGetInfo (0x04) ==
응답 146바이트, status=0x00, CBOR 앞 16바이트=a80183684649444f5f325f3068464944
  0x01 versions: ['FIDO_2_0', 'FIDO_2_1', 'U2F_V2']
  0x02 extensions: ['credProtect', 'hmac-secret']
  0x03 aaguid: 0123456789abcdef0123456789abcdef
  0x04 options: {'rk': True, 'up': True, 'uv': False, 'plat': False, 'clientPin': True}
  0x05 maxMsgSize: 1200
  0x06 pinUvAuthProtocols: [2, 1]
  0x09 transports: ['usb', 'nfc']
  0x0A algorithms: [{'alg': -7, 'type': 'public-key'}]
정의되지 않은 versions 문자열: 없음
versions=['FIDO_2_2', 'FIDO_2_1'] 검사: 규격에 없는 값 ['FIDO_2_2']
```

CBOR 앞부분 `a8`은 항목 8개 맵, `01`은 키 1(`versions`), `83`은 원소 3개 배열, `68`은 8바이트 문자열이고 그 뒤가 `FIDO_2_0`의 ASCII다.

| 키 | 이름 | 뜻 |
| --- | --- | --- |
| 0x01 | `versions` | 지원 버전. 필수 |
| 0x02 | `extensions` | 지원 확장 |
| 0x03 | `aaguid` | 인증기 모델 ID 16바이트. 필수 |
| 0x04 | `options` | `rk`(저장형 자격 증명), `up`(사용자 존재), `uv`(내장 사용자 확인), `plat`(플랫폼 인증기), `clientPin` 등 |
| 0x05 | `maxMsgSize` | 받을 수 있는 최대 메시지 크기 |
| 0x06 | `pinUvAuthProtocols` | 지원 PIN/UV 프로토콜, 선호 순 |
| 0x09 | `transports` | 지원 전송 방식 |
| 0x0A | `algorithms` | 지원 서명 알고리즘 |
{: .compare}

2.3 검토 초안은 키를 0x1F(`authenticatorConfigCommands`)까지 정의한다. `firmwareVersion`(0x0E), `certifications`(0x13), `remainingDiscoverableCredentials`(0x14) 같은 키가 있어, 플랫폼은 인증기의 펌웨어 버전이나 인증 정보, 남은 저장 공간을 알 수 있다. `options`의 `clientPin`과 `uv`는 지원하지 않으면 아예 빠지고, 지원하면 현재 설정 여부를 true/false로 나타낸다.

## makeCredential 응답과 authData

`authenticatorMakeCredential`(0x01) 요청 키는 `clientDataHash`(0x01), `rp`(0x02), `user`(0x03), `pubKeyCredParams`(0x04), `excludeList`(0x05), `extensions`(0x06), `options`(0x07), `pinUvAuthParam`(0x08), `pinUvAuthProtocol`(0x09) 등이다. 응답 키는 `fmt`(0x01), `authData`(0x02), `attStmt`(0x03)가 기본이다.

```text
== 2. authenticatorMakeCredential (0x01) ==
요청 프레임 140바이트, 앞 8바이트=01a40158209018a5
응답 status=0x00, 키=[1, 2, 3] fmt=packed
authData 164바이트: rpIdHash 일치, flags=0x41(UP|AT), signCount=0
  aaguid=0123456789abcdef0123456789abcdef credentialId=32바이트 COSE 키=77바이트
  COSE 라벨: kty=2 alg=-7 crv=1 x=32바이트 y=32바이트
packed 증명 검증: 성공
```

요청 프레임 앞의 `01`은 명령, `a4`는 항목 4개 맵, `01 5820`은 키 1에 32바이트 바이트열(`clientDataHash`)이 이어진다는 뜻이다.

authenticator data(authData)는 CBOR가 아니라 고정 배치의 바이트열이다.

1. **rpIdHash 32바이트** RP ID의 SHA-256. 서버의 RP ID 해시와 같은가
   - 아니오: 거부 (다른 사이트용 자격 증명)
2. **flags 1바이트** UP 0x01, UV 0x04, BE 0x08, BS 0x10, AT 0x40, ED 0x80
3. **signCount 4바이트** big-endian
4. **AT 비트가 켜졌나?**
   - 예: aaguid 16, 자격 증명 ID 길이 2(big-endian), 자격 증명 ID, COSE 공개 키를 읽는다
   - 아니오: 37바이트에서 끝 (로그인 응답은 보통 여기서 끝)
5. **ED 비트가 켜졌나?**
   - 예: 확장 출력 CBOR 맵을 읽는다
   - 아니오: 끝
{: .logic-flow data-title="authData를 읽는 순서"}

{% include viz/bars.html title="makeCredential authData 164바이트의 구성" data="COSE 키:77|rpIdHash:32|자격 증명 ID:32|aaguid:16|signCount:4|ID 길이:2|flags:1" unit="바이트" note="ctap2_demo.py 실행 결과, ES256 키와 32바이트 자격 증명 ID 기준" %}

- **37바이트** 로그인(getAssertion) authData. rpIdHash 32 + flags 1 + signCount 4
- **164바이트** 등록(makeCredential) authData. 37 + aaguid 16 + 길이 2 + ID 32 + COSE 키 77
- **77바이트** ES256 COSE 공개 키. x, y 각 32바이트와 라벨들
{: .stat-grid}

COSE 공개 키는 RFC 9052·9053의 라벨을 쓴다. `1`(kty)=2는 EC2, `3`(alg)=-7은 ES256, `-1`(crv)=1은 P-256, `-2`와 `-3`은 x, y 좌표다. 길이 앞자리가 없으므로 CBOR 항목 하나를 끝까지 읽어야 어디서 끝나는지 안다.

`fmt`가 `packed`인 증명은 `attStmt`에 `alg`, `sig`, `x5c`를 담고, 증명 키로 `authData || clientDataHash`에 서명한다. 예제의 검증 함수는 증명 인증서의 OU가 `Authenticator Attestation`인지, AAGUID 확장(OID 1.3.6.1.4.1.45724.1.1.4)이 critical이 아니고 authData의 aaguid와 같은지 확인한다. 이 확인 항목은 Yubico의 python-fido2 구현이 packed 증명을 검증하는 방식을 참고했다. 등록된 키로는 로그인 서명도 확인된다.

```text
== 3. authenticatorGetAssertion (0x02) ==
authData 37바이트 flags=UP signCount=1 서명 검증: 성공
```

```text
== 4. 실패 사례 ==
다른 rpId로 검증: rpIdHash 불일치
authData의 UV 비트를 몰래 켬: packed 증명 서명 검증 실패
키 순서가 틀린 CBOR 판정: status 0x12: 정규 CBOR가 아니다 (키 순서·길이 형식)
그 CBOR로 makeCredential: status=0x12
```

UV 비트 사례는 중간에서 "지문 확인을 했다"고 플래그만 바꾼 경우다. flags는 서명 대상인 authData 안에 있으므로 한 비트만 바뀌어도 서명이 맞지 않는다. 마지막 두 줄은 `{2:"b", 1:"a"}`처럼 키 순서가 틀린 CBOR를 보낸 경우다. 해석은 되지만 정규 인코딩과 바이트가 달라 인증기가 0x12로 거부한다.

## PIN/UV 인증과 자격 증명 관리

보안 키에 PIN을 걸면, 플랫폼은 PIN을 받아 인증기에 확인을 맡긴다. CTAP 2.3 검토 초안 기준으로 정리하면 다음과 같다.

1. **PIN 입력** 최소 4개 코드 포인트, UTF-8로 최대 63바이트, 유니코드 정규화 NFC
2. **암호화 전송** `authenticatorClientPIN`으로 PIN을 암호화해 보낸다
3. **토큰 받기** 확인되면 인증기가 pinUvAuthToken을 준다
4. **명령에 증명 붙이기** makeCredential의 `pinUvAuthParam`(0x08)과 `pinUvAuthProtocol`(0x09)
{: .flow}

PIN/UV 인증 프로토콜은 One과 Two 두 가지가 정의돼 있고, 각각 자기 토큰을 따로 둔다. 인증기는 지원하는 프로토콜을 GetInfo의 `pinUvAuthProtocols`에 선호 순으로 적는다. 예제의 `[2, 1]`은 Two를 먼저 쓰라는 뜻이다. 토큰은 쓸 수 있는 시간에 제한이 있고, 초안에 적힌 초깃값은 USB 30초, NFC 19.8초, BLE 30초다. 인증기는 이보다 짧게 잡을 수 있다.

`authenticatorCredentialManagement`(0x0A)는 인증기에 저장된 discoverable 자격 증명(사용자 이름 입력 없이 고를 수 있는 자격 증명)을 조회하고 지우는 명령이다. 저장 공간이 한정된 보안 키에서 오래된 자격 증명을 정리할 때 쓴다.

## 전송 방식

| 전송 | 쓰임 | 이 글에서 확인한 것 |
| --- | --- | --- |
| USB HID | 꽂는 보안 키 | CTAP2 명령은 `CTAPHID_CBOR`(0x10)로 감싼다 |
| NFC | 카드형·키형 보안 키를 대는 방식 | 규격에 전송 방식으로 정의돼 있다 |
| BLE | 블루투스 인증기 | 규격에 전송 방식으로 정의돼 있다 |
| hybrid | 휴대폰을 근처 컴퓨터의 인증기로 | CTAP 2.3 11.5절. 2022년 패스키 발표의 "휴대폰으로 근처 기기 로그인 승인" |
{: .compare}

GetInfo의 `transports` 값은 WebAuthn의 `AuthenticatorTransport` 값을 쓴다. 규격은 플랫폼이 모르는 값을 만나도 견뎌야 한다고 적는다.

## 임베디드·하드웨어 인증기

소프트웨어 인증기와 하드웨어 인증기는 같은 CTAP 메시지를 낸다. 차이는 키가 어디에 있고, 그것을 누가 보증하느냐다.

- **보안 요소(Secure Element)** 스마트카드와 같은 계열의 전용 칩. 개인 키를 칩 밖으로 내보내지 않고 칩 안에서 서명한다. 물리적 탐침, 오류 주입, 부채널 분석을 견디도록 설계한다.
- **증명(attestation)** 제조 때 모델별 증명 키와 인증서를 넣는다. 서버는 packed 증명의 x5c와 AAGUID, 메타데이터 서비스(MDS)로 "어느 모델에서 만든 키인가"를 확인한다.
- **카운터와 사용자 확인** signCount, 터치 버튼(UP), 지문 센서나 PIN(UV)을 칩과 펌웨어가 함께 지킨다.
{: .card-grid}

FIDO 얼라이언스는 인증기의 보안 수준을 등급으로 인증한다. 인증 등급 설명 페이지(2026-05-19)의 내용이다.

| 등급 | 형태 | 막는 공격 | 평가 |
| --- | --- | --- | --- |
| L1 | 소프트웨어 또는 하드웨어 | 피싱·재전송 같은 대규모 원격 공격의 기본 방어 | FIDO 보안 사무국 검토 |
| L1+ | 소프트웨어 | 화이트박스 암호, 위변조 방지 같은 소프트웨어 기법으로 대규모 소프트웨어 공격 방어 강화 | 인증 시험소의 취약점 시험 |
| L2 | 하드웨어 | 허용 목록의 제한 실행 환경(ROE)으로 OS와 격리, 악성 코드 방어 | 인증 시험소의 문서 검토 |
| L3 | 하드웨어 | 원격 공격 + 탐침·기본 오류 주입·부채널 같은 물리 공격 | GlobalPlatform TEE 보호 프로파일 또는 CC 인증 보안 요소, 시험소 취약점 시험과 제3자 평가 |
| L3+ | 하드웨어 | 침투형 하드웨어 공격을 견디는 스마트카드급 보안 요소 | CC 인증(Java Card, IC 플랫폼 등 보호 프로파일), 시험소 취약점 시험과 제3자 평가 |
{: .compare}

등급은 누적된다. 상위 등급은 하위 등급의 요구 사항을 모두 포함한다. 한편 메타데이터 서비스 규격의 상태 값에는 `FIDO_CERTIFIED_L2plus`도 있지만, 인증 등급 페이지에는 L2+가 나오지 않는다. 서버 정책에서 등급을 조건으로 쓸 때는 MDS 상태 보고의 값을 그대로 확인하는 편이 정확하다.

## FDO: IoT 기기를 안전하게 처음 연결하기

공장에서 만든 센서나 게이트웨이를 현장에 설치하면, 기기는 "누구의 서버에 붙어야 하는가"를 알아야 한다. 공장에서 고객 서버 주소와 비밀을 미리 넣으면 기기를 고객별로 따로 만들어야 한다. FDO는 이 결정을 설치 시점으로 미룬다. 2021년 4월 20일 발표문은 기업이 기기를 설치할 때 어느 클라우드 플랫폼에 붙일지 고를 수 있어, 한 가지 제품으로 여러 플랫폼에 온보딩할 수 있다고 설명한다.

다운로드 페이지에서 본 최신 규격은 **FDO 2.0**(2026년 4월 2일 제안 표준)이다. 같은 페이지의 1.1 링크는 2.0 문서와 같은 주소를 가리켰다. 2.0 본문이 밝힌 1.1 대비 변경점에는 기능 플래그와 버전 협상, 대리 소유자(Delegate) 지원, 양자 내성 암호를 위해 메시지 길이 필드를 16비트에서 더 큰 정수로 넓힌 것, EPID 지원 중단이 있다. 메시지는 CBOR(결정적 인코딩), 서명은 COSE를 쓴다.

```mermaid
sequenceDiagram
    participant M as 제조사
    participant D as 기기
    participant O as 소유자 서버
    participant R as 랑데부 서버
    M->>D: DI 단계, GUID와 자격 증명, 제조사 키 해시
    M->>O: 소유권 바우처 (판매 경로를 따라 확장)
    O->>R: TO0, GUID 소유 증명과 내 주소 등록
    D->>R: TO1, 내 GUID의 소유자 주소 요청
    R->>D: 소유자 주소
    D->>O: TO2, 서로 인증과 바우처 검증
    O->>D: 새 자격 증명, 관리 서비스 정보
```

- **DI**(Device Initialize) 공장에서 기기에 GUID와 자격 증명을 넣는다. 규격에서 비규범으로 둔 단계다.
- **TO0** 소유자가 랑데부 서버에 "이 GUID는 내 것"을 증명하고 자기 주소를 일정 기간 등록한다.
- **TO1** 기기가 랑데부 서버에 물어 소유자 주소를 받는다. 등록이 없으면 무작위 간격으로 다시 묻는다.
- **TO2** 기기가 소유자에게 직접 연결해 서로 인증하고, 소유자가 기기 자격 증명을 새것으로 바꾼 뒤 관리 정보를 넘긴다.
{: .card-grid}

랑데부 서버는 GUID와 주소를 이어 줄 뿐, 온보딩 데이터를 나르지 않고 소유권 이전을 허가할 권한도 없다. 신뢰의 근거는 **소유권 바우처**다. 바우처는 서명된 공개 키의 사슬이다. 첫 항목의 키는 제조사 키이고, 기기는 그 키의 해시만 갖고 있다. 각 항목은 다음 소유자의 공개 키를 담고 직전 소유자 키로 서명되며, 마지막 항목의 키가 현재 소유자 키다.

```mermaid
flowchart LR
    H["헤더<br/>GUID·제조사 키"] --> E0["항목 0<br/>유통사 키<br/>제조사가 서명"]
    E0 --> E1["항목 1<br/>소유자 키<br/>유통사가 서명"]
    E1 --> P["TO2<br/>소유자가 nonce 서명"]
    DV["기기<br/>제조사 키 해시"] -.->|"대조"| H
```

1. **헤더의 제조사 키 해시가 기기에 저장된 값과 같나?**
   - 아니오: 거부
2. **각 항목이 이전 항목(첫 항목은 헤더)의 해시를 담고 있나?**
   - 아니오: 거부 (사슬 끊김)
3. **각 항목이 직전 소유자 키로 서명됐나?**
   - 아니오: 거부
4. **마지막 항목의 키로 소유자가 nonce에 서명할 수 있나?**
   - 아니오: 거부 (바우처만 훔친 경우)
   - 예: 이 소유자에게 온보딩한다
{: .logic-flow data-title="기기의 소유권 바우처 검증 (단순화)"}

## 소유권 바우처 예제

`fdo_voucher_demo.py`는 이 사슬 개념만 재현한 **단순화 예제**다. 실제 FDO 바우처의 OVHeader, OVHeaderHMac, OVDevCertChain, OVEntries와 COSE_Sign1 형식을 따르지 않는다. 각 항목은 이전 항목 해시, 헤더 해시, 다음 소유자 공개 키를 CBOR로 묶고 ECDSA P-256으로 서명한다. DI·TO0·TO1·TO2의 네트워크 메시지도 구현하지 않았다.

```python
def extend(voucher: dict, current_owner_key, next_owner_pub: bytes) -> None:
    prev = voucher["entries"][-1]["payload"] if voucher["entries"] else voucher["header"]
    payload = cbor2.dumps({"hashPrevEntry": sha256(prev), "hashHeader": sha256(voucher["header"]),
                           "nextPubKey": next_owner_pub}, canonical=True)
    sig = current_owner_key.sign(payload, ec.ECDSA(hashes.SHA256()))
    voucher["entries"].append({"payload": payload, "sig": sig})
```

```text
== 1. 바우처 만들기 ==
헤더 153바이트, 항목 2개
  항목 0: payload 172바이트, 서명자=제조사
  항목 1: payload 172바이트, 서명자=유통사

== 2. 기기의 검증 (TO2 일부) ==
사슬 검증: 성공, 마지막 키 = 최종 소유자 키: True
소유자 nonce 서명 증명: True
유통사가 소유자 행세: False

== 3. 실패 사례 ==
마지막 항목의 소유자 키를 공격자 키로 교체: 항목 1: 직전 소유자 키로 서명되지 않았다
공격자가 자기 키로 항목 추가: 항목 1: 직전 소유자 키로 서명되지 않았다
첫 항목을 빼고 둘째 항목만 제출: 항목 0: 이전 항목 해시가 맞지 않는다 (사슬 끊김)
다른 제조사 키로 만든 바우처: 헤더의 제조사 키가 기기에 저장된 해시와 다르다
```

유통사는 바우처를 넘긴 뒤에도 사본을 갖고 있지만, 마지막 키의 개인 키가 없으므로 nonce 서명에서 걸린다. 바우처는 공개돼도 되는 문서이고, 소유권의 실체는 마지막 키의 개인 키다.

서명 사슬로 막지 못하는 경우도 있다.

```text
== 4. 서명만으로 막을 수 없는 것: 이중 확장 ==
구매자 A의 바우처 검증: True, 구매자 B의 바우처 검증: True
서명 사슬 검사만으로는 두 바우처를 구별할 수 없다.
```

유통사가 같은 기기의 바우처를 두 구매자에게 각각 확장해 주면, 두 바우처 모두 수학적으로 유효하다. FIDO 얼라이언스는 이 문제를 다루는 App Note 1(소유권 바우처 이중 확장 취약점 안내, 2023-03-06)을 따로 냈다. 바우처를 주고받는 절차와 거래 상대의 신뢰를 함께 관리해야 한다는 뜻이다.

## 흔한 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| GetInfo `versions`에 `FIDO_2_2`를 넣는다 | 2.3 본문은 이 값이 정의된 적 없다고 적는다 | 지원 기능에 맞는 정의된 값(`FIDO_2_1`, `FIDO_2_3` 등)만 쓴다 |
| CBOR를 일반 인코더 기본값으로 만든다 | 키 순서·길이 형식이 달라 인증기가 0x12로 거부할 수 있다 | 정규 인코딩 옵션을 켜고, 받은 쪽에서도 재인코딩 비교로 확인한다 |
| COSE 키의 끝을 길이 필드로 찾으려 한다 | authData의 COSE 키에는 길이 앞자리가 없다 | CBOR 항목 하나를 디코딩해 소비한 바이트 수로 다음 위치를 찾는다 |
| authData의 flags를 서명 검증 전에 믿는다 | UV 비트는 쉽게 바꿀 수 있다 | 서명을 먼저 확인하고, 그 뒤에 UP·UV를 정책에 대조한다 |
| AAGUID만 보고 하드웨어 등급을 판단한다 | AAGUID는 증명 서명이 검증될 때만 의미가 있다 | 증명 인증서 체인, MDS 상태 보고, 인증 등급을 함께 본다 |
| 예제나 시험용 AAGUID를 제품에 그대로 쓴다 | 다른 모델과 겹치면 서버의 정책이 엉뚱하게 적용된다 | 제조사가 모델마다 고유한 AAGUID를 정한다 |
| FDO 바우처를 비밀 문서처럼 다룬다 | 바우처는 공개 키 사슬이라 유출 자체로 소유권이 넘어가지 않는다 | 마지막 소유자 개인 키를 보호하고, 이중 확장을 막는 절차를 둔다 |
{: .compare}

## 정리

- FIDO2는 WebAuthn(서버·브라우저)과 CTAP(플랫폼·인증기)의 조합이다. 서버는 CTAP을 직접 보지 않는다.
- CTAP2 프레임은 명령·상태 1바이트 + 정규 CBOR 맵이며, 맵 키는 작은 정수다. 최신 제안 표준은 CTAP 2.3(2026-02-26)이다.
- GetInfo는 버전, AAGUID, 옵션, PIN/UV 프로토콜, 전송, 알고리즘을 알린다. `FIDO_2_2`는 정의된 버전 값이 아니다.
- authData는 rpIdHash 32 + flags 1 + signCount 4에, 등록 때는 aaguid·자격 증명 ID·COSE 키가 붙는다. 서명은 `authData || clientDataHash`에 대해 검증한다.
- 하드웨어 인증기의 보증 수준은 보안 요소와 증명, FIDO 인증 등급(L1~L3+)과 MDS로 확인한다.
- FDO는 설치 시점에 소유자를 정하는 IoT 온보딩 규격이며, 소유권 바우처는 소유자 키를 차례로 서명한 사슬이다.
{: .summary}

## 참고

- [FIDO 규격 다운로드 페이지 (CTAP·MDS 버전 목록)](https://fidoalliance.org/specifications/download/)
- [Client to Authenticator Protocol (CTAP) 2.3, Proposed Standard 2026-02-26](https://fidoalliance.org/specs/fido-v2.3-ps-20260226/fido-client-to-authenticator-protocol-v2.3-ps-20260226.html)
- [CTAP 2.3 Review Draft 2025-10-23 (PDF, GetInfo 키와 versions 값)](https://fidoalliance.org/specs/fido-v2.3-rd-20251023/fido-client-to-authenticator-protocol-v2.3-rd-20251023.pdf)
- [CTAP 2.0, Proposed Standard 2019-01-30 (정규 CBOR, 상태 코드)](https://fidoalliance.org/specs/fido-v2.0-ps-20190130/fido-client-to-authenticator-protocol-v2.0-ps-20190130.html)
- [MDN: Authenticator data](https://developer.mozilla.org/en-US/docs/Web/API/Web_Authentication_API/Authenticator_data)
- [RFC 9052: COSE 구조](https://www.rfc-editor.org/rfc/rfc9052.html)
- [RFC 9053: COSE 알고리즘](https://www.rfc-editor.org/rfc/rfc9053.html)
- [python-fido2: packed 증명 검증 코드](https://developers.yubico.com/python-fido2/API_Documentation/_modules/fido2/attestation/packed.html)
- [FIDO 인증 등급 설명 (Security Certification: Authenticator Security Levels)](https://fidoalliance.org/security-certification-authenticator-security-levels/)
- [FIDO Authenticator Security Levels 페이지](https://fidoalliance.org/security-certification/authenticator-certification-levels/)
- [FIDO Metadata Service v3.1.1](https://fidoalliance.org/specs/mds/fido-metadata-service-v3.1.1-ps-20260105.html)
- [FDO 규격 다운로드 페이지](https://fidoalliance.org/specifications/download-iot-specifications/)
- [FIDO Device Onboard 2.0, Proposed Standard 2026-04-02](https://fidoalliance.org/specs/FDO/FIDO-Device-Onboard-PS-v2.0-20260402/FIDO-Device-Onboard-PS-v2.0-20260402.html)
- [FIDO 얼라이언스 보도자료: FDO 발표 (2021-04-20)](https://fidoalliance.org/fido-alliance-creates-new-onboarding-standard-to-secure-internet-of-things-iot/)
- [W3C 보도자료: WebAuthn 권고안과 FIDO2 (2019-03-04)](https://w3.org/press-releases/2019/webauthn)
- [Apple Newsroom: 패스키 지원 확대 발표 (2022-05-05)](https://www.apple.com/newsroom/2022/05/apple-google-and-microsoft-commit-to-expanded-support-for-fido-standard/)
