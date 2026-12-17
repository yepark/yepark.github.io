---
title: "BGTaskScheduler로 백그라운드 새로 고침 예약하고 디버거로 실행하기"
description: "Background Modes와 허용 식별자 설정, 실행이 끝나기 전 등록, BGAppRefreshTaskRequest 예약, 만료 처리기와 setTaskCompleted를 예제 앱으로 구현합니다. 시뮬레이터가 예약을 거절하는 이유와 실기기 디버거로 실행·만료를 바로 일으키는 방법도 확인합니다."
parent: iOS
study_group: storage-network
nav_order: 20
permalink: /ios/bg-task-scheduler/
date: 2026-12-17
first_written: 2026-12-17
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
seo:
  type: BlogPosting
tags: [iOS, BackgroundTasks, BGTaskScheduler, Swift-Concurrency, Debugging]
---

# BGTaskScheduler로 백그라운드 새로 고침 예약하고 디버거로 실행하기
{: .no_toc }

{% include article-toc.md %}

뉴스나 블로그 앱을 아침에 열었는데 어젯밤 목록이 그대로 보이고, 그제야 로딩 표시가 돈다. 앱이 닫혀 있는 동안 새 글을 미리 받아 두면 이 몇 초를 없앨 수 있다. iOS에서는 앱이 직접 타이머를 걸어 깨어날 수 없다. 대신 시스템에 "적당한 때 나를 잠깐 깨워 달라"고 요청하고, 깨워 주면 정해진 시간 안에 일을 끝낸다. 이 요청을 받는 곳이 `BackgroundTasks` 프레임워크의 `BGTaskScheduler`다.

이 글은 블로그 RSS 피드를 받아 글 개수를 저장하는 작은 앱으로 등록, 예약, 실행, 만료까지 구현한다. 그리고 몇 시간을 기다리지 않고 디버거로 작업을 바로 실행하고 만료시켜 본다.

## 먼저 맞는 도구인지 고른다

백그라운드에서 코드를 돌리는 방법은 여럿이고, 용도가 다르다. Apple의 "Choosing background strategies for your app" 문서를 기준으로 정리하면 다음과 같다.

| 상황 | 도구 | 시간과 조건 |
| --- | --- | --- |
| 화면에서 시작한 저장·전송을 백그라운드로 가도 마저 끝낸다 | `beginBackgroundTask(withName:expirationHandler:)` | 짧은 추가 시간. 끝나면 `endBackgroundTask`를 불러야 한다 |
| 큰 파일 다운로드·업로드 | 백그라운드 `URLSession` | 앱이 멈춰 있어도 시스템이 전송을 이어 간다 |
| 서버의 새 내용을 주기적으로 받아 둔다 | `BGAppRefreshTask` | 시스템이 시점을 정하고, 실행마다 최대 30초 |
| 데이터베이스 정리, 모델 학습처럼 무거운 일 | `BGProcessingTask` | 몇 분 단위. 전원·네트워크 연결을 조건으로 걸 수 있다 |
| 서버에 새 내용이 생겼을 때 알려서 깨운다 | 백그라운드 푸시 | 최대 30초. 시간당 세 번보다 많이 보내면 제한된다 |
| 사용자가 시작한 긴 작업을 진행률과 함께 이어 간다 | `BGContinuedProcessingTask` (iOS 26) | 시스템이 Live Activity로 진행률을 보여 주고 사용자가 취소할 수 있다 |
{: .compare}

이 글의 예제는 세 번째 줄이다. 새 글이 언제 올라올지 서버가 알려 주지 않고, 받는 데이터가 작으며, 아침에 앱을 열 때쯤 최신이면 충분하다. 새 내용이 생기는 시점을 서버가 정확히 안다면 백그라운드 푸시가 더 맞다.

## 예제 앱을 만든다

[bg-refresh 전체 소스 다운로드](/assets/examples/ios/bg-refresh.zip)를 풀면 XcodeGen 설정과 소스가 들어 있다. 프로젝트 파일은 만들어 쓰도록 압축 파일에 넣지 않았다. 최소 배포 대상은 iOS 17이고 Swift 6 언어 모드로 빌드한다.

```bash
xcodegen generate
open BGRefreshLab.xcodeproj
```

<!-- RUN-ON-MAC: Xcode 버전, XcodeGen 버전, 테스트한 시뮬레이터·실기기의 iOS 버전을 "Xcode xx.x, XcodeGen x.y.z, iOS xx.x 시뮬레이터와 iOS xx.x iPhone에서 확인했다." 한 문장으로 이 자리에 넣는다 -->

| 파일 | 역할 |
| --- | --- |
| `Support/Info.plist` | Background Modes와 허용 식별자 |
| `AppDelegate.swift` | 실행 직후 작업 처리기를 등록한다 |
| `RefreshScheduler.swift` | 등록, 예약, 실행, 만료, 오류 설명 |
| `FeedRefresher.swift` | 피드를 받아 `<item>` 개수를 센다. 앱 안 버튼과 백그라운드가 같은 코드를 쓴다 |
| `LogStore.swift` | 일어난 일을 `UserDefaults`에 남긴다. 백그라운드 실행은 화면에 보이지 않기 때문이다 |
| `ContentView.swift` | 기록 목록과 예약·대기 요청 확인 버튼 |
{: .compare}

## 설정 두 가지: Background Modes와 허용 식별자

시스템은 앱이 미리 밝힌 종류와 이름의 작업만 받아 준다. 둘 다 `Info.plist`에 들어간다.

```xml
<key>UIBackgroundModes</key>
<array>
    <string>fetch</string>
</array>
<key>BGTaskSchedulerPermittedIdentifiers</key>
<array>
    <string>$(PRODUCT_BUNDLE_IDENTIFIER).refresh</string>
</array>
```

- `UIBackgroundModes`의 `fetch`는 Xcode의 Signing & Capabilities → Background Modes에서 "Background fetch"를 켠 것과 같다. 앱 새로 고침 작업에 필요하다. 처리 작업(`BGProcessingTask`)을 쓰려면 `processing`을 더한다.
- `BGTaskSchedulerPermittedIdentifiers`는 이 앱이 등록·예약할 수 있는 작업 식별자의 목록이다. 예제는 번들 식별자 뒤에 `.refresh`를 붙인다. Xcode가 빌드할 때 `$(PRODUCT_BUNDLE_IDENTIFIER)`를 실제 값으로 바꾸므로, 번들 식별자를 바꿔도 코드와 어긋나지 않는다.

코드 쪽 식별자도 같은 규칙으로 만든다.

```swift
static var identifier: String {
    (Bundle.main.bundleIdentifier ?? "BGRefreshLab") + ".refresh"
}
```

{: .note }
Apple 문서에 따르면 iOS 13부터 `BGTaskSchedulerPermittedIdentifiers` 키를 넣은 앱에서는 예전 방식인 `application(_:performFetchWithCompletionHandler:)`와 `setMinimumBackgroundFetchInterval(_:)`가 동작하지 않는다. 옛 백그라운드 가져오기 코드가 남아 있다면 함께 옮긴다.

## 등록: 실행 순서가 끝나기 전에 한 번

시스템이 앱을 백그라운드로 실행하면 앱은 평소처럼 실행 순서를 밟는다. 그 순서가 끝날 때까지 작업 처리기가 등록돼 있어야 시스템이 작업을 넘겨줄 수 있다. 문서는 모든 처리기 등록을 `applicationDidFinishLaunching(_:)`이 끝나기 전에 마치라고 한다. SwiftUI 앱이라면 `@UIApplicationDelegateAdaptor`로 앱 위임자를 붙여 그 안에서 등록한다.

```swift
final class AppDelegate: NSObject, UIApplicationDelegate {
    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]? = nil
    ) -> Bool {
        RefreshScheduler.register()
        return true
    }
}
```

```swift
static func register() {
    let registered = BGTaskScheduler.shared.register(
        forTaskWithIdentifier: identifier,
        using: .main
    ) { task in
        handle(task)
    }
    LogStore.shared.append(
        registered
            ? "등록: \(identifier)"
            : "등록 실패: Info.plist의 BGTaskSchedulerPermittedIdentifiers를 확인"
    )
}
```

`register`는 식별자가 허용 목록에 없으면 `false`를 돌려준다. 이 값을 버리지 말고 기록해 두면 설정 실수를 첫 실행에서 바로 알 수 있다. 같은 식별자를 두 번 등록하면 문서대로 시스템이 앱을 종료한다. 화면이 나타날 때마다 불리는 코드에 등록을 넣지 않는 이유다.

두 번째 인자는 처리기를 실행할 큐다. 예제는 `.main`을 넘긴다. 처리기에서 쓰는 `LogStore`와 `FeedRefresher`가 `@MainActor`로 격리돼 있으므로, 처리기를 메인 큐에서 받으면 격리 경계를 넘을 일이 없다. 무거운 일은 처리기 안에서 만든 `Task`의 `await`에서 기다리므로 메인 스레드를 막지 않는다.

## 예약: "이 시각보다 일찍은 말고"

예약은 요청 객체를 만들어 제출하는 것이다.

```swift
static func schedule(after interval: TimeInterval = 15 * 60) -> Bool {
    let request = BGAppRefreshTaskRequest(identifier: identifier)
    request.earliestBeginDate = Date(timeIntervalSinceNow: interval)
    do {
        try BGTaskScheduler.shared.submit(request)
        LogStore.shared.append("예약: \(Int(interval / 60))분 뒤부터 실행 가능")
        return true
    } catch {
        LogStore.shared.append("예약 실패: \(describe(error))")
        return false
    }
}
```

`earliestBeginDate`는 실행 시각이 아니다. 문서는 이 날짜보다 **일찍 시작하지 않는다**는 것만 보장하고, 그 시각에 실행된다고는 보장하지 않는다고 적는다. WWDC19 "Advances in App Background Execution"은 앱이 얼마나 자주, 언제 실행되는지가 사용자가 지금까지 그 앱을 쓴 패턴에 달렸다고 설명한다. 아침마다 앱을 여는 사람이라면 그 전에 깨울 가능성이 높아지는 식이다.

예약에 관해 문서에서 확인할 수 있는 규칙은 세 가지다.

- 아직 실행되지 않은 같은 식별자의 요청이 있으면 새 요청이 이전 요청을 **대체**한다. 여러 번 불러도 쌓이지 않는다.
- 한 번에 예약해 둘 수 있는 것은 앱 새로 고침 작업 1개, 처리 작업 10개다. 넘으면 `tooManyPendingTaskRequests` 오류가 난다.
- `getPendingTaskRequests`는 아직 실행되지 않은 요청만 돌려준다. 실행된 요청은 대기 목록에서 빠지므로, 계속 새로 고치려면 다시 예약해야 한다. Apple 예제도 처리기 맨 앞에서 다음 실행을 예약한다.

예약은 두 곳에서 한다. 앱이 백그라운드로 갈 때, 그리고 작업이 시작될 때다.

```swift
WindowGroup {
    ContentView()
}
.onChange(of: scenePhase) { _, phase in
    if phase == .background {
        RefreshScheduler.schedule()
    }
}
```

WWDC19 세션은 `submit`이 일부러 동기식으로 만든, 호출한 스레드를 막는 함수라고 설명한다. 가장 흔한 경우인 "백그라운드로 갈 때 예약"을 쉽게 하려는 설계다. 앱 실행 직후처럼 성능이 중요한 때 예약한다면 백그라운드 큐에서 부르라고 권한다.

{: .note }
iOS 27 SDK에서 `submit(_:)`은 사용 중단(deprecated)으로 표시됐고, 비동기 버전 `submitTaskRequest(_:) async throws`와 완료 처리기 버전이 추가됐다. 문서는 완료 처리기가 임의의 큐에서 지연을 두고 불릴 수 있으니 메인 스레드나 성능이 중요한 곳에서 부르지 말라고 적는다. 새 함수의 문서는 흔한 오류로 `notPermitted`, `tooManyPendingTaskRequests`, `unavailable`과 함께 `immediateRunIneligible`을 든다. 예제는 최소 배포 대상이 iOS 17이라 `submit(_:)`을 쓴다. 배포 대상을 iOS 27 이상으로 올리면 새 함수로 바꾼다.

## 실행과 만료: setTaskCompleted는 정확히 한 번

시스템이 앱을 깨우면 등록한 처리기가 불린다. 처리기가 할 일은 네 가지다.

```swift
static func handle(_ task: BGTask) {
    guard let refreshTask = task as? BGAppRefreshTask else {
        task.setTaskCompleted(success: false)
        return
    }
    LogStore.shared.append("시스템이 작업을 시작함")

    schedule()                                       // 1. 다음 실행 예약

    let work = Task {                                // 2. 실제 일
        await FeedRefresher.shared.refresh(trigger: "백그라운드")
    }

    refreshTask.expirationHandler = { @Sendable in   // 3. 시간이 다 되면 취소
        work.cancel()
        Task { @MainActor in
            LogStore.shared.append("만료 처리기 호출: 작업 취소")
        }
    }

    Task {                                           // 4. 끝났다고 알린다
        let outcome = await work.value
        let success = outcome == .finished
        refreshTask.setTaskCompleted(success: success)
        LogStore.shared.append("setTaskCompleted(success: \(success))")
    }
}
```

1. **다음 예약** 처리기 맨 앞에서 다음 실행을 예약한다. 이번 작업이 실패하거나 만료돼도 다음 기회가 남는다
2. **작업 시작** 피드를 받는 일을 `Task`로 시작한다. 앱 안의 "지금 새로 고침" 버튼과 같은 함수다
3. **시간이 다 되었나?**
   - 아니오: 작업이 끝나 `.finished`나 `.failed`를 돌려준다
   - 예: 시스템이 만료 처리기를 부르고, 처리기는 `work.cancel()`만 한다. 진행 중인 요청과 대기가 `CancellationError`로 빠져나와 `.cancelled`를 돌려준다
4. **완료 보고** 어느 경로든 `work.value`를 기다린 한 곳에서 `setTaskCompleted(success:)`를 한 번 부른다
5. **결과** 시스템이 앱을 다시 멈춘다. 다음 실행은 1단계의 예약에 달렸다
{: .logic-flow data-title="시스템이 앱을 깨웠을 때"}

이 구조의 핵심은 `setTaskCompleted`를 부르는 곳이 **하나**라는 것이다. 만료 처리기에서 직접 `setTaskCompleted(success: false)`를 부르고, 작업 쪽에서도 끝날 때 부르면 두 번 불릴 수 있다. 만료 처리기는 취소 신호만 보내고, 완료 보고는 작업이 실제로 멈춘 다음에 한다.

문서가 정한 결과는 이렇다.

| 상황 | 시스템의 처리 |
| --- | --- |
| 시간 안에 `setTaskCompleted`를 부름 | 정상 종료. 앱이 다시 멈춘다 |
| 만료 처리기를 설정하지 않음 | 경고 대신 작업을 완료·실패로 표시한다 |
| 시간이 다 될 때까지 `setTaskCompleted`를 부르지 않음 | 앱이 종료될 수 있다 |
| 만료 처리기의 실행 시간 | 작업 수와 상관없이 정해져 있고, 모든 처리기가 그 안에 끝나야 한다 |
{: .compare}

만료 처리기는 `@Sendable` 클로저로 만들었다. 시스템이 이 처리기를 어느 스레드에서 부를지 문서에 정해져 있지 않으므로, 메인 액터에 묶이지 않은 클로저로 두고 그 안에서는 `Sendable`인 `Task` 핸들의 `cancel()`만 부른다. 기록은 `Task { @MainActor in ... }`로 메인 액터에 넘긴다.

`FeedRefresher.refresh`는 취소를 두 곳에서 확인한다. `URLSession.data(from:)`와 `Task.sleep`은 취소되면 바로 오류를 던지고, 데이터를 받은 뒤 저장하기 직전에 `Task.checkCancellation()`을 한 번 더 부른다. 만료된 뒤에 반쯤 처리한 결과를 저장하지 않으려는 것이다.

```swift
let data = try await fetch(Self.feedURL)
let count = String(decoding: data, as: UTF8.self)
    .components(separatedBy: "<item>").count - 1
// ...
try Task.checkCancellation()
lastItemCount = count
```

## 시뮬레이터는 예약을 거절한다

`BGTaskScheduler.Error.Code.unavailable` 문서는 이 오류가 나는 대표적인 이유 셋을 든다. 사용자가 설정에서 백그라운드 앱 새로 고침을 껐을 때, **앱이 백그라운드 처리를 지원하지 않는 시뮬레이터에서 실행될 때**, 확장이 필요한 접근 권한을 받지 못했을 때다. 예제의 테스트는 시뮬레이터에서 `submit`이 이 오류를 던지는지 확인한다.

```swift
#if targetEnvironment(simulator)
@Test func simulatorRejectsSubmit() {
    let request = BGAppRefreshTaskRequest(identifier: RefreshScheduler.identifier)
    let error = #expect(throws: BGTaskScheduler.Error.self) {
        try BGTaskScheduler.shared.submit(request)
    }
    #expect(error?.code == .unavailable)
}
#endif
```

```bash
xcodebuild test -project BGRefreshLab.xcodeproj -scheme BGRefreshLab \
  -destination 'platform=iOS Simulator,name=iPhone 17' \
  -derivedDataPath build CODE_SIGNING_ALLOWED=NO
```

<!-- RUN-ON-MAC: 위 xcodebuild test를 실행하고(시뮬레이터 이름은 `xcrun simctl list devices available`로 맞춘다) 테스트 결과 요약 줄(통과/실패 개수, 각 @Test 이름과 결과)을 ```text 코드 블록으로 붙인다. 시뮬레이터 이름을 바꿨다면 위 명령의 이름도 고친다 -->

테스트는 모두 여섯 개다. 기록 저장소의 순서와 개수 제한, 피드의 `<item>` 세기, 취소하면 2초 안에 `.cancelled`로 끝나는지, 네트워크 실패를 `.failed`로 돌려주는지, 코드의 식별자가 `Info.plist`의 허용 목록과 같은지, 그리고 시뮬레이터의 예약 거절이다. 네트워크 요청은 테스트에서 가짜 `fetch` 클로저로 바꿨다.

시뮬레이터에서 앱을 직접 띄우고 "15분 뒤로 예약"을 눌러도 기록에 같은 이유가 남는다. 그러니 실제 실행 흐름은 실기기에서 확인한다.

## 실기기에서 디버거로 바로 실행한다

예약에서 실행까지 몇 시간이 걸릴 수 있으므로, 개발 중에는 디버거로 작업을 바로 시작하는 비공개 함수를 쓴다. Apple의 "Starting and terminating tasks during development" 문서에 있는 방법이고, **실기기에서만** 동작한다. 이 함수를 앱 코드에 넣어 App Store에 제출하면 거절되므로 디버거 명령으로만 쓴다.

Xcode에서 실기기를 고르고 Signing & Capabilities에서 팀을 지정한 다음 실행한다.

1. **중단점** `RefreshScheduler.schedule`의 `LogStore.shared.append("예약: ...")` 줄, 즉 `submit`이 성공한 다음 줄에 중단점을 건다
2. **예약** 앱에서 "15분 뒤로 예약"을 눌러 중단점에서 멈춘다
3. **실행 시뮬레이션** LLDB 콘솔에 아래 명령을 입력한다. `TASK_IDENTIFIER`는 기록의 "등록:" 줄에 찍힌 식별자로 바꾼다
4. **재개** 계속 실행을 누르면 시스템이 등록한 처리기를 부른다
{: .steps}

```text
e -l objc -- (void)[[BGTaskScheduler sharedScheduler] _simulateLaunchForTaskWithIdentifier:@"TASK_IDENTIFIER"]
```

<!-- RUN-ON-MAC: 위 순서로 실행한 뒤 앱의 "기록" 섹션 내용(위에서부터 "시스템이 작업을 시작함" ~ "setTaskCompleted" 줄까지)을 ```text 코드 블록으로 붙인다. 날짜·시각은 그대로 둔다 -->

### 만료를 일으켜 본다

만료 경로는 작업이 오래 걸려야 시험할 수 있다. 스킴의 Run → Arguments에 `-extraDelay 25`를 넣으면 `UserDefaults`의 인자 영역으로 읽혀, 피드를 받은 뒤 25초를 더 기다린다.

1. **실행** 위와 같은 방법으로 작업을 시작한다
2. **작업 중 멈춤** 기록에 "25초 더 기다린다"가 찍힌 뒤 Xcode의 일시 정지 버튼으로 앱을 멈춘다
3. **만료 시뮬레이션** LLDB 콘솔에 아래 명령을 입력하고 재개한다. 시스템이 만료 처리기를 부른다
{: .steps}

```text
e -l objc -- (void)[[BGTaskScheduler sharedScheduler] _simulateExpirationForTaskWithIdentifier:@"TASK_IDENTIFIER"]
```

<!-- RUN-ON-MAC: `-extraDelay 25`로 만료를 시뮬레이션한 뒤 "기록" 섹션의 해당 줄들(시작 ~ "만료 처리기 호출" ~ "취소됨" ~ "setTaskCompleted(success: false)")을 ```text 코드 블록으로 붙인다 -->

만료 처리기가 취소만 보내고, 완료 보고는 작업이 실제로 멈춘 뒤 한 번 나가는지 확인한다. 시험이 끝나면 `-extraDelay` 인자를 지운다.

## 실제 기기에서 언제 실행되나

디버거 없이 그냥 기다리면 언제 실행될지는 알 수 없다. Apple은 시점을 시스템이 정한다고만 문서에 적는다. WWDC25 "Finish tasks in the background"는 백그라운드 실행이 보장되지 않으며 기회가 될 때 이뤄진다고 설명한다. 또 사용자가 저전력 모드, 백그라운드 앱 새로 고침, 저데이터 모드 설정으로 일정에 영향을 준다고 말한다. 같은 세션은 만료 신호에 빨리 응답하는 협조적인 작업을 시스템이 앞으로의 일정에 반영한다고도 설명한다.

여기서 나오는 실무 원칙은 이렇다.

- 백그라운드 새로 고침은 **있으면 좋은 최적화**로 다룬다. 앱을 열었을 때의 새로 고침은 그대로 둔다.
- 받은 데이터는 그때그때 저장한다. 만료로 중간에 끊겨도 다음 실행이 이어서 할 수 있게 한다.
- 만료 처리기는 즉시 반환한다. 정리 작업을 처리기 안에서 길게 하지 않는다.
- 사용자가 백그라운드 앱 새로 고침을 꺼 두었다면 `unavailable`이 난다. 이 기능이 중요한 앱이라면 설정에서 켤 수 있다는 안내를 화면에 둘 수 있다.

## SwiftUI의 backgroundTask 수정자

iOS 16부터 SwiftUI 앱은 `Scene`의 `backgroundTask` 수정자로 처리기를 붙일 수 있다.

```swift
WindowGroup {
    ContentView()
}
.backgroundTask(.appRefresh("example.yep.BGRefreshLab.refresh")) {
    await refreshInBackground()
}
```

문서에 따르면 시스템은 이 비동기 클로저가 **반환될 때** 작업이 끝난 것으로 보고, 시간이 다 될 때까지 반환하지 않으면 작업을 취소한다. `setTaskCompleted`와 만료 처리기를 직접 다루지 않고 Swift의 작업 취소로 만료를 받는 구조다. 남은 시간이 부족해지는 시점을 알고 싶다면 `withTaskCancellationHandler`를 쓰라고 안내한다. 예약은 여전히 `BGAppRefreshTaskRequest`와 `submit`으로 하고, `Info.plist` 설정도 같다.

이 글의 예제는 UIKit 앱에도 그대로 옮길 수 있도록 `BGTaskScheduler.register`를 썼다. 두 방법을 같은 식별자에 함께 쓰지 않는다. 한 식별자의 처리는 한 경로에서만 한다.

## 흔한 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| 식별자를 `Info.plist`에 넣지 않고 `register` | `register`가 `false`를 돌려주고, 예약은 `notPermitted`로 실패한다 | 허용 목록과 코드의 식별자를 같은 규칙으로 만들고 테스트로 비교한다 |
| 화면이 나타날 때 `register` | 두 번째 등록에서 시스템이 앱을 종료한다 | 앱 위임자의 실행 완료 시점에 한 번만 등록한다 |
| `earliestBeginDate`를 실행 시각으로 믿는다 | 문서는 그보다 일찍 시작하지 않는다는 것만 보장한다 | 앱을 열 때의 새로 고침을 기본으로 두고, 백그라운드는 보너스로 다룬다 |
| 처리기에서 다음 실행을 예약하지 않는다 | 실행된 요청은 대기 목록에서 빠져 한 번만 돌고 끝난다 | 처리기 맨 앞에서 다시 예약한다 |
| 만료 처리기와 작업 양쪽에서 `setTaskCompleted` | 완료 보고가 두 번 나갈 수 있다 | 만료 처리기는 취소만 하고, 완료 보고는 작업이 끝난 한 곳에서 한다 |
| 시뮬레이터에서 예약이 안 된다고 코드를 의심한다 | 시뮬레이터는 백그라운드 처리를 지원하지 않아 `unavailable`이 정상이다 | 실기기에서 디버거 명령으로 실행과 만료를 시험한다 |
| `_simulateLaunchForTaskWithIdentifier`를 앱 코드에 넣는다 | 비공개 함수라 App Store 심사에서 거절된다 | LLDB 명령으로만 쓴다 |
{: .compare}

## 정리

- 앱 새로 고침은 `UIBackgroundModes`의 `fetch`와 `BGTaskSchedulerPermittedIdentifiers`를 설정하고, 실행이 끝나기 전에 식별자마다 한 번 등록한다.
- `earliestBeginDate`는 "이보다 일찍은 아님"일 뿐이다. 실행 시점은 사용 패턴과 사용자 설정에 따라 시스템이 정한다.
- 처리기는 다음 실행을 먼저 예약하고, 만료 처리기는 취소만 보내며, `setTaskCompleted`는 작업이 끝난 한 곳에서 정확히 한 번 부른다.
- 시뮬레이터는 예약을 `unavailable`로 거절한다. 실행과 만료는 실기기에서 LLDB의 `_simulateLaunch…`, `_simulateExpiration…` 명령으로 확인한다.
{: .summary}

## 참고

- [Apple: BGTaskScheduler](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler)
- [Apple: Using background tasks to update your app](https://developer.apple.com/documentation/uikit/using-background-tasks-to-update-your-app)
- [Apple: Choosing background strategies for your app](https://developer.apple.com/documentation/backgroundtasks/choosing-background-strategies-for-your-app)
- [Apple: Starting and terminating tasks during development](https://developer.apple.com/documentation/backgroundtasks/starting-and-terminating-tasks-during-development)
- [Apple: register(forTaskWithIdentifier:using:launchHandler:)](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler/register(fortaskwithidentifier:using:launchhandler:))
- [Apple: submitTaskRequest(_:completionHandler:)](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler/submittaskrequest(_:completionhandler:))
- [Apple: BGTask.expirationHandler](https://developer.apple.com/documentation/backgroundtasks/bgtask/expirationhandler)
- [Apple: BGTaskScheduler.Error.Code.unavailable](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler/error/code/unavailable)
- [Apple: Scene.backgroundTask(_:action:)](https://developer.apple.com/documentation/swiftui/scene/backgroundtask(_:action:))
- [WWDC19: Advances in App Background Execution](https://developer.apple.com/videos/play/wwdc2019/707/)
- [WWDC22: Efficiency awaits: Background tasks in SwiftUI](https://developer.apple.com/videos/play/wwdc2022/10142/)
- [WWDC25: Finish tasks in the background](https://developer.apple.com/videos/play/wwdc2025/227/)
