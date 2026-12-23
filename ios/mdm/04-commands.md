---
title: "MDM 명령, 감독 모드와 서버 운영"
description: "MDM 명령의 요청·응답 형식과 조회·보안·잠금·초기화·분실 모드 명령, 명령 대기열과 NotNow 처리, 감독(Supervised) 모드가 추가로 허용하는 관리 기능과 활성화 잠금 처리를 설명합니다. Apple 문서의 명령별 조건과 AccessRights로 보낼 수 있는 명령을 계산해 보고, 서버 보안과 요청 검증, 장애 진단 순서, 직접 만들어 볼 수 있는 오픈소스 MDM도 정리합니다."
parent: Apple MDM
grand_parent: iOS
nav_order: 4
permalink: /ios/mdm/commands/
date: 2026-11-27
first_written: 2026-11-27
last_modified_at: 2026-12-24
last_modified_date: 2026-12-24
seo:
  type: BlogPosting
tags: [iOS, MDM, Supervision, Lost-Mode, Activation-Lock]
redirect_from:
  - /ios/mdm/operations/
---

# MDM 명령과 감독 모드
{: .no_toc }

{% include article-toc.md %}

구성 프로파일이 "설정을 넣는" 수단이라면, **MDM 명령**은 기기에 "지금 이 일을 해라" 또는 "이 정보를 알려 달라"고 요청하는 수단이다. 기기 정보 조회, 앱 설치, 화면 잠금, 원격 초기화가 모두 명령이다. 이 글에서는 명령의 형식과 주요 명령, 그리고 명령의 범위를 넓혀 주는 **감독 모드**를 다룬다.

## 명령의 형식


[MDM 구조와 등록]({{ '/ios/mdm/enrollment/' | relative_url }}#통신-흐름-깨우고-가져간다)에서 본 것처럼 명령은 기기가 `ServerURL`에 접속했을 때 응답으로 전달된다. 명령은 `CommandUUID`와 `Command` 사전으로 이루어진 plist다.

```xml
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
      <string>SerialNumber</string>
      <string>IsSupervised</string>
      <string>BatteryLevel</string>
    </array>
  </dict>
</dict>
```

기기의 응답은 이런 모양이다(값은 예시).

```xml
<dict>
  <key>UDID</key>
  <string>00008110-000A1B2C3D4E801E</string>
  <key>CommandUUID</key>
  <string>0001-DEVINFO</string>
  <key>Status</key>
  <string>Acknowledged</string>
  <key>QueryResponses</key>
  <dict>
    <key>DeviceName</key>
    <string>영업팀 iPad 07</string>
    <key>IsSupervised</key>
    <true/>
    <key>OSVersion</key>
    <string>26.1</string>
    ...
  </dict>
</dict>
```

`CommandUUID`는 서버가 정하는 값이고, 응답을 원래 명령과 짝짓는 유일한 단서다. 서버는 이 값을 기준으로 "보냄 → 응답 받음 → 결과 저장" 상태를 관리한다.

## 주요 명령


### 조회

| 명령 | 돌려주는 것 |
| --- | --- |
| `DeviceInformation` | 이름, 모델, OS 버전, 일련번호, 감독 여부, 저장 공간, 배터리 등 (`Queries`로 고름) |
| `SecurityInfo` | 암호 설정 여부, 하드웨어 암호화, 방화벽(macOS), 관리 해제 가능 여부 |
| `InstalledApplicationList` | 설치된 앱 목록 (BYOD에서는 관리형 앱만) |
| `ProfileList` | 설치된 프로파일 |
| `CertificateList` | 설치된 인증서 |
| `Restrictions` | 현재 적용 중인 제한 |

### 보안·복구

| 명령 | 하는 일 | 조건 |
| --- | --- | --- |
| `DeviceLock` | 즉시 화면 잠금. 잠금 화면에 메시지·전화번호 표시 가능 | |
| `ClearPasscode` | 화면 잠금 암호 제거 | 등록 때 받은 `UnlockToken` 필요, BYOD 불가 |
| `EraseDevice` | 원격 초기화 | BYOD 불가, 초기화 권한(8) |
| `EnableLostMode` / `DisableLostMode` | 분실 모드. 기기를 잠그고 메시지 표시 | 감독 |
| `DeviceLocation` | 분실 모드 중 위치 조회 | 감독, 분실 모드 |
| `RestartDevice` / `ShutDownDevice` | 재시작·종료 | 감독, 잠금 권한(4) |

`ClearPasscode`에 필요한 `UnlockToken`은 기기가 `TokenUpdate` 체크인 때 한 번 보내 준다. 서버가 이 값을 저장해 두지 않으면 나중에 사용자가 암호를 잊었을 때 원격으로 풀어 줄 수 없다. 민감한 값이므로 암호화해 저장한다.

### 설정·앱

| 명령 | 하는 일 |
| --- | --- |
| `InstallProfile` / `RemoveProfile` | 구성 프로파일 설치·제거 ([MDM 프로파일과 정책 프로파일]({{ '/ios/mdm/mdm-policy-profiles/' | relative_url }}#mdm으로-설치하고-지우기)) |
| `InstallApplication` / `RemoveApplication` | 앱 설치·삭제 ([앱 배포와 MAM]({{ '/ios/mdm/mam/' | relative_url }}#설치-installapplication)) |
| `Settings` | 기기 이름, 데이터 로밍, 개인용 핫스팟 등 개별 설정 변경 |
| `DeviceConfigured` | ADE 등록 중 `await_device_configured`로 멈춰 둔 설정 지원을 계속 진행시킴 |
| `DeclarativeManagement` | DDM 활성화 ([3편]({{ '/ios/mdm/ddm/' | relative_url }})) |

## 명령 대기열 설계


서버 입장에서 명령은 "보내면 끝"이 아니다. 기기가 꺼져 있을 수도, 잠겨 있을 수도, 응답 도중 연결이 끊길 수도 있다.

| 상황 | 처리 |
| --- | --- |
| 기기가 오래 접속하지 않음 | 명령은 대기열에 남는다. 일정 기간 후 만료시킬지 정책을 정한다 |
| `NotNow` 응답 | 기기가 지금 처리할 수 없다는 뜻(예: 잠금 상태에서 데이터 보호가 필요한 명령). 대기열에 남기고, 기기가 나중에 `Idle`로 다시 오면 재전송 |
| `Error` 응답 | `ErrorChain`의 도메인·코드를 기록한다. 같은 명령을 무한 반복하지 않는다 |
| 응답 전 연결 끊김 | 기기가 명령을 실행했는지 알 수 없다. 조회 명령은 다시 보내도 되지만, 초기화 같은 명령은 결과를 확인한 뒤 결정한다 |
| 같은 종류 명령이 쌓임 | 최신 하나만 남기는 식으로 합칠 수 있는 명령은 합친다 |

표의 처리를 명령 하나가 지나가는 흐름으로 보면 이렇다.

1. **명령 전송** 기기가 `ServerURL`에 접속하면 대기열의 명령을 응답으로 보낸다
2. **응답을 받았나?**
   - 아니오: 응답 전 연결이 끊기면 기기가 명령을 실행했는지 알 수 없다. 조회 명령은 다시 보내도 되지만, 초기화 같은 명령은 결과를 확인한 뒤 결정한다
   - 예: 같은 `CommandUUID`로 원래 명령과 짝짓는다
3. **`Status`는 무엇인가?**
   - `NotNow`: 대기열에 남기고, 기기가 나중에 `Idle`로 다시 오면 재전송한다
   - 실패 `Error`: `ErrorChain`의 도메인·코드를 기록한다. 같은 명령을 무한 반복하지 않는다
   - 성공 `Acknowledged`: 다음 단계로
4. **결과 저장** "보냄 → 응답 받음 → 결과 저장" 상태를 마친다
{: .logic-flow data-title="명령 하나의 응답 처리"}

명령은 기기마다 **순서대로 하나씩** 처리된다. 대량 앱 설치처럼 오래 걸리는 명령이 앞에 있으면 뒤의 긴급 명령(잠금 등)이 늦어질 수 있으므로, 우선순위를 둘지 설계 단계에서 정한다.

## 보내기 전에 거를 명령 계산하기


명령을 보낼 수 있는지는 세 가지가 함께 정한다. Apple 문서의 명령 페이지마다 있는 **Command availability** 표가 앞의 두 가지를, 등록 때 설치한 MDM 페이로드의 `AccessRights` 값이 세 번째를 정한다.

1. **감독이 필요한가** (Requires supervision)
2. **사용자 등록(BYOD)에서 허용되는가** (Allowed in user enrollment)
3. **MDM 페이로드가 그 권한을 줬는가** (Required access right)

iOS 기준으로 문서의 표를 옮기면 이렇다(2026년 12월 23일 확인).

| 명령 | 감독 필요 | 사용자 등록 | 필요한 접근 권한 |
| --- | --- | --- | --- |
| `DeviceInformation` | 아니오 | 허용 | 질의 항목에 따라 다름 |
| `SecurityInfo` | 아니오 | 허용 | AllowQuerySecurity |
| `InstalledApplicationList` | 아니오 | 허용 | AllowQueryApplications |
| `DeviceLock` | 아니오 | **허용** | AllowPasscodeRemovalAndLock |
| `ClearPasscode` | 아니오 | 불가 | AllowPasscodeRemovalAndLock |
| `EraseDevice` | 아니오 | 불가 | AllowDeviceErase |
| `EnableLostMode`, `DeviceLocation` | 예 | 불가 | 없음 |
| `RestartDevice`, `ShutDownDevice` | 예 | 불가 | AllowPasscodeRemovalAndLock |
| `DeviceConfigured` | 예 | 불가 | 없음 |
{: .compare}

`AccessRights`는 13개 비트를 OR로 합친 정수다(비트별 표는 [4편]({{ '/ios/mdm/mdm-policy-profiles/' | relative_url }})). 1은 프로파일 조회, 2는 프로파일 설치·제거, 4는 잠금과 암호 제거, 8은 초기화, 256은 앱 목록 조회, 4096은 앱 관리처럼 비트마다 권한이 하나씩 붙는다. 13개를 모두 주면 8191이다. 문서는 0을 쓰지 말 것, 2를 주면 1도 줄 것, 128(프로비저닝 프로파일 설치·제거)을 주면 64도 줄 것, 그리고 페이로드를 갱신할 때 권한을 **늘리면** 오류로 거부된다는 조건을 둔다.

이 표와 조건을 그대로 코드로 옮겨, 기기 네 대에 어떤 명령을 보낼 수 있는지 계산했다. [mdm_gate.py]({{ '/assets/examples/ios/mdm-gate/mdm_gate.py' | relative_url }})는 Python 3.13.18 표준 라이브러리만 쓴다.

```text
AccessRights 8191 = 13 개 권한 모두
AccessRights 8179 = AllowPasscodeRemovalAndLock, AllowDeviceErase 빠짐
AccessRights 0 검사: ['0은 쓸 수 없다']
AccessRights 2 검사: ['2(프로파일 설치·제거)를 주면 1(조회)도 줘야 한다']
AccessRights 129 검사: ['128(프로비저닝 설치·제거)를 주면 64(조회)도 줘야 한다']
```

| 명령 | ADE 감독 iPad (8191) | 수동 등록 비감독 iPhone (8191) | 사용자 등록 개인 iPhone | ADE 감독, 8179 |
| --- | --- | --- | --- | --- |
| `DeviceLock` | 보냄 | 보냄 | 보냄 | 막음: 잠금 권한 없음 |
| `ClearPasscode` | 보냄 | 보냄 | 막음: 사용자 등록 | 막음: 잠금 권한 없음 |
| `EraseDevice` | 보냄 | 보냄 | 막음: 사용자 등록 | 막음: 초기화 권한 없음 |
| `EnableLostMode` | 보냄 | 막음: 감독 필요 | 막음: 사용자 등록 | 보냄 |
| `RestartDevice` | 보냄 | 막음: 감독 필요 | 막음: 사용자 등록 | 막음: 잠금 권한 없음 |
| `DeviceConfigured` | 보냄 | 막음: 감독 필요 | 막음: 사용자 등록 | 보냄 |
{: .compare}

조회 명령(`DeviceInformation`, `SecurityInfo`, `InstalledApplicationList` 등)은 네 기기 모두 "보냄"이라 표에서 뺐다. 전체 출력은 [out.txt]({{ '/assets/examples/ios/mdm-gate/out.txt' | relative_url }})에 있다.

눈여겨볼 점이 둘 있다. 첫째, `RestartDevice`와 `ShutDownDevice`는 감독만으로는 부족하고 잠금 권한 비트(4)도 필요하다. 감독 기기라도 등록 때 `AccessRights`를 좁게 줬다면 서버의 재시작 버튼은 실패한다. 둘째, `ClearPasscode`는 표상으로는 보낼 수 있어도 등록 때 받아 둔 `UnlockToken`이 없으면 실행되지 않는다. 이 계산은 서버가 처음부터 막을 명령을 고르는 용도이고, 최종 판단은 기기가 한다.

같은 스크립트는 응답을 `CommandUUID`로 짝짓고 `Status`별로 다르게 처리하는 부분도 실행한다. 대기열에 없는 UUID가 오면 상태를 바꾸지 않고 기록만 남긴다.

```text
DeviceInformation    Acknowledged  → 완료
InstallApplication   NotNow        → 대기열에 남김(다음 Idle 때 다시)
EraseDevice          Error         → 실패 기록 ExampleDomain 1 (자동 반복 안 함)
UNKNOWN-UUID: 대기열에 없는 UUID → 기록만 하고 무시
```

오류 도메인과 코드는 처리 흐름을 보이기 위한 예시 값이다.

## 감독 모드


### 무엇이 다른가

**감독(Supervised) 모드**는 "이 기기는 기관 소유"라고 운영체제에 표시된 상태다. 감독된 기기에서는 MDM이 개인 기기에서는 허용되지 않는 강한 관리를 할 수 있다.

| 감독 모드에서만 가능한 것 (예) |
| --- |
| 사용자 확인 없이 앱 설치(무음 설치) |
| App Store, AirDrop, 앱 삭제, 계정 변경 같은 기능 제한 |
| 분실 모드와 위치 조회 |
| 원격 재시작·종료 |
| 단일 앱 모드(키오스크처럼 앱 하나만 쓰게 하기) |
| 활성화 잠금 우회 코드 관리 |
| 소프트웨어 업데이트 강제와 지연 |

설정 > 일반 > 정보 상단에 "이 iPhone은 ○○이(가) 감독 및 관리합니다"라고 표시되면 감독 상태다.

### 감독 모드로 만드는 방법

1. **ADE로 등록**: iOS 13부터 ADE로 등록한 iPhone·iPad는 자동으로 감독된다. 가장 일반적인 방법이다.
2. **Apple Configurator로 준비**: Mac에 USB로 연결해 초기화하면서 감독 상태로 만든다. 이때 기기는 초기화된다.

이미 사용 중인 기기를 데이터를 유지한 채로 감독 상태로 바꿀 수는 없다. 감독은 기기를 처음 설정할 때 정해진다.

### 활성화 잠금

**활성화 잠금(Activation Lock)**은 나의 찾기가 켜진 기기를 초기화해도 원래 Apple 계정 암호 없이는 다시 쓸 수 없게 하는 도난 방지 기능이다. 직원이 개인 Apple 계정으로 나의 찾기를 켠 채 퇴사하면, 회사 기기가 잠겨 버린다.

감독된 기기에서는 MDM 서버가 **활성화 잠금 우회 코드**를 받아 둘 수 있다. 기기가 활성화 잠금을 걸 때 서버에 우회 코드를 알려 주고, 나중에 기기를 회수했을 때 이 코드로 잠금을 풀거나 초기화 명령에 함께 보낸다. 우회 코드를 받아 두지 않았다면 ABM에서 기관 소유를 증명하는 절차를 거쳐야 한다.

## BYOD에서는 무엇이 안 되나


[사용자 등록]({{ '/ios/mdm/enrollment/' | relative_url }}#4-사용자-등록-개인-기기byod)으로 등록된 개인 기기에서는 운영체제가 명령을 제한한다. `EraseDevice`, `ClearPasscode`, 분실 모드와 위치 조회, 재시작·종료 같은 기기 전체를 대상으로 하는 명령은 거부된다. 반면 Apple의 표에서 `DeviceLock`은 iOS 사용자 등록에서도 허용된다. 조회 결과에서는 일련번호 같은 기기 식별 정보가 빠지고, 앱 목록에는 관리형 앱만 나온다. 서버는 등록 종류를 기록해 두고, BYOD 기기에는 보낼 수 없는 명령을 처음부터 막는 것이 좋다.

## 서버 보안


MDM 서버는 기관의 모든 기기를 초기화할 수 있는 권한을 가진다. 탈취되면 피해가 매우 크다.

### 요청 검증

| 검증 | 이유 |
| --- | --- |
| 기기 ID 인증서로 클라이언트 인증(mTLS) 또는 `Mdm-Signature` 헤더 서명 검증 | 다른 기기나 공격자가 그 기기인 척 명령을 받아 가거나 거짓 결과를 보내는 것을 막는다 |
| 요청의 UDID·EnrollmentID와 인증서의 대응 확인 | A 기기의 인증서로 B 기기 행세를 하는 것을 막는다 |
| ADE 등록 요청의 Apple 서명 검증 | ABM에 없는 기기가 등록 프로파일을 받아 가는 것을 막는다 |
| 일회용 SCEP challenge | 등록 프로파일을 손에 넣은 사람이 기기 인증서를 마음대로 발급받는 것을 막는다 |

### 비밀 저장

다음 값은 데이터베이스에 평문으로 두지 않는다.

- APNs 푸시 인증서의 개인 키, ADE 서버 토큰의 개인 키, 콘텐츠 토큰
- 기기의 `UnlockToken`(암호 제거에 쓰임), 활성화 잠금 우회 코드
- SCEP CA의 개인 키 (가능하면 [HSM]({{ '/pki/pkcs11/' | relative_url }})에)

### 위험한 명령에 사람 확인 두기

`EraseDevice`를 여러 기기에 한꺼번에 보내는 기능은 실수 한 번으로 회사 전체 기기를 지울 수 있다. 대량 초기화·잠금에는 두 사람 승인, 대상 수 상한, 지연 실행(취소 가능 시간) 같은 장치를 둔다. 관리자 계정에는 다단계 인증을 건다.

## 장애 진단 순서


"명령이 안 간다"는 신고가 오면 아래 순서로 범위를 좁힌다.

| 순서 | 확인 | 문제라면 |
| --- | --- | --- |
| 1 | 서버가 APNs에 푸시를 보냈고 APNs가 성공 응답을 했나 | 푸시 인증서 만료, 토픽 불일치, 잘못된 토큰 |
| 2 | 기기가 `ServerURL`에 접속했나 (서버 접근 로그) | 기기 네트워크, 방화벽이 APNs 포트(TCP 5223, 443)나 서버를 막음 |
| 3 | 접속은 했는데 인증 실패인가 | 기기 ID 인증서 만료·불일치, 서버 TLS 인증서 문제 |
| 4 | 명령을 받았는데 `Error`/`NotNow`인가 | 명령 조건(감독 여부, 잠금 상태, BYOD 제한) |
| 5 | `Acknowledged`인데 결과가 안 보이나 | 비동기 작업(앱 설치, OS 업데이트)이라 별도 조회 필요 |

같은 순서를 판단 흐름으로 그리면 이렇다.

1. **서버가 APNs에 푸시를 보냈고 APNs가 성공 응답을 했나?**
   - 아니오: 푸시 인증서 만료, 토픽 불일치, 잘못된 토큰을 본다
   - 예: 다음 단계로
2. **기기가 `ServerURL`에 접속했나?**
   - 아니오: 기기 네트워크, 방화벽이 APNs 포트(TCP 5223, 443)나 서버를 막는지 본다
   - 예: 다음 단계로
3. **인증에 성공했나?**
   - 실패: 기기 ID 인증서 만료·불일치, 서버 TLS 인증서 문제를 본다
   - 성공: 다음 단계로
4. **명령 결과가 `Acknowledged`인가?**
   - 아니오: `Error`/`NotNow`라면 명령 조건(감독 여부, 잠금 상태, BYOD 제한)을 본다
   - 예: 다음 단계로
5. **결과가 안 보이면 별도 조회** 앱 설치, OS 업데이트 같은 비동기 작업은 따로 조회해야 결과가 보인다
{: .logic-flow data-title="명령이 안 갈 때 진단 흐름"}

Mac에서는 `log stream --predicate 'subsystem == "com.apple.ManagedClient"'`로 `mdmclient`의 로그를, iPhone은 Mac의 콘솔 앱에 연결해 관련 로그를 볼 수 있다. 서버 쪽에서는 기기별로 마지막 접속 시각, 마지막 명령과 상태를 저장해 두면 1·2단계를 바로 판별할 수 있다.

## 직접 만들어 보기: 오픈소스 MDM


MDM 프로토콜을 공부하거나 사내 전용 서버를 만들 때 참고할 수 있는 오픈소스가 있다.

| 프로젝트 | 내용 |
| --- | --- |
| [NanoMDM](https://github.com/micromdm/nanomdm) | MDM 프로토콜의 핵심(체크인, 명령 대기열, 푸시)만 구현한 Go 서버. 구조를 이해하기 좋다 |
| [nanodep](https://github.com/micromdm/nanodep) | ADE(DEP) API 클라이언트와 등록 설정 도구 |
| [KMFDDM](https://github.com/jessepeterson/kmfddm) | DDM 선언 관리 서버 |
| [MicroMDM](https://github.com/micromdm/micromdm) | NanoMDM 이전 세대의 올인원 서버 |
| [apple/device-management](https://github.com/apple/device-management) | Apple이 공개한 명령·프로파일·선언 스키마 (YAML) |

실제 기기로 시험하려면 APNs MDM 푸시 인증서가 필요하다. 이 인증서는 MDM 벤더의 서명을 거쳐야 하므로, 개인 개발자는 벤더 계정이 없으면 받기 어렵다. 학습 단계에서는 Apple이 공개한 스키마로 명령·프로파일·선언을 만들고 검증하는 데까지 해 보고, 실제 기기 시험은 상용 MDM의 개발용 테넌트를 활용하는 방법이 현실적이다.

## 운영 점검표


- [ ] APNs 푸시 인증서, ADE 서버 토큰, 콘텐츠 토큰의 만료일과 담당 계정이 문서화돼 있다
- [ ] 푸시 인증서는 기관 공용 관리형 Apple 계정으로 만들었다
- [ ] 만료 30일·7일 전 알림이 있다
- [ ] 기기 ID 인증서를 만료 전에 자동 교체한다
- [ ] 기기 요청의 인증서·서명을 검증한다
- [ ] `UnlockToken`, 우회 코드, 토큰 개인 키를 암호화해 저장한다
- [ ] 대량 초기화·잠금에 승인 절차와 상한이 있다
- [ ] 기기별 마지막 접속 시각과 명령 상태를 볼 수 있다
- [ ] 새 OS 베타가 나오면 테스트 기기로 프로파일·명령·선언 동작을 먼저 확인한다

## 정리


- 명령은 `CommandUUID`와 `RequestType`을 가진 plist이고, 응답은 같은 `CommandUUID`와 `Status`로 짝지어진다.
- 조회, 보안·복구, 설정·앱 명령이 있으며, 일부는 감독 모드나 `UnlockToken` 같은 조건이 필요하다.
- 서버는 기기별 명령 대기열을 두고 `NotNow`, `Error`, 연결 끊김을 각각 다르게 처리해야 한다.
- 감독 모드는 기관 소유 기기에 무음 앱 설치, 강한 제한, 분실 모드, 업데이트 강제 같은 권한을 준다. ADE 등록이나 Apple Configurator로만 만들 수 있다.
- 감독 기기는 활성화 잠금 우회 코드를 서버에 보관해 퇴사자 기기 잠김 문제를 막는다.
- 보낼 수 있는지는 감독 여부, 사용자 등록 허용 여부, MDM 페이로드의 `AccessRights` 비트가 함께 정한다. `DeviceLock`은 사용자 등록에서도 허용되고, 재시작은 감독에 더해 잠금 권한 비트가 필요하다.
- 1년짜리 인증서·토큰이 셋(APNs 푸시, ADE 서버 토큰, 콘텐츠 토큰) 있고, 만료되면 관리가 멈춘다.
- APNs 푸시 인증서는 반드시 같은 계정으로 갱신해야 토픽이 유지된다. 새로 만들면 모든 기기를 다시 등록해야 한다.
- 기기 ID 인증서는 만료 전에 같은 식별자의 프로파일로 교체한다.
- 서버는 기기 요청을 인증서로 검증하고, 민감한 토큰을 암호화해 저장하며, 위험한 대량 명령에 사람 확인을 둔다.
- 장애는 푸시 → 접속 → 인증 → 명령 결과 → 비동기 결과 순서로 좁힌다.
{: .summary}

## 참고


- [Apple Developer: Commands and Queries](https://developer.apple.com/documentation/devicemanagement/commands-and-queries)
- [Apple Developer: Device Information](https://developer.apple.com/documentation/devicemanagement/device-information-command)
- [Apple Developer: Device Lock](https://developer.apple.com/documentation/devicemanagement/device-lock-command)
- [Apple Developer: Erase Device](https://developer.apple.com/documentation/devicemanagement/erase-device-command)
- [Apple Developer: Restart Device](https://developer.apple.com/documentation/devicemanagement/restart-device-command)
- [Apple Developer: MDM 페이로드 (AccessRights)](https://developer.apple.com/documentation/devicemanagement/mdm)
- [Apple Platform Deployment 가이드](https://support.apple.com/guide/deployment/welcome/web): 감독, 활성화 잠금, 분실 모드 항목
- [Apple Push Certificates Portal](https://identity.apple.com/pushcert/)
- [Apple: 기업 네트워크에서 Apple 제품 사용하기 (필요한 호스트와 포트)](https://support.apple.com/HT210060)
- [micromdm/nanomdm](https://github.com/micromdm/nanomdm)
- [apple/device-management](https://github.com/apple/device-management)
