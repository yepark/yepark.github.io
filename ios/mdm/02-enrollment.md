---
title: "MDM 구조와 등록: 통신 흐름, 프로파일, ADE(DEP), 사용자 등록"
description: "Apple MDM의 구성 요소(MDM 서버, APNs, 기기의 MDM 클라이언트, ABM)와 푸시로 깨우고 기기가 명령을 가져가는 통신 흐름, 체크인·명령 엔드포인트, 인증서 세 종류를 먼저 보고, 기기가 MDM 서버에 처음 연결되는 방법을 프로파일 수동 등록, ABM과 ADE(예전 DEP) 자동 등록, 계정 기반 등록과 BYOD 사용자 등록으로 나눠 설명합니다. DEP API와 등록 프로파일의 구조도 다룹니다."
parent: Apple MDM
grand_parent: iOS
nav_order: 1
permalink: /ios/mdm/enrollment/
date: 2026-11-27
first_written: 2026-11-27
last_modified_at: 2026-12-24
last_modified_date: 2026-12-24
seo:
  type: BlogPosting
tags: [iOS, MDM, ADE, DEP, ABM, User-Enrollment]
redirect_from:
  - /ios/mdm/architecture/
---

# MDM 등록: 프로파일, ADE(DEP), 사용자 등록
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/59741a5c-97fd-4ca2-b6bb-5c42205e5678/artifact/d6627d6e-341b-4d47-98ef-513f7e7c724a" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 16분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

**등록(enrollment)**은 기기가 특정 MDM 서버를 "나를 관리하는 서버"로 받아들이는 과정이다. 등록이 끝나면 기기에는 서버 주소, 푸시 토픽, 기기 ID 인증서가 남고, 서버에는 기기의 푸시 토큰이 저장된다. 그 뒤로는 아래 [통신 흐름](#통신-흐름-깨우고-가져간다)대로 명령을 주고받는다.

등록 방법은 기기 소유와 상황에 따라 네 가지다.

| 방법 | 대상 | 사용자가 하는 일 | 감독 모드 | 사용자가 관리 해제 |
| --- | --- | --- | --- | --- |
| 프로파일 수동 등록 | 기관 소유 기기를 나중에 등록 | 프로파일 내려받아 설치 | 아니오 | 가능 |
| ADE (예전 DEP) | ABM에 등록된 기관 소유 기기 | 전원 켜고 설정 진행 | 예 | 막을 수 있음 |
| 계정 기반 기기 등록 | 기관 소유 기기, 설정 앱에서 시작 | 관리형 Apple 계정으로 로그인 | 아니오 | 가능 |
| 사용자 등록 (BYOD) | 개인 소유 기기 | 관리형 Apple 계정으로 로그인 | 아니오 | 언제든 가능 |
{: .compare}

## 구성 요소


| 구성 요소 | 역할 |
| --- | --- |
| MDM 서버 | 기기 목록, 정책, 명령 대기열을 관리한다. 기관이 직접 운영하거나 Jamf, Intune, Kandji 같은 상용 제품을 쓴다 |
| APNs | 서버가 기기를 깨우는 통로. 서버는 Apple의 APNs에 푸시를 요청하고, APNs가 기기에 전달한다 |
| 기기의 MDM 클라이언트 | 운영체제에 내장된 관리 기능(macOS에서는 `mdmclient` 프로세스). 푸시를 받으면 서버에 접속해 명령을 처리한다 |
| ABM / ASM | 기관이 소유한 기기의 일련번호를 어느 MDM 서버에 배정할지 정하고, 앱 라이선스를 관리하는 Apple 포털 |
| Apple 서버들 | 기기 활성화, 자동 등록 정보 제공, 앱 라이선스 API 등 |

## 통신 흐름: 깨우고, 가져간다


```mermaid
sequenceDiagram
    participant S as MDM 서버
    participant A as APNs
    participant D as 기기
    S->>A: 푸시 요청 (기기 토큰, PushMagic)
    A->>D: MDM 푸시 전달
    D->>S: PUT /connect  {Status: Idle}
    S-->>D: 명령 plist (CommandUUID, RequestType)
    D->>S: PUT /connect  {Status: Acknowledged, 결과}
    S-->>D: 다음 명령 또는 빈 응답(끝)
```

1. 서버에 기기로 보낼 명령이 생기면, 명령을 대기열에 넣고 APNs에 푸시를 요청한다.
2. 푸시에는 명령 내용이 들어 있지 않다. 기기가 등록할 때 알려 준 `PushMagic`이라는 값만 담긴다. APNs는 전달을 보장하지 않으므로 중요한 정보를 푸시에 싣지 않는다.
3. 푸시를 받은 기기는 등록 때 받은 서버 주소(ServerURL)에 접속해 "지금 한가하다(`Idle`)"고 알린다.
4. 서버는 응답으로 대기열의 첫 명령을 보낸다.
5. 기기는 명령을 실행하고 결과를 다시 같은 주소로 보낸다. 서버는 응답으로 다음 명령을 보낸다.
6. 대기열이 비면 서버는 빈 응답을 보내고 연결이 끝난다.

푸시가 늦거나 유실돼도 기기는 주기적으로, 그리고 네트워크 변화나 재부팅 같은 계기에 스스로 서버에 접속하므로 명령은 결국 전달된다. 다만 "즉시"는 보장되지 않는다. 기기가 꺼져 있거나 비행기 모드면 다음 접속까지 기다린다.

## 두 개의 엔드포인트


MDM 서버는 기기용 주소를 두 개 둔다. 둘을 같은 URL로 써도 되지만 역할은 다르다.

| 엔드포인트 | 등록 프로파일의 키 | 주고받는 것 |
| --- | --- | --- |
| 체크인(Check-in) | `CheckInURL` | 등록·토큰 갱신·탈퇴 같은 기기 상태 변화 알림 |
| 명령(Connect) | `ServerURL` | 명령 받기와 결과 보고 |

체크인 메시지는 `MessageType`으로 구분한다.

| MessageType | 언제 | 서버가 저장할 것 |
| --- | --- | --- |
| `Authenticate` | 등록을 시작할 때 | 기기 UDID, 일련번호, 모델 |
| `TokenUpdate` | 등록 직후와 푸시 토큰이 바뀔 때 | 푸시 토큰(`Token`), `PushMagic`, 암호 해제용 `UnlockToken` |
| `CheckOut` | 관리 프로파일이 제거될 때(설정한 경우) | 기기를 관리 해제 상태로 표시 |
| `DeclarativeManagement` | DDM을 쓸 때 | 선언 동기화 요청 ([3편]({{ '/ios/mdm/ddm/' | relative_url }})) |

`TokenUpdate`를 받기 전에는 푸시를 보낼 수 없다. 등록이 끝났는데 명령이 안 간다면 먼저 이 메시지를 받아 저장했는지 확인한다.

## 메시지 형식


기기와 서버는 JSON이 아니라 Apple의 **property list(plist)** XML을 주고받는다. 서버가 보내는 명령은 이런 모양이다.

```xml
<plist version="1.0">
<dict>
  <key>CommandUUID</key>
  <string>0001-DEVINFO</string>
  <key>Command</key>
  <dict>
    <key>RequestType</key>
    <string>DeviceInformation</string>
    <key>Queries</key>
    <array>
      <string>DeviceName</string>
      <string>OSVersion</string>
      <string>IsSupervised</string>
    </array>
  </dict>
</dict>
</plist>
```

기기는 같은 `CommandUUID`와 처리 결과(`Status`)를 담아 응답한다.

| Status | 뜻 | 서버가 할 일 |
| --- | --- | --- |
| `Acknowledged` | 성공 | 결과 저장, 다음 명령 전송 |
| `Error` | 실패. `ErrorChain`에 원인 | 기록하고 재시도 여부 판단 |
| `CommandFormatError` | 명령 형식이 잘못됨 | 서버 버그. 재시도해도 같다 |
| `NotNow` | 지금은 처리할 수 없음(예: 기기가 잠겨 있음) | 대기열에 남겨 두고 나중에 다시 |
| `Idle` | 할 일 달라는 신호 | 대기열의 명령 전송 |

## 인증서 세 종류


MDM은 인증서가 많이 나와서 처음에 헷갈린다. 역할별로 셋이다.

| 인증서 | 누가 갖나 | 용도 | 유효 기간 |
| --- | --- | --- | --- |
| APNs MDM 푸시 인증서 | MDM 서버 | APNs에 "이 서버가 이 토픽으로 푸시할 자격이 있다"를 증명 | 1년, 갱신 필요 |
| 기기 ID 인증서 | 각 기기 | 기기가 서버에 접속할 때 자신을 증명하는 클라이언트 인증서 | 서버가 정함 |
| 서버 TLS 인증서 | MDM 서버 | 일반 HTTPS 서버 인증서 | 일반 TLS와 같음 |
{: .compare}

**APNs MDM 푸시 인증서**는 일반 앱 푸시 인증서와 다르다. MDM 제품 개발사(벤더)가 Apple에서 받은 서명 권한으로 고객의 인증서 요청(CSR)에 서명해 주고, 고객 기관은 그 서명된 요청을 [Apple Push Certificates Portal](https://identity.apple.com/pushcert/)에 올려 인증서를 받는다. 인증서 안의 토픽(`com.apple.mgmt.External.<UUID>`)이 등록 프로파일의 `Topic`과 같아야 한다.

이 인증서는 **반드시 처음 만든 Apple 계정으로 갱신**해야 한다. 새로 발급받으면 토픽이 바뀌어, 이미 등록된 모든 기기에 푸시를 보낼 수 없게 되고 기기를 전부 다시 등록해야 한다. [Apple MDM 신청 방법의 갱신 달력]({{ '/ios/mdm/apply/' | relative_url }}#갱신-달력)에서 운영 관점으로 다시 다룬다.

**기기 ID 인증서**는 등록할 때 기기가 SCEP나 ACME 프로토콜로 서버에서 발급받거나, 등록 프로파일 안에 PKCS #12로 넣어 준다. 이후 모든 체크인·명령 요청은 이 인증서로 TLS 클라이언트 인증을 하거나 요청 본문에 서명(`Mdm-Signature` 헤더)한다. 서버는 이 인증서로 "이 요청이 정말 등록된 그 기기에서 왔는가"를 확인한다.

## 등록 프로파일의 구조


어떤 방법이든 결국 기기에는 **등록 프로파일**이 설치된다. 핵심은 `com.apple.mdm` 페이로드다.

```xml
<dict>
  <key>PayloadType</key>
  <string>com.apple.mdm</string>
  <key>ServerURL</key>
  <string>https://mdm.example.com/mdm/connect</string>
  <key>CheckInURL</key>
  <string>https://mdm.example.com/mdm/checkin</string>
  <key>Topic</key>
  <string>com.apple.mgmt.External.00000000-0000-0000-0000-000000000000</string>
  <key>IdentityCertificateUUID</key>
  <string>8A7B2C3D-0000-4000-8000-000000000002</string>
  <key>AccessRights</key>
  <integer>8191</integer>
  <key>CheckOutWhenRemoved</key>
  <true/>
  <key>SignMessage</key>
  <true/>
  <!-- PayloadIdentifier, PayloadUUID, PayloadVersion 생략 -->
</dict>
```

| 키 | 뜻 |
| --- | --- |
| `ServerURL` | 명령을 주고받는 주소 |
| `CheckInURL` | 등록·토큰 갱신·탈퇴를 알리는 주소 |
| `Topic` | APNs 푸시 인증서의 토픽. 다르면 푸시가 오지 않는다 |
| `IdentityCertificateUUID` | 같은 프로파일 안의 어떤 인증서 페이로드를 기기 ID로 쓸지 |
| `AccessRights` | 서버에 허용할 권한의 비트 합. 8191은 모든 권한 |
| `CheckOutWhenRemoved` | 사용자가 프로파일을 지우면 서버에 `CheckOut`을 보낼지 |
| `SignMessage` | 요청 본문에 기기 ID 인증서로 서명해 `Mdm-Signature` 헤더로 보낼지 |

같은 프로파일 안에 기기 ID 인증서를 발급받는 SCEP 페이로드(`com.apple.security.scep`)나 ACME 페이로드(`com.apple.security.acme`)를 함께 넣는다. **SCEP**(Simple Certificate Enrollment Protocol)와 **ACME**(Automatic Certificate Management Environment)는 기기가 키 쌍을 직접 만들고 공개 키만 보내 인증서를 받는 프로토콜이다. 개인 키가 기기 밖으로 나가지 않는다는 점에서, 서버가 만든 PKCS #12 파일을 넣어 주는 방식보다 안전하다. ACME는 iOS 16부터 쓸 수 있고, 키를 Secure Enclave에 만들고 그 사실을 Apple이 증명하는 하드웨어 증명(attestation)도 지원한다.

## 1. 프로파일 수동 등록


가장 단순한 방법이다. 사용자가 Safari로 등록 페이지에 접속해 프로파일을 내려받고, 설정 앱에서 설치한다.

1. 사용자가 사내 등록 페이지에 로그인한다.
2. 서버가 그 사용자에게 맞춘 등록 프로파일(일회용 SCEP challenge 포함)을 내려준다.
3. 설정 > 일반 > VPN 및 기기 관리에서 프로파일을 설치한다.
4. 기기가 SCEP로 기기 ID 인증서를 받고, `CheckInURL`로 `Authenticate`, `TokenUpdate`를 보낸다.
{: .steps}

이 방법으로는 **감독 모드가 되지 않고**, 사용자가 언제든 프로파일을 지워 관리에서 벗어날 수 있다. 등록 프로파일은 [PKCS #7]({{ '/pki/pkcs7/' | relative_url }}) 형식으로 서명해 두면 설치 화면에 "확인됨"이 표시되어 사용자가 신뢰하기 쉽다.

## 2. ADE: 상자를 뜯고 켜면 등록된다


**ADE(Automated Device Enrollment)**는 예전에 **DEP(Device Enrollment Program)**라고 불렀다. 지금도 API와 문서 곳곳에 DEP라는 이름이 남아 있다.

### 무엇이 다른가

ADE로 배정된 기기는 처음 켜서 설정 지원(Setup Assistant)을 진행하는 도중, Apple 서버에서 "이 기기는 이 기관의 MDM 서버로 등록해야 한다"는 정보를 받는다. 사용자는 별도 작업 없이 설정만 진행하면 등록된다. 기기를 초기화해도 다시 켜면 같은 과정이 반복되므로, 사용자가 관리에서 빠져나갈 수 없다. 그리고 ADE로 등록한 iOS·iPadOS 기기는 **자동으로 감독 모드**가 된다.

### 기기가 ABM에 들어가는 방법

1. **Apple이나 공인 리셀러·통신사에서 기관 명의로 구입**하면, 판매처가 기기 일련번호를 기관의 ABM 계정에 자동으로 올려 준다.
2. 이미 가지고 있는 기기는 **Apple Configurator**(Mac용 앱, 또는 iPhone용 Apple Configurator 앱)로 ABM에 추가할 수 있다. 이렇게 추가한 기기는 등록 후 30일 동안 사용자가 관리에서 해제할 수 있는 기간이 있다.

### 전체 흐름

```mermaid
sequenceDiagram
    participant ABM as Apple Business Manager
    participant M as MDM 서버
    participant AP as Apple 서버
    participant D as 기기
    ABM->>M: 기기 일련번호 배정 (DEP API로 동기화)
    M->>AP: 등록 설정(프로파일 JSON) 정의하고 기기에 지정
    D->>AP: 활성화 중 "내 설정은?"
    AP-->>D: 클라우드 구성 (MDM URL, 건너뛸 화면 등)
    D->>M: 기기 정보(서명됨)로 등록 프로파일 요청
    M-->>D: 등록 프로파일
    D->>M: Authenticate, TokenUpdate
    M-->>D: 초기 명령들 (앱, 프로파일, 계정 설정)
    D->>D: 설정 지원 완료 → 홈 화면
```

### MDM 서버와 ABM 연결: 서버 토큰

1. MDM 서버가 공개 키 인증서를 만든다.
2. 관리자가 ABM에 "MDM 서버"를 추가하고 그 공개 키를 올린다.
3. ABM이 서버 토큰 파일(`.p7m`)을 내려준다. 서버 공개 키로 암호화돼 있어 그 서버만 열 수 있다.
4. 토큰 안에는 DEP API에 접속하는 OAuth 자격 증명이 들어 있다. 유효 기간은 1년이다.
{: .steps}

### DEP API

MDM 서버는 `https://mdmenrollment.apple.com`의 API로 기기 목록을 받고 등록 설정을 지정한다.

| 요청 | 하는 일 |
| --- | --- |
| `GET /session` | 토큰의 OAuth 자격 증명으로 세션을 만든다. 이후 요청은 `X-ADM-Auth-Session` 헤더를 쓴다 |
| `GET /account` | 연결된 기관 정보 |
| `POST /server/devices` | 이 서버에 배정된 기기 전체 목록(커서로 나눠 받음) |
| `POST /devices/sync` | 마지막 커서 이후 바뀐 기기(추가, 배정 해제 등) |
| `POST /profile` | 등록 설정(아래)을 정의하고 UUID를 받는다 |
| `PUT /profile/devices` | 일련번호 목록에 등록 설정을 지정한다 |

등록 설정은 JSON이다. 주요 키는 이렇다.

```json
{
  "profile_name": "영업팀 iPad",
  "url": "https://mdm.example.com/mdm/enroll",
  "is_mandatory": true,
  "is_mdm_removable": false,
  "await_device_configured": true,
  "department": "IT 지원팀",
  "support_phone_number": "02-0000-0000",
  "skip_setup_items": ["Siri", "ScreenTime", "Privacy", "Appearance"]
}
```

| 키 | 뜻 |
| --- | --- |
| `url` | 기기가 등록 프로파일을 받으러 올 주소 |
| `is_mandatory` | 등록을 건너뛸 수 없게 한다 |
| `is_mdm_removable` | `false`면 설정에서 관리 프로파일을 지울 수 없다 |
| `await_device_configured` | 서버가 `DeviceConfigured` 명령을 보낼 때까지 설정 지원을 멈춰 두고, 그 사이 필요한 앱·설정을 먼저 넣는다 |
| `skip_setup_items` | 건너뛸 설정 지원 화면 |
| `configuration_web_url` | 설정 지원 중에 사내 로그인 웹 페이지를 띄워 사용자를 인증한다 |

`url`로 들어오는 요청 본문에는 기기의 일련번호, UDID, 제품 종류 등이 담기고 Apple이 발급한 기기 인증서로 서명돼 있다. 서버는 서명을 검증해 "ABM에 등록된 진짜 그 기기"인지 확인한 뒤 등록 프로파일을 돌려준다.

### Return to Service

iOS 17부터는 초기화 명령(`EraseDevice`)에 Wi-Fi 정보와 등록 정보를 함께 넘겨, 초기화 후 사람이 손대지 않아도 자동으로 다시 등록되게 할 수 있다(Return to Service). 매장 공용 기기나 학교의 공유 iPad를 다음 사용자에게 넘길 때 쓴다.

## 3. 계정 기반 등록


설정 앱에서 관리형 Apple 계정으로 로그인해 등록을 시작하는 방식이다. 사용자가 이메일 형식의 계정을 입력하면, 기기는 그 도메인의 `https://<도메인>/.well-known/com.apple.remotemanagement`에서 MDM 서버 정보를 찾아 등록을 진행한다. 프로파일을 직접 내려받는 단계가 없어 사용자 경험이 단순하다.

이 방식에는 두 가지가 있고 시작된 버전이 다르다.

| 방식 | 대상 | 시작된 버전 |
| --- | --- | --- |
| 계정 기반 **사용자 등록** | 개인 기기 | iOS 15, macOS 14 |
| 계정 기반 **기기 등록** | 기관 소유 기기 | iOS 17, macOS 14 |

서버는 등록 프로파일의 `EnrollmentMode`를 사용자 등록이면 `BYOD`, 기기 등록이면 `ADDE`로 적어 둘을 구분한다.

## 4. 사용자 등록: 개인 기기(BYOD)


직원 개인 iPhone에 업무 메일과 앱만 관리하고 싶을 때 쓴다. 핵심은 **업무 데이터와 개인 데이터를 운영체제가 분리**한다는 점이다.

- 업무용 앱과 데이터는 별도로 암호화된 저장 영역에 들어간다.
- 서버는 기기 일련번호, UDID, 개인 앱 목록, 위치를 볼 수 없다. 기기는 등록마다 다른 `EnrollmentID`라는 익명 식별자를 쓴다.
- 서버는 기기를 초기화할 수 없다. 관리 해제하면 업무 영역만 지워진다. 화면 잠금(`DeviceLock`)은 사용자 등록에서도 보낼 수 있다고 Apple 문서와 배포 가이드가 밝힌다.
- 개인 계정과 관리형 Apple 계정이 함께 로그인된다.

| 할 수 있는 것 | 할 수 없는 것 |
| --- | --- |
| 업무 앱 설치·삭제 | 개인 앱 목록 조회 |
| 업무용 Wi-Fi, VPN(앱별 VPN), 메일 설정 | 기기 전체 초기화, 암호 제거 |
| 화면 잠금 명령 | 분실 모드, 위치 조회 |
| 업무 앱의 데이터 유출 제한 | 일련번호·전화번호·위치 수집 |
| 암호 사용 여부 요구 | 복잡한 암호 정책 강제 |

## 정리


- 등록은 기기에 서버 주소·토픽·기기 ID 인증서를, 서버에 기기의 푸시 토큰을 남기는 과정이다.
- 프로파일 수동 등록은 쉽지만 감독되지 않고 사용자가 해제할 수 있다.
- ADE(DEP)는 ABM에 등록된 기관 소유 기기를 처음 켜는 순간 자동으로 등록하고 감독 모드로 만든다. MDM 서버는 서버 토큰과 DEP API로 기기 목록과 등록 설정을 관리한다.
- 관리형 Apple 계정으로 시작하는 계정 기반 등록이 있다. iPhone에서는 사용자 등록이 iOS 15, 기기 등록이 iOS 17부터다.
- 개인 기기는 사용자 등록으로 업무 영역만 관리하며, 운영체제가 사생활 정보를 서버로부터 가린다.
- MDM 서버는 기기에 직접 접속하지 않는다. APNs로 깨우면 기기가 서버에 접속해 명령을 가져간다.
- 푸시에는 명령 내용이 없고, 전달도 보장되지 않는다. 명령은 서버 대기열에 남아 있다가 기기가 접속할 때 전달된다.
- 체크인 엔드포인트는 기기 상태 변화를, 명령 엔드포인트는 명령과 결과를 주고받는다. 형식은 plist다.
- 인증서는 APNs 푸시 인증서, 기기 ID 인증서, 서버 TLS 인증서 세 가지이며, 푸시 인증서는 같은 Apple 계정으로 갱신해야 한다.
- 관리 범위는 기기 소유 모델(감독, 비감독, BYOD)에 따라 달라진다.
{: .summary}

## 참고


- [Apple Platform Deployment 가이드](https://support.apple.com/guide/deployment/welcome/web): 자동 기기 등록, 사용자 등록, Return to Service 항목
- [Apple, device-management 저장소의 com.apple.mdm 정의](https://github.com/apple/device-management/blob/release/mdm/profiles/com.apple.mdm.yaml): `EnrollmentMode`의 값과 지원 버전
- [WWDC23: Do more with Managed Apple IDs](https://developer.apple.com/videos/play/wwdc2023/10254/): 계정 기반 기기 등록 소개
- [Apple Developer: Device Assignment (DEP API)](https://developer.apple.com/documentation/devicemanagement/device-assignment)
- [Apple Developer: MDM (com.apple.mdm payload)](https://developer.apple.com/documentation/devicemanagement/mdm)
- [Apple Platform Deployment: 사용자 등록에서 기기 관리 서비스가 할 수 있는 일](https://support.apple.com/guide/deployment/dep6ae3f1d5a)
- [Apple Developer: Device Lock 명령 조건](https://developer.apple.com/documentation/devicemanagement/device-lock-command)
- [Apple Developer: Device Management](https://developer.apple.com/documentation/devicemanagement)
- [Apple Developer: Check-in](https://developer.apple.com/documentation/devicemanagement/check-in)
- [Apple Push Certificates Portal](https://identity.apple.com/pushcert/)
