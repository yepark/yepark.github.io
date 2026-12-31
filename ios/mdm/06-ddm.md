---
title: "DDM: 선언형 기기 관리 구현"
description: "명령 대신 원하는 상태를 선언하고 기기가 스스로 적용·보고하는 Apple DDM(Declarative Device Management)을 서버 구현 관점에서 정리합니다. 구성·자산·활성화·관리 선언과 조건식, DeclarativeManagement 명령과 체크인, tokens·declaration-items·declaration 엔드포인트, ServerToken과 DeclarationsToken, 상태 보고로 적용 결과를 판정하는 법을 Apple 공식 스키마와 실행한 Python 서버 예제로 다룹니다."
parent: Apple MDM
grand_parent: iOS
nav_order: 6
permalink: /ios/mdm/ddm/
date: 2026-11-27
first_written: 2026-11-27
last_modified_at: 2026-12-24
last_modified_date: 2026-12-24
seo:
  type: BlogPosting
tags: [iOS, MDM, DDM, Declarative-Device-Management, Software-Update, Status-Channel, Python]
---

# DDM: 선언형 기기 관리 구현
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/59741a5c-97fd-4ca2-b6bb-5c42205e5678/artifact/656542e5-7aa3-4b3f-9fb2-0e5037ed5098" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 25분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

기존 MDM으로 "모든 iPad의 OS를 특정 버전으로 올리고, 다 올라갔는지 확인하라"는 일을 한다고 해 보자. 서버는 기기마다 OS 버전을 묻고, 업데이트 명령을 보내고, 다운로드가 끝났는지 다시 묻고, 설치를 예약하고, 설치됐는지 또 묻는다. 기기가 1만 대면 왕복이 수만 번이고, 그 사이 기기가 꺼지거나 잠기면 서버가 아는 상태와 실제 상태가 어긋난다.

**DDM(Declarative Device Management, 선언형 기기 관리)**은 이 방식을 뒤집는다. 서버는 "이 기기는 이 날짜까지 이 버전이어야 한다"는 **원하는 상태**만 선언한다. 기기는 선언을 받아 **스스로** 내려받고, 사용자에게 알리고, 기한에 맞춰 설치한다. 상태가 바뀌면 **기기가 먼저** 서버에 보고한다. 서버는 묻지 않아도 된다.

이 글은 DDM을 서버에서 구현하는 사람을 위한 글이다. 개념을 정리한 뒤, 기기와 서버가 주고받는 메시지를 하나씩 보고, 마지막에 Python 표준 라이브러리로 만든 최소 DDM 처리기를 실제로 돌려 본다. 메시지 모양은 Apple 문서와 Apple이 공개한 스키마 저장소 [apple/device-management](https://github.com/apple/device-management)에서 가져왔고, 어느 파일인지 함께 적는다. 이 글에서 본 저장소는 2026년 10월 26일 커밋(`9e7fdbe`)이며 `CHANGES.md` 첫 줄이 "Changes in 27.2"다.

## 명령 방식과 무엇이 다른가

| | 기존 MDM 명령 | DDM |
| --- | --- | --- |
| 서버가 보내는 것 | "지금 이걸 해라"(명령) | "이 상태여야 한다"(선언) |
| 실행 판단 | 서버가 조건을 보고 명령을 보낼지 정함 | 기기가 조건식(Predicate)을 보고 스스로 켜고 끔 |
| 상태 파악 | 서버가 `DeviceInformation` 같은 조회 명령으로 물어봄(폴링) | 기기가 바뀐 상태를 상태 보고로 알림 |
| 기기가 오프라인일 때 | 명령이 서버 대기열에 쌓임 | 기기가 이미 가진 선언대로 계속 동작 |
| 형식 | plist | JSON (전달은 기존 MDM 체크인 위에서) |
{: .compare}

[1편]({{ '/ios/mdm/enrollment/' | relative_url }}#통신-흐름-깨우고-가져간다)의 명령 방식은 서버가 대기열에 명령을 넣고, 푸시로 기기를 깨우고, 기기가 하나씩 가져가 결과를 돌려주는 구조다. 상태를 알고 싶으면 조회 명령을 또 넣어야 한다.

```mermaid
sequenceDiagram
    participant S as MDM 서버
    participant D as 기기
    S->>D: 푸시 후 명령 DeviceInformation
    D-->>S: OSVersion 응답
    S->>D: 업데이트 명령
    D-->>S: Acknowledged
    S->>D: 다시 조회 명령
    D-->>S: 진행 상태 응답
    Note over S,D: 서버가 계속 묻고 판단한다
```

DDM에서는 서버가 선언 묶음을 바꾸고 한 번 알리기만 한다. 기기는 바뀐 선언만 가져가 적용하고, 결과를 스스로 보고한다.

```mermaid
sequenceDiagram
    participant S as MDM 서버
    participant D as 기기
    S->>D: DeclarativeManagement 명령 (토큰 포함)
    D->>S: 체크인 declaration-items
    S-->>D: 선언 목록과 ServerToken
    D->>S: 체크인 declaration/configuration/...
    S-->>D: 바뀐 선언 JSON
    Note over D: 기기가 조건을 판단해 적용
    D->>S: 체크인 status (상태 보고)
    Note over D,S: 이후 상태가 바뀔 때마다 기기가 먼저 보고
```

SwiftUI의 선언형 UI와 생각이 같다. [SwiftUI]({{ '/swiftui/declarative-view/' | relative_url }})에서 "상태가 이러면 화면은 이렇다"를 적어 두면 프레임워크가 화면을 맞추듯, DDM에서는 "기기는 이래야 한다"를 적어 두면 운영체제가 기기를 맞춘다.

DDM은 새 프로토콜이 아니다. Apple 문서는 DDM을 "기존 MDM 프로토콜에 더한 것"이라고 설명한다. 등록, 푸시, 기기 인증서는 모두 [1편]({{ '/ios/mdm/enrollment/' | relative_url }})과 [8편]({{ '/ios/mdm/apply/' | relative_url }}#갱신-달력)에서 본 그대로이고, DDM 메시지는 기존 체크인 엔드포인트로 오간다.

## 지원 현황

Apple이 밝힌 버전만 적는다.

- **iOS 15** WWDC21 세션은 DDM을 iOS 15·iPadOS 15에서, 사용자 등록(User Enrollment)일 때만 쓸 수 있다고 소개했다
- **iOS 16, macOS 13, tvOS 16** WWDC22 세션은 MDM이 지원하는 모든 등록 방식(자동 기기 등록, 프로파일 기반 등록, 사용자 등록)과 Shared iPad, macOS Ventura, tvOS 16의 기기 등록으로 넓혔다고 설명했다
- **visionOS 1.1, watchOS 10.0** 스키마의 `declarationbase.yaml`과 `DeclarativeManagement` 체크인 스키마가 적은 도입 버전이다
- **채널마다 따로 켠다** WWDC22 세션은 DDM을 쓰려는 채널마다 그 채널에서 `DeclarativeManagement` 명령을 보내야 한다고 말한다
{: .card-grid}

선언 종류마다 도입 버전이 다르다. 아래 값은 이 글 예제의 `check_schema.py`가 Apple 스키마에서 읽어 출력한 iOS 도입 버전이다.

{% include viz/bars.html title="선언별 iOS 도입 버전 (Apple 스키마)" data="활성화·암호·메일·상태 구독:15|관리 속성:16|업데이트 강제:17|업데이트 설정:18" unit="iOS" note="apple/device-management 9e7fdbe, supportedOS.iOS.introduced" %}

`softwareupdate.settings`(iOS 18.0)는 `check_schema.py` 출력이 아니라 같은 저장소의 `declarative/declarations/configurations/softwareupdate.settings.yaml`에서 직접 확인한 값이다.

소프트웨어 업데이트는 이미 DDM으로 넘어갔다. 저장소의 `mdm/commands/system.update.schedule.yaml`은 `ScheduleOSUpdate` 명령을 iOS·macOS·tvOS에서 **26.0에 사용 중단(deprecated), 27.0에 제거(removed)**로 표시하고, 대신 `com.apple.configuration.softwareupdate.enforcement.specific` 구성을 쓰라고 적는다. `AvailableOSUpdates`, `OSUpdateStatus` 명령도 iOS 기준 같은 표시(26.0 중단, 27.0 제거)이고, 제한 프로파일(`com.apple.applicationaccess.yaml`)의 `enforcedSoftwareUpdateDelay`, `forceDelayedSoftwareUpdates`, `allowRapidSecurityResponseInstallation`, `allowRapidSecurityResponseRemoval` 키도 iOS에서 26.0 중단, 27.0 제거다.

- **26.0** `ScheduleOSUpdate`가 사용 중단된 iOS 버전
- **27.0** 같은 명령이 제거된 iOS 버전
- **17.0** 업데이트 강제 선언이 도입된 iOS 버전
{: .stat-grid}

## 선언의 공통 모양

모든 선언은 같은 바깥 모양을 가진 JSON이다. `declarative/declarations/declarationbase.yaml`은 네 키를 모두 필수로 정한다.

| 키 | 뜻 | 스키마의 제약 |
| --- | --- | --- |
| `Type` | 선언 종류. `com.apple.` 다음 토큰이 `activation`, `asset`, `configuration`, `management` 중 하나 | 필수 |
| `Identifier` | 기기에 보낸 모든 선언 안에서 유일한 이름. 동기화 때 기본 키로 쓰인다 | 64옥텟을 넘지 않게. UUID를 권장 |
| `ServerToken` | 그 선언의 특정 판(revision)을 나타내는 값 | 64옥텟을 넘지 않게 |
| `Payload` | 종류별 실제 내용 | 종류별 스키마를 따른다 |
{: .compare}

Apple 문서는 `Identifier`와 `ServerToken`의 조합으로 기기가 "새로 생긴 것, 바뀐 것, 사라진 것"을 가려낸다고 설명한다. `ServerToken`은 UUID든 카운터든 상관없지만, `Payload`가 조금이라도 바뀌면 반드시 바뀌어야 한다. `declarationitemsresponse.yaml`은 더 구체적으로 "서버는 선언 내용 전체에 대해 토큰을 계산해야 한다"고 적는다. 이 글의 예제는 `Type`, `Identifier`, `Payload`를 정렬된 JSON으로 만든 뒤 SHA-256 해시의 앞 16자리를 쓴다.

## 선언의 네 종류

- **구성(Configuration)** 기기에 적용할 정책. 계정, 암호, 업데이트, 네트워크, 레거시 프로파일. 기존 프로파일의 페이로드에 해당한다
- **자산(Asset)** 구성이 참조하는 데이터. 사용자 이름·메일 주소 같은 개인 정보, 인증서·자격 증명, URL로 받는 큰 파일
- **활성화(Activation)** 어떤 구성을 언제 켤지 묶는다. 조건식(Predicate)을 가질 수 있다
- **관리(Management)** 서버와 조직 정보, 서버 기능, 조건식에서 쓸 관리 속성
{: .card-grid}

중요한 점은 **구성은 혼자서는 적용되지 않는다**는 것이다. Apple 문서는 "구성을 참조하는 활성화 중 하나라도 활성 상태면 그 구성을 적용한다"고 적는다. 활성화가 참조하지 않는 구성은 받아 두기만 하고 적용하지 않으며, 스키마에는 이때의 상태 이유 `Info.NotReferencedByActivation`이 정의돼 있다.

```mermaid
flowchart LR
    M["관리 선언<br/>properties"] -.->|"@property"| A1["활성화<br/>Predicate"]
    ST["상태 항목<br/>device.model.family"] -.->|"@status"| A1
    A1 --> C1["구성<br/>암호"]
    A1 --> C2["구성<br/>메일"]
    A2["활성화<br/>조건 없음"] --> C1
    C2 -->|"AssetReference"| AS["자산<br/>사용자 정보"]
```

관계를 정리하면 이렇다.

| 관계 | 내용 (Apple 문서) |
| --- | --- |
| 활성화 → 구성 | 다대다. 한 활성화가 여러 구성을, 한 구성이 여러 활성화에 묶일 수 있다 |
| 구성 → 자산 | 자산 하나를 여러 구성이 참조한다. 구성의 `...AssetReference` 키 값이 자산의 `Identifier`다 |
| 자산의 활성 | 활성 상태인 구성이 하나라도 참조하면 활성 |
| 관리 선언의 활성 | 항상 `false`. 활성화 과정에 참여하지 않는다 |
{: .compare}

### 활성화와 조건식

Apple 저장소의 예제(`examples/declarative/declarations/activations/simple/example2.json`)는 Apple TV에서만 구성 두 개를 켜는 활성화다. 이 글 예제의 활성화는 같은 모양으로 "iPad이면서 관리 속성 `tier`가 `pilot`인 기기"에만 업데이트 구성을 켠다.

```json
{
  "Type": "com.apple.activation.simple",
  "Identifier": "ex.act.ipad-pilot",
  "Payload": {
    "StandardConfigurations": ["ex.cfg.os-update"],
    "Predicate": "@status(device.model.family) == 'iPad' AND @property(tier) == 'pilot'"
  }
}
```

`ServerToken`은 서버가 내보낼 때 계산해 붙이므로 예제 파일에는 없다. 조건식은 Apple의 NSPredicate 문법을 따르고, DDM 데이터는 확장 항으로 감싸 참조한다.

| 확장 항 | 가리키는 것 | 예 |
| --- | --- | --- |
| `@status(...)` | 상태 항목 전체 값 | `@status(device.model.family) == 'iPad'` |
| `@key(...)` | 배열 상태 항목 안 객체의 키 | `$app.@key(identifier)` |
| `@property(...)` | 관리 속성 선언의 키 | `@property(tier) == 'pilot'` |
{: .compare}

WWDC22 세션은 배열 상태 항목을 검사하는 예로 `SUBQUERY(@status(mdm.app), $app, ($app.@key(identifier) == "com.example.app") AND ($app.@key(state) == "managed")).@count == 1` 같은 식을 보여 준다. 조건식을 판단하는 것은 **기기**다. 세션은 "조건식이 참조하는 상태 항목이 바뀌면 기기가 모든 활성화를 다시 처리한다"고 설명한다. 서버가 기기 종류를 먼저 조회해 골라 보낼 필요가 없다. Apple 문서는 문법에 맞지 않는 조건식은 오류이고 활성화가 켜지지 않는다고 적으며, 스키마에는 이때의 이유 `Error.UnableToParsePredicate`가 있다.

활성화 안의 구성이 함께 적용되는지에 대해서는 Apple 자료의 표현이 다르다. 개발자 문서의 데이터 모델 글과 Apple Platform Deployment 가이드는 활성화가 참조하는 구성을 "모두 적용하거나 하나도 적용하지 않는다(원자적)"고 설명하는 반면, 스키마 `activations/simple.yaml`의 `StandardConfigurations` 설명은 "구성 하나의 설치 실패가 다른 구성의 설치를 막지 않는다"고 적는다. 서버는 어느 쪽을 가정하지 말고, 아래에서 볼 상태 보고로 **구성마다** 결과를 확인하는 편이 안전하다.

### 관리 선언

| Type | 도입(iOS) | 하는 일 |
| --- | --- | --- |
| `com.apple.management.server-capabilities` | 15.0 | 서버의 프로토콜 버전(`Version`)과 지원 기능(`SupportedFeatures`)을 기기에 알린다 |
| `com.apple.management.organization-info` | 15.0 | 조직 이름(`Name`, 필수), 메일, URL |
| `com.apple.management.properties` | 16.0 | 서버가 정한 임의의 키·값. 조건식에서 `@property`로 쓴다 |
{: .compare}

관리 속성은 기기를 그룹으로 나누는 데 쓴다. WWDC22 세션의 예는 교사에게 기기를 배정할 때 역할 목록만 담은 속성 선언을 보내 그 역할의 구성을 켜는 방식이다. 속성 선언을 여러 개 보내도 되지만 키는 모두 달라야 한다. 세션은 키가 겹치면 그중 하나가 임의로 골라져 결과를 예측할 수 없다고 경고한다.

Apple 문서는 서버가 DDM을 켤 때 `server-capabilities` 선언을 보내라고 하고, 반대로 기기는 지원하는 선언 종류와 상태 항목 목록을 `management.client-capabilities` 상태 항목으로 알린다. 서버는 이 값을 **등록마다** 저장하고, 기기가 지원한다고 알리지 않은 선언은 보내지 않아야 한다. 문서는 지원 목록이 기기 종류나 OS 버전만으로 정해지지 않을 수 있다고 적는다.

### 자산

자산은 구성에서 개인별 데이터와 큰 데이터를 떼어 낸 것이다. 예제의 메일 계정 구성은 사용자 이름과 주소를 자산으로 받는다.

```json
{
  "Type": "com.apple.asset.useridentity",
  "Identifier": "ex.asset.user-identity",
  "Payload": { "FullName": "Kim Example", "EmailAddress": "kim@example.com" }
}
```

```json
{
  "Type": "com.apple.configuration.account.mail",
  "Identifier": "ex.cfg.mail",
  "Payload": {
    "VisibleName": "Work Mail",
    "UserIdentityAssetReference": "ex.asset.user-identity",
    "IncomingServer": { "ServerType": "IMAP", "HostName": "imap.example.com", "AuthenticationMethod": "None" },
    "OutgoingServer": { "HostName": "smtp.example.com", "AuthenticationMethod": "None" }
  }
}
```

자산만 바꾸면 그것을 참조하는 구성은 그대로 두고 개인 정보만 갱신된다. 큰 파일은 `com.apple.asset.data`(iOS 17.0)처럼 `Payload.Reference.DataURL`에 URL을 넣어 기기가 필요할 때 내려받게 한다. Apple 문서는 이 방식으로 큰 데이터의 배포를 CDN 같은 별도 서비스로 넘길 수 있다고 설명한다.

### 구성 예: 상태 구독, 암호, 레거시 프로파일

상태 구독도 구성이다. 서버가 받고 싶은 상태 항목을 적어 둔다. `StatusItems`의 `combinetype`은 `set-union`이라, 구독 선언이 여럿이면 합집합이 된다.

```json
{
  "Type": "com.apple.configuration.management.status-subscriptions",
  "Identifier": "ex.cfg.status-subs",
  "Payload": {
    "StatusItems": [
      { "Name": "device.identifier.serial-number" },
      { "Name": "device.model.family" },
      { "Name": "device.operating-system.version" },
      { "Name": "passcode.is-compliant" },
      { "Name": "softwareupdate.install-state" },
      { "Name": "softwareupdate.pending-version" }
    ]
  }
}
```

암호 구성(`passcode.settings.yaml`)도 키마다 합치는 규칙이 있다. `MinimumLength`(0~16)는 `number-max`라 여러 구성 중 가장 큰 값이, `MaximumFailedAttempts`(2~11)는 `number-min`이라 가장 작은 값이 이긴다. 범위 밖 값은 스키마 위반이다.

모든 설정이 선언으로 나와 있지는 않다. `com.apple.configuration.legacy`(iOS 15.0)는 `ProfileURL`에 기존 [구성 프로파일]({{ '/ios/mdm/mdm-policy-profiles/' | relative_url }}) 주소를 넣어 기기가 그 프로파일을 받아 설치하게 한다. 기존 프로파일을 버리지 않고도 조건식과 상태 보고를 쓸 수 있어 옮기는 중간 단계에서 유용하다.

### 소프트웨어 업데이트 강제

```json
{
  "Type": "com.apple.configuration.softwareupdate.enforcement.specific",
  "Identifier": "ex.cfg.os-update",
  "Payload": {
    "TargetOSVersion": "27.2",
    "TargetLocalDateTime": "2027-01-15T18:00:00",
    "DetailsURL": "https://it.example.com/os-update"
  }
}
```

버전과 날짜는 예시다. 스키마 `softwareupdate.enforcement.specific.yaml`이 적은 규칙을 정리하면 이렇다.

| 항목 | 내용 |
| --- | --- |
| `TargetOSVersion` | 필수. 설치할 OS 버전. 부 버전만 적으면 패치 버전은 설치하지 않는다 |
| `TargetBuildVersion` | 선택. 빌드 번호. 시드(베타) 기간 시험용. 보충 버전 식별자(예: `20A242a`)를 포함할 수 있다 |
| `TargetLocalDateTime` | 필수. 강제 설치 시각. `yyyy-mm-ddThh:mm:ss` 형식이며 시간대 오프셋이 없다. 기기 현지 시각 기준이다 |
| `DetailsURL` | 선택. 조직이 제공하는 안내 페이지 |
| 기한에 기기가 꺼져 있으면 | 재시작 1시간 뒤, 또는 배터리 같은 조건이 갖춰질 때 강제한다 |
| 맞는 업데이트가 없으면 | 구성은 활성으로 남지만 업데이트하지 못한다. 나중에 나오면 처리한다 |
| 관련 상태 항목 | `softwareupdate.install-state`, `pending-version`, `failure-reason`, `install-reason` |
{: .compare}

같은 파일은 서버가 Apple GDMF 서비스(`https://gdmf.apple.com/v2/pmv`)로 받을 수 있는 버전을 확인해 관리자에게 보여 주고, 더는 제공되지 않는 버전을 쓰는 구성을 거둬들이라고 권한다. 조회는 하루 한 번을 넘지 말라고 적혀 있다. 보충 업데이트(예: `16.1 (a)`)는 기반 버전(`16.1`)이 깔린 기기에만 설치되므로, 더 오래된 기기는 구성 두 개로 단계를 나눠야 한다.

## 서버 쪽 흐름

### 1. DDM 켜기: DeclarativeManagement 명령

DDM은 기존 MDM 명령 `DeclarativeManagement`로 켠다. 스키마 `mdm/commands/declarativemanagement.yaml`은 이 명령이 "처음 보낼 때는 기기의 선언형 관리 엔진을 켜고, 이후에는 동기화를 일으킨다"고 적는다. 감독(Supervised)이 필요 없고 사용자 등록에서도 허용된다. 선택 키 `Data`에는 Base64로 인코딩한 `TokensResponse` JSON을 담는다. 예제 서버가 만든 명령은 이렇다.

```xml
<dict>
	<key>Command</key>
	<dict>
		<key>Data</key>
		<data>
		eyJTeW5jVG9rZW5zIjp7IkRlY2xhcmF0aW9uc1Rva2VuIjoiMjZiZDg3M2Nm
		MTU3N2EwYSIsIlRpbWVzdGFtcCI6IjIwMjYtMTItMTdUMDk6MDA6MDBaIn19
		</data>
		<key>RequestType</key>
		<string>DeclarativeManagement</string>
	</dict>
	<key>CommandUUID</key>
	<string>0001_DeclarativeManagement</string>
</dict>
```

`Data`를 풀면 `{"SyncTokens":{"DeclarationsToken":"26bd873cf1577a0a","Timestamp":"2026-12-17T09:00:00Z"}}`이다. Apple 저장소의 예제(`examples/mdm/commands/declarativemanagement/example1.plist`)도 같은 모양의 `SyncTokens`(`Timestamp`, `DeclarationsToken`)를 담는다. 기기는 일반 명령처럼 `Acknowledged`로 응답한다(`example2.plist`).

서버가 선언을 바꾼 뒤 기기에 알릴 때도 같은 명령을 다시 보낸다. 명령은 [2편]({{ '/ios/mdm/commands/' | relative_url }})의 대기열과 푸시를 그대로 탄다.

### 2. 체크인 메시지

이후 기기는 **체크인 엔드포인트**(`CheckInURL`, 없으면 `ServerURL`)에 plist를 보낸다. 스키마 `mdm/checkin/declarativemanagement.yaml`의 키는 이렇다.

| 키 | 필수 | 내용 |
| --- | --- | --- |
| `MessageType` | 예 | 항상 `DeclarativeManagement` |
| `Endpoint` | 예 | `tokens`, `declaration-items`, `status`, `declaration/<종류>/<Identifier>` |
| `Data` | 선택 | `status`일 때 Base64로 인코딩한 `StatusReport` JSON |
| `UDID` | 기기 등록일 때 | 사용자 등록에서는 금지 |
| `EnrollmentID` | 사용자 등록일 때 | 등록마다 달라지는 식별자 |
| `UserShortName`, `UserID` 등 | 채널별 | macOS 사용자 채널, Shared iPad 사용자 채널 |
{: .compare}

요청은 plist지만 **응답 본문은 JSON**이다. 서버는 `UDID`나 `EnrollmentID`로 기기를 찾되, 그 값이 요청에 쓰인 기기 ID 인증서의 기기와 같은지 확인해야 한다([2편]({{ '/ios/mdm/commands/' | relative_url }}#요청-검증)).

### 3. 엔드포인트와 응답

| Endpoint | 기기가 묻는 것 | 서버 응답 (Apple 문서) |
| --- | --- | --- |
| `tokens` | "바뀐 게 있나?" | 200, `TokensResponse` JSON |
| `declaration-items` | "지금 선언 목록은?" | 200, `DeclarationItemsResponse` JSON |
| `declaration/<종류>/<Identifier>` | "이 선언을 달라" | 200, 선언 JSON. 서버에 없으면 **404**이고, 기기는 그 선언을 지운다 |
| `status` | (기기가 상태를 보냄) | 200, 빈 본문 |
{: .compare}

`<종류>`는 `activation`, `asset`, `configuration`, `management` 중 하나다. `Type` 전체가 아니라 이 네 단어 중 하나라는 점을 틀리기 쉽다.

`DeclarationItemsResponse`(`declarative/protocol/declarationitemsresponse.yaml`)는 네 배열(`Activations`, `Configurations`, `Assets`, `Management`, 모두 필수)과 `DeclarationsToken`을 가진다. 각 원소는 `Identifier`와 `ServerToken`뿐이다. 예제 서버의 응답 일부는 이렇다(구성 4개와 관리 3개는 줄였다).

```json
{
  "Declarations": {
    "Activations": [
      { "Identifier": "ex.act.baseline", "ServerToken": "78e1c032078add2b" },
      { "Identifier": "ex.act.ipad-pilot", "ServerToken": "c3d3ef09aff28efa" },
      { "Identifier": "ex.act.sales-mail", "ServerToken": "aaeaf71cde4822ca" }
    ],
    "Assets": [
      { "Identifier": "ex.asset.user-identity", "ServerToken": "3f80eb5e05143023" }
    ],
    "Configurations": [
      { "Identifier": "ex.cfg.mail", "ServerToken": "927b7b36a77e4c16" },
      { "Identifier": "ex.cfg.passcode", "ServerToken": "acd487995f7d24ee" }
    ],
    "Management": [
      { "Identifier": "ex.mgmt.server-capabilities", "ServerToken": "68bcfc45a048f592" }
    ]
  },
  "DeclarationsToken": "26bd873cf1577a0a"
}
```

### 토큰 세 가지

| 토큰 | 어디에 | 무엇이 바뀌면 바뀌나 | 기기가 쓰는 법 |
| --- | --- | --- | --- |
| `ServerToken` | 선언 하나, 목록의 각 원소 | 그 선언의 내용 | 가진 것과 다르면 그 선언만 다시 받는다 |
| `DeclarationsToken` | `SyncTokens`, 목록 응답 | 선언 집합(추가, 삭제, 어느 하나의 `ServerToken`) | 지난번과 다르면 목록을 다시 받는다 |
| `Timestamp` | `SyncTokens` | 서버 쪽 마지막 변경 시각 | 예제 서버는 선언을 바꿀 때 갱신한다 |
{: .compare}

`DeclarationsToken`을 만드는 방법은 Apple이 정하지 않는다. 스키마는 "기기가 선언 변경을 알아채는 데 쓴다"고만 한다. 예제 서버는 모든 선언의 `종류:Identifier:ServerToken` 줄을 정렬해 해시한다. 이렇게 하면 같은 선언 집합에서는 언제나 같은 값이 나오고, 선언 하나만 바뀌어도 값이 바뀐다.

전체 흐름을 한 장으로 그리면 이렇다.

```mermaid
sequenceDiagram
    participant S as MDM 서버
    participant A as APNs
    participant D as 기기
    S->>A: 푸시 요청
    A->>D: MDM 푸시
    D->>S: PUT ServerURL, Status Idle
    S-->>D: DeclarativeManagement 명령, Data=TokensResponse
    D->>S: Acknowledged
    D->>S: 체크인 Endpoint=declaration-items
    S-->>D: 목록과 DeclarationsToken
    loop 새로 생기거나 ServerToken이 바뀐 선언마다
        D->>S: 체크인 Endpoint=declaration/종류/Identifier
        S-->>D: 선언 JSON 또는 404
    end
    Note over D: 사라진 선언 제거, 조건식 평가, 적용
    D->>S: 체크인 Endpoint=status, Data=StatusReport
    S-->>D: 200 빈 본문
```

WWDC21 세션은 명령을 처리한 기기가 `declaration-items`부터 요청하고, 받은 목록을 이전에 받은 선언과 비교해 새것·바뀐 것·사라진 것을 가린 뒤, 새것과 바뀐 것만 하나씩 요청한다고 설명한다. 모든 선언을 받은 뒤에 정책을 적용하고, 적용이 끝나면 상태 보고를 보낸다. `tokens` 엔드포인트는 기기가 현재 동기화 토큰을 따로 물을 때 쓴다.

기기 쪽 판단을 단계로 보면 이렇다. 아래 예제의 가짜 기기도 이 순서를 따른다.

1. **동기화 계기** `DeclarativeManagement` 명령을 받거나 `tokens`로 현재 토큰을 받는다
2. **`DeclarationsToken`이 지난번과 달라졌나?**
   - 아니오: 아무것도 하지 않는다
   - 예: 다음 단계로
3. **목록 받기** `declaration-items`로 선언별 `Identifier`와 `ServerToken`을 받는다
4. **바뀐 선언만 받기** 없거나 `ServerToken`이 다른 선언만 `declaration/<종류>/<Identifier>`로 받는다
5. **서버가 404를 줬나?**
   - 예: 그 선언을 기기에서 지운다
   - 아니오: 받은 선언을 저장한다
6. **정리와 적용** 목록에서 사라진 선언을 지우고, 조건식을 평가해 활성화를 켜고 끈다
7. **상태 보고** 바뀐 상태를 `status`로 보낸다
{: .logic-flow data-title="기기가 선언을 동기화하는 흐름"}

### 4. 상태 보고

상태 보고(`declarative/protocol/statusreport.yaml`)는 세 키를 가진다.

| 키 | 필수 | 내용 |
| --- | --- | --- |
| `StatusItems` | 예 | 상태 항목. 점으로 나뉜 이름이 중첩 사전이 된다 |
| `Errors` | 예 | 값을 돌려줄 수 없는 상태 항목의 오류 배열. 원소는 `StatusItem`과 `Reasons`(`Code`, `Description`, `Details`) |
| `FullReport` | 아니오 | `true`면 증분이 아닌 전체 보고. 스키마상 iOS 17.0, macOS 14.0부터 |
{: .compare}

상태 항목 이름 `device.identifier.serial-number`는 JSON에서 `{"device": {"identifier": {"serial-number": ...}}}`가 된다. Apple 저장소의 상태 예제(`examples/declarative/status/*/example1.json`)가 모두 이 모양이다.

언제 보고가 오는지는 이렇게 정리된다.

- **구독한 항목이 바뀔 때** 바뀐 항목만 담은 증분 보고가 온다. WWDC22 세션은 기기가 최대 1분 정도의 간격으로 변경을 모아 보낸다고 설명한다. 빠르지만 즉시는 아니다
- **구독 선언이 활성화될 때** 구독한 항목의 첫 보고가 온다
- **하루 한 번쯤** `FullReport: true`인 전체 보고가 온다. 서버가 놓친 증분 보고를 복구하라는 용도다
- **`management.`으로 시작하는 항목** 구독하지 않아도 항상 보고된다. 선언의 적용 상태(`management.declarations`)와 기기 기능(`management.client-capabilities`)이 여기에 속한다
{: .card-grid}

배열 상태 항목(예: `app.managed.list`)은 증분으로 보고되며, 스키마상 지워진 원소는 `_removed: true`와 식별 키만 담겨 온다. 서버는 받은 보고를 덮어쓰지 말고 **기기별 상태에 합쳐야** 한다.

### 서버는 어떻게 "적용됐는지" 아나

`management.declarations`(`declarative/status/management.declarations.yaml`)가 답이다. 기기가 처리한 선언마다 다음 값을 보낸다. 아래 값은 예제의 가상 보고에서 가져왔다.

```json
{
  "identifier": "ex.cfg.mail",
  "server-token": "927b7b36a77e4c16",
  "active": false,
  "valid": "invalid",
  "reasons": [
    { "code": "Error.ConfigurationCannotBeApplied", "details": { "Error": "예시: 서버에 연결할 수 없음" } }
  ]
}
```

여기서 키 이름은 소문자 케밥 표기(`server-token`)다. 선언 쪽의 `ServerToken`과 표기가 다르다. `valid`는 `valid`, `invalid`, `unknown`(아직 검사 전) 중 하나이고, `invalid`면 `reasons`에 이유가 담긴다. 이유 코드는 `declarationbase.yaml`에 정의돼 있다.

| 코드 | 뜻 (스키마 설명을 옮김) |
| --- | --- |
| `Error.ConfigurationCannotBeApplied` | 구성을 기기에 적용할 수 없다 |
| `Error.ConfigurationNotSupported` | 이 플랫폼, 범위, 등록 방식에서 지원하지 않는 구성이다 |
| `Error.MissingAssets` / `Error.MissingConfigurations` | 참조한 자산·구성이 기기에 없다 |
| `Error.UnknownPayloadKeys` | 모르는 페이로드 키가 있다 |
| `Error.UnableToParsePredicate` | 조건식을 해석할 수 없다 |
| `Error.ConfigurationFailed` | 구성이 실패해 그 구성이 쓰는 자산을 활성화하지 못했다 |
| `Info.Predicate` | 조건식이 거짓으로 평가됐다 |
| `Info.NotReferencedByActivation` | 어떤 활성화도 참조하지 않는 구성이다 |
{: .compare}

서버는 자기가 가진 선언 목록과 이 보고를 맞대어 판정한다. 예제 서버의 `analyze()`는 다음 순서로 판정한다.

1. **기기가 이 `Identifier`를 보고했나?**
   - 아니오: `미보고`. 아직 동기화 전이거나 보고 전이다
   - 예: 다음 단계로
2. **보고된 `server-token`이 서버의 `ServerToken`과 같나?**
   - 아니오: `이전 버전`. 기기가 아직 최신 판을 받지 않았다
   - 예: 다음 단계로
3. **`valid`가 `invalid`인가?**
   - 예: `실패`. `reasons`의 코드를 기록한다
   - 아니오: 다음 단계로
4. **관리 선언인가?**
   - 예: `수신`. 관리 선언의 `active`는 항상 `false`라 비활성으로 보면 안 된다
   - 아니오: 다음 단계로
5. **`active`가 `true`인가?**
   - 아니오: `비활성`. 조건식이 거짓(`Info.Predicate`)이거나 참조가 없다
   - 예: `적용됨`
6. **기기만 가진 선언** 서버에 없는 `identifier`는 `서버에 없음`. 다음 동기화 때 기기가 지운다
{: .logic-flow data-title="선언별 적용 결과 판정"}

`valid`가 `unknown`이면 `확인 전`으로 따로 둔다. 토큰 비교(2단계)를 빼먹으면 기기가 **이전 판**을 `valid`·`active`로 보고하는 동안 서버가 그것을 새 판의 성공으로 기록하게 된다.

## Python으로 만든 최소 DDM 처리기

### 예제 실행

[전체 소스 다운로드]({{ '/assets/examples/ios/ddm.zip' | relative_url }})를 풀고 `ddm` 폴더에서 실행한다. Python 3.13.18에서 확인했다. `ddm_server.py`, `make_samples.py`, `demo.py`는 표준 라이브러리(`plistlib`, `json`, `hashlib`, `http.server`, `urllib`)만 쓴다. 스키마 검사(`check_schema.py`)에만 PyYAML 6.0.3이 필요하다. iPhone이나 Mac 없이 서버 쪽 처리만 확인하는 예제이고, 실제 기기와는 통신하지 않았다.

```bash
python3 make_samples.py          # samples/에 체크인 plist와 상태 보고 JSON 생성
python3 ddm_server.py samples/checkin-1-tokens.plist samples/checkin-3-declaration-passcode.plist \
  samples/checkin-4-declaration-missing.plist samples/checkin-5-status.plist
python3 demo.py                  # 로컬 HTTP 서버 + 가짜 기기
git clone --depth 1 https://github.com/apple/device-management.git
python3 check_schema.py device-management   # 선택: Apple 스키마로 검사
```

| 파일 | 하는 일 |
| --- | --- |
| `declarations/*.json` | 서버가 원하는 상태: 관리 3, 자산 1, 구성 4, 활성화 3 |
| `ddm_server.py` | 토큰 계산, 목록·선언 응답, 체크인 처리, 상태 누적과 판정, HTTP 서버 |
| `make_samples.py` | 체크인 본문 6개와 상태 보고 2개를 만든다 |
| `demo.py` | 가짜 기기가 HTTP로 동기화, 변경, 상태 보고, 404 삭제를 거친다 |
| `check_schema.py` | Apple 스키마로 키, 값 범위, 상태 항목 이름, 도입 버전을 검사한다 |
{: .compare}

상태 보고 샘플의 값(메일 구성이 실패하고 iPad 조건식이 거짓인 상황)은 설명을 위해 Apple 스키마 모양에 맞춰 **만든 가상의 값**이다. 실제 기기가 같은 상황에서 같은 이유 코드를 보낸다는 뜻은 아니다. 요청 인증도 넣지 않았다.

### 토큰과 체크인 처리

핵심 함수 셋이다.

```python
def server_token(decl: dict) -> str:
    """선언 내용 전체(Type, Identifier, Payload)의 해시. 내용이 바뀌면 반드시 바뀐다."""
    body = {k: decl[k] for k in ("Type", "Identifier", "Payload")}
    return hashlib.sha256(canonical(body)).hexdigest()[:16]

def declarations_token(self) -> str:
    lines = sorted(f"{kind_of(d['Type'])}:{i}:{d['ServerToken']}" for i, d in self.decls.items())
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()[:16]

def handle_checkin(self, body: bytes) -> tuple[int, bytes]:
    msg = plistlib.loads(body)
    if msg.get("MessageType") != "DeclarativeManagement":
        return 400, b""
    device = msg.get("UDID") or msg.get("EnrollmentID") or "unknown"
    ep = msg.get("Endpoint", "")
    if ep == "tokens":
        return 200, canonical(self.tokens_response())
    if ep == "declaration-items":
        return 200, canonical(self.declaration_items())
    if ep.startswith("declaration/"):
        parts = ep.split("/", 2)
        if len(parts) != 3 or parts[1] not in KINDS:
            return 400, b""
        d = self.declaration(parts[1], parts[2])
        return (200, canonical(d)) if d else (404, b"")
    if ep == "status":
        report = json.loads(msg["Data"])  # plistlib이 <data>를 이미 bytes로 풀어 준다
        self.ingest_status(device, report)
        return 200, b""
    return 400, b""
```

`canonical()`은 키를 정렬하고 공백을 없앤 JSON이다. 같은 내용이면 같은 바이트가 나와 토큰이 흔들리지 않는다. 토큰은 SHA-256 16진수 64자 중 앞 16자만 쓴다. 64자 전체도 스키마의 "64옥텟 이하"에 들어가지만, 출력을 읽기 쉽게 줄였다. plist의 `<data>`는 Base64이고 `plistlib`이 읽을 때 바이트로 풀어 주므로, `status`의 `Data`를 다시 Base64로 디코드하지 않는다.

### 샘플 체크인 처리 결과

`ddm_server.py`에 샘플 체크인 본문 4개를 차례로 넣은 실제 출력이다.

```text
== checkin-1-tokens.plist  Endpoint=tokens  -> HTTP 200
{
  "SyncTokens": {
    "DeclarationsToken": "26bd873cf1577a0a",
    "Timestamp": "2026-12-17T00:00:00Z"
  }
}
== checkin-3-declaration-passcode.plist  Endpoint=declaration/configuration/ex.cfg.passcode  -> HTTP 200
{
  "Identifier": "ex.cfg.passcode",
  "Payload": {
    "MaximumFailedAttempts": 10,
    "MinimumLength": 6,
    "RequirePasscode": true
  },
  "ServerToken": "acd487995f7d24ee",
  "Type": "com.apple.configuration.passcode.settings"
}
== checkin-4-declaration-missing.plist  Endpoint=declaration/configuration/ex.cfg.removed  -> HTTP 404
== checkin-5-status.plist  Endpoint=status  -> HTTP 200
== 상태 판정: 00008110-000A1B2C3D4E801E
  activation    ex.act.baseline              적용됨
  activation    ex.act.ipad-pilot            비활성  (Info.Predicate)
  activation    ex.act.sales-mail            적용됨
  asset         ex.asset.user-identity       비활성  (Error.ConfigurationFailed)
  configuration ex.cfg.mail                  실패  (Error.ConfigurationCannotBeApplied)
  configuration ex.cfg.os-update             비활성
  configuration ex.cfg.passcode              적용됨
  configuration ex.cfg.status-subs           적용됨
  management    ex.mgmt.org-info             수신
  management    ex.mgmt.properties           수신
  management    ex.mgmt.server-capabilities  수신
```

`checkin-5-status.plist`의 `Data`는 상태 보고 JSON 2016바이트를 Base64로 담은 것이다. 판정을 보면 iPhone이라 iPad 조건식이 거짓이 되고(`Info.Predicate`), 그 활성화만 참조하는 업데이트 구성도 비활성으로 남는다. 메일 구성이 실패하자 그 구성만 쓰는 사용자 정보 자산도 비활성이 된다.

### 가짜 기기와의 전체 동기화

`demo.py`는 로컬 HTTP 서버를 띄우고, 가짜 기기가 PUT으로 체크인하며 동기화한다. 시계는 출력이 매번 같도록 부를 때마다 1분씩 가는 가짜 시계를 쓴다. 실제 출력 전체다.

```text
1) 보내기 전 검사
  선언 11개, 기기가 알린 지원 Type 49개, 문제 0개
  (일부러 틀린 선언을 넣어 본 결과)
  - ex.act.sales-mail: 없는 구성 ex.cfg.vpn 참조
  - ex.cfg.orphan: 어떤 활성화도 참조하지 않음 (기기는 적용하지 않는다)

2) DDM을 켜는 MDM 명령
  RequestType=DeclarativeManagement  Data(Base64 풀면)={"SyncTokens":{"DeclarationsToken":"26bd873cf1577a0a","Timestamp":"2026-12-17T09:00:00Z"}}

3) 동기화
[첫 동기화] 토큰 26bd873cf1577a0a: 받음 11개, 지움 0개, 보유 11개 (요청 13번)
[다시 동기화] DeclarationsToken 26bd873cf1577a0a 그대로 -> 할 일 없음 (요청 1번)
[상태 보고] status-report-1.json (3429바이트) -> HTTP 200
  activation    ex.act.baseline              적용됨
  activation    ex.act.ipad-pilot            비활성  (Info.Predicate)
  activation    ex.act.sales-mail            적용됨
  asset         ex.asset.user-identity       비활성  (Error.ConfigurationFailed)
  configuration ex.cfg.mail                  실패  (Error.ConfigurationCannotBeApplied)
  configuration ex.cfg.os-update             비활성
  configuration ex.cfg.passcode              적용됨
  configuration ex.cfg.status-subs           적용됨
  management    ex.mgmt.org-info             수신
  management    ex.mgmt.properties           수신
  management    ex.mgmt.server-capabilities  수신
  passcode.is-compliant = False, device.model.family = iPhone

4) 서버가 선언을 바꾼다 (암호 최소 길이 6 -> 8, iPad 시범 업데이트 제거)
  asset         ex.asset.user-identity       비활성  (Error.ConfigurationFailed)
  configuration ex.cfg.mail                  실패  (Error.ConfigurationCannotBeApplied)
  configuration ex.cfg.passcode              이전 버전  (기기 acd487995f7d24ee / 서버 9b112f0a4424e350)
  activation    ex.act.ipad-pilot            서버에 없음  (다음 동기화 때 기기가 지운다)
  configuration ex.cfg.os-update             서버에 없음  (다음 동기화 때 기기가 지운다)
  동기화를 일으키는 명령의 Data={"SyncTokens":{"DeclarationsToken":"28cc515bed9b2131","Timestamp":"2026-12-17T09:03:00Z"}}
[변경 후 동기화] 토큰 28cc515bed9b2131: 받음 1개, 지움 2개, 보유 9개 (요청 3번)
    받은 것: ex.cfg.passcode
    지운 것: ex.act.ipad-pilot, ex.cfg.os-update
[상태 보고] status-report-2.json (2438바이트) -> HTTP 200
  activation    ex.act.baseline              적용됨
  activation    ex.act.sales-mail            적용됨
  asset         ex.asset.user-identity       비활성  (Error.ConfigurationFailed)
  configuration ex.cfg.mail                  실패  (Error.ConfigurationCannotBeApplied)
  configuration ex.cfg.passcode              적용됨
  configuration ex.cfg.status-subs           적용됨
  management    ex.mgmt.org-info             수신
  management    ex.mgmt.properties           수신
  management    ex.mgmt.server-capabilities  수신
  passcode.is-compliant = True, device.model.family = iPhone (증분 보고라 앞의 값 유지)

5) 지운 선언을 직접 요청하면
  declaration/configuration/ex.cfg.os-update -> HTTP 404
```

출력에서 읽을 점은 넷이다.

- **보내기 전 검사** 기기가 알린 지원 목록은 Apple 저장소의 `management.client-capabilities` 예제(지원 Type 49개)를 그대로 썼다. 없는 구성을 참조하거나 어떤 활성화도 참조하지 않는 구성은 서버에서 미리 잡을 수 있다
- **요청 수** 첫 동기화는 `tokens`, `declaration-items`, 선언 11개로 13번이다. 토큰이 같으면 1번, 선언 하나를 바꾸고 둘을 지우면 3번(`tokens`, 목록, 바뀐 선언 1개)으로 끝난다
- **이전 버전** 서버가 암호 구성을 바꾼 직후, 기기가 다시 보고하기 전까지는 `이전 버전`으로 판정된다. 기기가 새 토큰으로 보고하자 `적용됨`이 된다
- **증분 보고** 두 번째 보고는 `passcode.is-compliant`와 선언 상태만 담았다. `device.model.family`는 앞 보고의 값이 유지된다
{: .card-grid}

{% include viz/bars.html title="동기화 한 번에 든 체크인 요청 수" data="첫 동기화:13|변화 없음:1|1개 변경·2개 삭제:3" unit="번" note="demo.py, 선언 11개, 가짜 기기" %}

예제는 `management.declarations`를 받을 때마다 통째로 바꾼다. 이 항목의 스키마에는 다른 배열 항목에 있는 `_removed` 키가 없기 때문에 내린 설계 선택이며, Apple 문서가 이렇게 하라고 정한 것은 아니다. 다른 상태 항목은 기존 값에 합치고, `FullReport`가 `true`면 기기 상태를 비운 뒤 새로 채운다.

### Apple 스키마로 선언 검사

`check_schema.py`에 Apple 저장소를 넘긴 실제 출력이다.

```text
스키마: 선언 60종, 상태 항목 63종
ex.mgmt.server-capabilities  iOS 15.0  macOS 13.0  declarative/declarations/management/server-capabilities.yaml  OK
ex.mgmt.org-info             iOS 15.0  macOS 13.0  declarative/declarations/management/organization-info.yaml  OK
ex.mgmt.properties           iOS 16.0  macOS 13.0  declarative/declarations/management/properties.yaml  OK
ex.asset.user-identity       iOS 15.0  macOS 13.0  declarative/declarations/assets/useridentity.yaml  OK
    상태 device.identifier.serial-number    iOS 16.0  macOS 13.0
    상태 device.model.family                iOS 15.0  macOS 13.0
    상태 device.operating-system.version    iOS 15.0  macOS 13.0
    상태 passcode.is-compliant              iOS 16.0  macOS n/a
    상태 softwareupdate.install-state       iOS 17.0  macOS 14.0
    상태 softwareupdate.pending-version     iOS 17.0  macOS 14.0
ex.cfg.status-subs           iOS 15.0  macOS 13.0  declarative/declarations/configurations/management.status-subscriptions.yaml  OK
ex.cfg.passcode              iOS 15.0  macOS 13.0  declarative/declarations/configurations/passcode.settings.yaml  OK
ex.cfg.os-update             iOS 17.0  macOS 14.0  declarative/declarations/configurations/softwareupdate.enforcement.specific.yaml  OK
ex.cfg.mail                  iOS 15.0  macOS 13.0  declarative/declarations/configurations/account.mail.yaml  OK
ex.act.baseline              iOS 15.0  macOS 13.0  declarative/declarations/activations/simple.yaml  OK
ex.act.ipad-pilot            iOS 15.0  macOS 13.0  declarative/declarations/activations/simple.yaml  OK
ex.act.sales-mail            iOS 15.0  macOS 13.0  declarative/declarations/activations/simple.yaml  OK
틀린 암호 구성 검사:
  - 범위 밖: MinimumLength=20 ({'min': 0, 'max': 16})
  - 모르는 키: MaxFailedAttempts
```

`passcode.is-compliant`는 macOS에서 `n/a`다. 같은 구독 선언을 Mac에 보내면 이 항목은 받을 수 없다. 키 이름의 철자 실수(`MaxFailedAttempts`)는 기기에서 `Error.UnknownPayloadKeys`가 될 수 있는 실수인데, 서버에서 스키마로 먼저 잡을 수 있다.

## 기존 MDM에서 옮기는 순서

1. **DDM 켜기**: 등록 직후 `DeclarativeManagement` 명령을 보내고, `server-capabilities` 선언을 함께 둔다. 기기가 보낸 `management.client-capabilities`를 등록마다 저장한다.
2. **상태 구독부터**: 폴링하던 정보(OS 버전, 암호 준수 등)를 상태 구독으로 옮긴다. 서버의 조회 명령이 가장 먼저 줄어든다.
3. **소프트웨어 업데이트**: `ScheduleOSUpdate`를 업데이트 강제 선언으로 바꾼다. 스키마상 iOS 27.0에서 제거된 명령이라 가장 급하다.
4. **나머지 설정**: 같은 기능의 선언이 있으면 옮기고, 없으면 레거시 프로파일 구성으로 감싸 조건식을 붙인다.
5. **명령은 남는 곳에만**: 잠금, 초기화, 분실 모드처럼 "지금 한 번 하는" 행동은 계속 [MDM 명령]({{ '/ios/mdm/commands/' | relative_url }})으로 한다. DDM은 계속 유지돼야 하는 상태를 위한 것이다.
{: .steps}

## 흔한 실수

| 실수 | 결과 | 대신 할 일 |
| --- | --- | --- |
| `Payload`를 바꾸고 `ServerToken`은 그대로 둔다 | 기기가 바뀐 줄 몰라 옛 내용을 계속 쓴다 | 내용 전체의 해시로 토큰을 계산한다 |
| 구성만 보내고 활성화를 빠뜨린다 | 기기는 받아만 두고 적용하지 않는다(`Info.NotReferencedByActivation`) | 보내기 전에 모든 구성이 활성화에 묶였는지 검사한다 |
| `declaration/` 경로의 두 번째 칸에 `Type` 전체를 기대한다 | 라우팅이 실패해 선언을 내려주지 못한다 | `activation`, `asset`, `configuration`, `management` 중 하나로 처리한다 |
| 지운 선언을 빈 200으로 응답한다 | Apple 문서가 정한 삭제 신호(404)가 아니다 | 서버에 없으면 404를 돌려준다 |
| 상태 보고를 받을 때마다 덮어쓴다 | 증분 보고라 앞에서 받은 항목이 사라진다 | 기기별 상태에 합치고, `FullReport`일 때만 새로 채운다 |
| `valid`·`active`만 보고 성공으로 기록한다 | 기기가 보고한 것이 이전 판일 수 있다 | `server-token`이 서버 값과 같은지 먼저 비교한다 |
| 관리 선언의 `active: false`를 실패로 본다 | 관리 선언은 항상 `false`다 | 관리 선언은 `valid`만 본다 |
| `management.declarations`를 구독하려고 애쓴다 | 필요 없다. `management.` 항목은 항상 보고된다 | 구독에는 기기·암호·업데이트 같은 항목만 넣는다 |
| 관리 속성 키를 여러 선언에 겹쳐 쓴다 | 조건식이 어느 값을 쓸지 예측할 수 없다 | 키를 선언마다 다르게 둔다 |
| 기기가 지원한다고 알리지 않은 Type을 보낸다 | 적용되지 않는다. 스키마에는 `Error.UnknownDeclarationType`이 있다 | `management.client-capabilities`로 걸러 보낸다 |
| 업데이트 구성에 시간대를 붙인 날짜를 넣는다 | 스키마 형식(`yyyy-mm-ddThh:mm:ss`, 오프셋 없음) 위반 | 기기 현지 시각으로 적는다 |
{: .compare}

## 정리

- DDM은 명령 대신 원하는 상태를 선언하고, 기기가 스스로 적용하고 바뀐 상태를 먼저 보고하는 방식이다. 기존 MDM 체크인 위에서 JSON으로 오간다.
- 선언은 구성(무엇을), 자산(구성이 쓰는 데이터), 활성화(언제), 관리(서버 정보) 네 종류다. 구성은 활성화가 참조해야 적용되고, 조건식은 기기가 `@status`, `@property`로 판단한다.
- 서버는 `DeclarativeManagement` 명령으로 DDM을 켜고 동기화를 일으킨다. 기기는 `tokens`, `declaration-items`, `declaration/<종류>/<Identifier>`로 바뀐 선언만 가져가고, 서버에 없는 선언은 404로 지운다.
- `ServerToken`은 선언 한 판을, `DeclarationsToken`은 선언 집합을 나타낸다. 내용이 바뀌면 반드시 바뀌어야 한다.
- 적용 결과는 `management.declarations` 상태 항목으로 온다. 서버는 `server-token` 비교, `valid`, `active`, `reasons` 순으로 판정하고, 증분 보고는 합쳐 쌓는다.
- Apple 스키마는 `ScheduleOSUpdate`를 iOS 26.0에서 중단, 27.0에서 제거로 표시한다. OS 업데이트는 업데이트 강제 선언(iOS 17.0부터)으로 한다.
{: .summary}

## 실습 소스

- [ddm.zip]({{ '/assets/examples/ios/ddm.zip' | relative_url }}): 아래 파일 전체
- [ddm_server.py]({{ '/assets/examples/ios/ddm/ddm_server.py' | relative_url }}): 토큰 계산, 체크인 처리, 상태 판정, 로컬 HTTP 서버
- [make_samples.py]({{ '/assets/examples/ios/ddm/make_samples.py' | relative_url }}): 샘플 체크인 plist와 상태 보고 JSON 생성
- [demo.py]({{ '/assets/examples/ios/ddm/demo.py' | relative_url }}): 가짜 기기와의 동기화 전체
- [check_schema.py]({{ '/assets/examples/ios/ddm/check_schema.py' | relative_url }}): Apple 스키마로 선언 검사 (PyYAML)
- [README.md]({{ '/assets/examples/ios/ddm/README.md' | relative_url }}), [requirements.txt]({{ '/assets/examples/ios/ddm/requirements.txt' | relative_url }})

## 참고

- [Apple Developer: Leveraging the declarative management data model to scale devices](https://developer.apple.com/documentation/devicemanagement/leveraging-the-declarative-management-data-model-to-scale-devices): 선언 네 종류, `active`·`valid`, 조건식 확장 항, 상태 보고, 기능 광고
- [Apple Developer: Declarative Management (체크인)](https://developer.apple.com/documentation/devicemanagement/declarative-management): Endpoint별 요청과 응답, 404 처리
- [Apple Developer: StatusReport](https://developer.apple.com/documentation/devicemanagement/statusreport): 증분 보고와 하루 한 번의 전체 보고
- [Apple Developer: Check-in](https://developer.apple.com/documentation/devicemanagement/check-in)
- [Apple Platform Deployment: 선언형 기기 관리 소개](https://support.apple.com/guide/deployment/depb1bab77f8)
- [apple/device-management (GitHub)](https://github.com/apple/device-management): 이 글에서 연 파일은 `declarative/declarations/declarationbase.yaml`, `declarative/declarations/activations/simple.yaml`, `declarative/declarations/configurations/` 아래 `passcode.settings`·`softwareupdate.enforcement.specific`·`softwareupdate.settings`·`management.status-subscriptions`·`legacy`·`account.mail`, `declarative/declarations/management/` 아래 세 파일, `declarative/protocol/` 아래 세 파일, `declarative/status/` 아래 `management.declarations`·`management.client-capabilities`·`softwareupdate.install-state`·`app.managed.list`, `mdm/checkin/declarativemanagement.yaml`, `mdm/commands/` 아래 `declarativemanagement`·`system.update.schedule`·`system.update.available`·`system.update.status`, `mdm/profiles/com.apple.applicationaccess.yaml`, `examples/` 아래의 해당 예제
- [WWDC21: Meet declarative device management](https://developer.apple.com/videos/play/wwdc2021/10131/): iOS 15 사용자 등록 한정, 동기화 순서, 상태 채널
- [WWDC22: Adopt declarative device management](https://developer.apple.com/videos/play/wwdc2022/10046/): 모든 등록 방식 확대, 채널별 활성화, 관리 속성, `@status`·`@key`·`@property`, 보고 간격
