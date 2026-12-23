---
title: "Swift MVVM으로 비동기 화면 상태와 취소 경계 설계하기"
parent: "Swift"
study_group: design
nav_order: 10
permalink: /swift/mvvm-swift/
last_modified_at: 2026-12-04
seo:
  type: BlogPosting
date: 2026-11-01
description: "Observation 모델과 SwiftUI 화면을 실제로 연결하고 로딩·실패·재시도·취소·역순 응답을 검증합니다. MVVM의 책임과 MainActor 재진입, 작업 소유권을 구분합니다."
first_written: 2026-11-01
last_modified_date: 2026-12-04
tags: [Swift, iOS, MVVM, Architecture]
---

# Swift MVVM으로 비동기 화면 상태와 취소 경계 설계하기
{: .no_toc }

{% include article-toc.md %}

{: .note }
2021년 4월에 쓰다 만 초안을 2026년 11월에 새로 써서 처음 공개했다.

프로필을 새로고침했는데 이전 요청이 늦게 도착해 새 이름을 덮었다. 모델에 `@MainActor`를 붙여도 이 문제는 남는다. 동시에 같은 메모리를 고치는 일은 막았지만, 두 요청이 끝나는 순서까지 정한 것은 아니기 때문이다.

이 글에서는 프로필 화면을 완성하면서 세 경계를 나눈다. 서비스는 데이터를 가져오고, 모델은 화면 상태를 정하며, 뷰는 그 상태를 읽고 작업의 수명을 소유한다. 성공뿐 아니라 오류와 취소, 역순 응답도 같은 모델에 넣어 확인한다.

## 실행할 예제와 확인 범위

[StateFlowStudy 전체 소스 내려받기](/assets/examples/swift/state-flow.zip)에는 이 글의 모델과 화면, [Box 바인딩](/swift/data-binding/), [UIKit 입력 연동](/swiftui/uikit-preview/)이 함께 들어 있다. 외부 패키지와 HTTP 서버를 사용하지 않는다.

압축을 풀고 `state-flow` 폴더에서 모델 테스트를 실행한다.

```bash
swift test
```

Swift 6.4.2의 Swift 6 언어 모드, macOS 27.2.1에서 실행했다. SwiftPM 설정은 Swift 도구 6.4 이상을 요구하며, 코어의 배포 대상은 macOS 14와 iOS 17이다. iOS 앱은 Xcode 27.2, XcodeGen 2.49.0으로 빌드한다. `README.md`에 앱 생성과 시뮬레이터 테스트 명령이 있다.

서비스는 지연과 실패를 만드는 가짜 구현이다. 실제 네트워크 연결·인증·캐시는 이 실행 범위에 없다. 모델 테스트는 실제 시간을 기다리는 대신 요청 완료 시점을 직접 정한다.

## MVVM은 관찰 도구와 작업 실행기를 정하지 않는다

**MVVM**은 Model, View, ViewModel의 책임을 나누는 설계 방식이다. 여기서는 `ProfileModel`이 ViewModel 역할을 한다. Apple의 Observation도 데이터 모델과 뷰를 나누고, 모델의 값을 읽는 뷰를 연결하는 방법을 제공한다. 이름 끝에 `ViewModel`을 붙였다는 사실보다 어떤 입력을 받아 어떤 출력을 만드는지가 중요하다.

| 구성 요소 | 이 예제의 책임 | 맡기지 않는 일 |
| --- | --- | --- |
| `Profile`, `ProfileService` | 서버 쪽 데이터를 표현하고 가져온다 | 레이블과 화면 상태 변경 |
| `ProfileModel` | 로딩·성공·실패를 결정하고 표시 이름을 만든다 | 직접 `Text`나 버튼 조작, 뷰 수명 판단 |
| `ProfileScreen` | 상태를 읽고 사용자 입력과 `.task`를 연결한다 | HTTP 오류 형식 해석 |
{: .compare}

`@Observable`은 변경을 관찰하게 하고, `@MainActor`는 상태 접근을 격리한다. `Task`는 비동기 작업을 실행한다. MVVM이라는 이름이 이 셋을 자동으로 제공하지 않는다. UIKit에서는 같은 책임을 클로저·Combine 등 다른 관찰 경로로 연결할 수 있다.

## 화면 상태와 서비스 계약을 먼저 정한다

아래는 실행 소스 `ProfileModel.swift`의 전체 내용이다. 요청은 성공하면 `Profile` 하나를 돌려주고 실패하면 오류를 던진다. 프로토콜은 `Sendable`을 요구하므로 동시성 경계를 넘어 사용 가능한 서비스 구현을 전달한다. 테스트와 앱의 가짜 서비스는 `actor`다.

```swift
import Observation

public struct Profile: Equatable, Sendable {
    public let name: String
    public let isPremium: Bool

    public init(name: String, isPremium: Bool) {
        self.name = name
        self.isPremium = isPremium
    }
}

public protocol ProfileService: Sendable {
    func fetchProfile() async throws -> Profile
}

public enum ProfileState: Equatable, Sendable {
    case idle
    case loading
    case loaded(Profile)
    case failed(String)
}

@MainActor
@Observable
public final class ProfileModel {
    public private(set) var state: ProfileState = .idle
    private let service: any ProfileService
    @ObservationIgnored private var revision = 0

    public init(service: any ProfileService) {
        self.service = service
    }

    public func load() async {
        revision += 1
        let request = revision
        state = .loading

        do {
            let profile = try await service.fetchProfile()
            try Task.checkCancellation()
            guard request == revision else { return }
            state = .loaded(profile)
        } catch {
            guard request == revision else { return }
            if Task.isCancelled || error is CancellationError {
                state = .idle
            } else {
                state = .failed("프로필을 불러오지 못했습니다.")
            }
        }
    }

    public var displayName: String? {
        guard case let .loaded(profile) = state else { return nil }
        return profile.isPremium ? "★ " + profile.name : profile.name
    }
}
```

`ProfileState`는 동시에 한 경우만 표현한다. `loading == true`와 `error != nil` 같은 독립 프로퍼티의 모순을 줄이는 선택이다. 이 상태 모델은 로딩할 때 이전 프로필을 숨긴다. 이전 콘텐츠를 유지하면서 새로고침 표시를 겹치려면 `.loading(previous: Profile?)`처럼 그 요구를 상태에 넣어야 한다.

`displayName`은 저장한 사용자 정보에서 계산한다. 별도의 변경 가능한 표시 이름을 함께 보관하지 않으므로, 원본과 표시 값이 따로 갱신되는 경로도 없다.

## await 이후에는 최신 요청인지 다시 확인한다

`load()`는 첫 중단 지점 전에 `revision`을 증가시키고 현재 번호를 지역 상수에 저장한다. `@ObservationIgnored`는 화면이 읽지 않는 요청 번호를 관찰 대상에서 제외한다. 번호는 서버 요청 ID가 아니라 이 모델 안에서만 쓰는 순서다.

다음 순서를 대입해 보자.

| 순서 | 요청 A | 요청 B | 화면 |
| --- | --- | --- | --- |
| 시작 | 번호 1을 보관하고 대기 | 아직 없음 | loading |
| 다음 호출 | 계속 대기 | 번호 2를 보관하고 대기 | loading |
| B 성공 | 계속 대기 | 현재 번호 2와 같아 기록 | B의 프로필 |
| A 완료 | 번호 1과 현재 2가 달라 반환 | 완료됨 | B의 프로필 유지 |
{: .compare}

MainActor 메서드도 `await`에서 중단된 동안 다른 호출을 받을 수 있다. 따라서 데이터 경쟁이 없다는 사실만으로 요청 결과의 논리적 순서를 보장할 수 없다. 성공 경로와 `catch` 모두 번호를 비교해야 늦은 오류도 새 화면을 지우지 못한다.

`Task.checkCancellation()`은 다른 문제를 해결한다. 현재 작업이 취소됐으면 성공 결과를 쓰지 않는다. 서비스가 취소 요청을 무시하고 값을 반환해도 이 검사에서 `CancellationError`가 발생한다. **취소 검사**는 더 이상 필요 없는 작업을, **요청 번호 검사**는 더 최신 호출이 생긴 작업을 구분한다.

`load()` 한 번이 지나가는 순서는 이렇다.

1. **번호 보관** 첫 중단 지점 전에 `revision`을 증가시키고 현재 번호를 `request`에 담은 뒤 `state = .loading`
2. **서비스 대기** `await service.fetchProfile()`에서 중단된 동안 다른 호출을 받을 수 있다
3. **응답이 성공했나?**
   - 성공: `Task.checkCancellation()`을 거친다. 작업이 취소됐으면 `CancellationError`가 발생해 `catch`로 간다
   - 실패: `catch`로 간다
4. **`request`와 현재 `revision`이 같은가?**
   - 다름: 더 최신 호출이 생긴 작업이므로 상태를 쓰지 않고 반환한다. 성공 경로와 `catch` 모두 비교한다
   - 같음: 다음 단계로
5. **상태 기록** 성공이면 `.loaded(profile)`, 취소면 `.idle`, 그 밖의 오류면 `.failed`를 기록한다
{: .logic-flow data-title="load가 최신 요청만 기록하는 흐름"}

이 번호는 오래된 작업의 CPU·연결 자원을 중지하지는 않는다. 실제 서비스가 취소를 지원하면 그 계약도 연결해야 한다.

## 뷰는 모델을 보관하고 작업의 수명을 연결한다

실행 앱의 화면이다. `DemoProfileService`는 400ms 대기 후 가짜 프로필을 반환하고, `failNext()`를 호출하면 다음 요청만 실패시킨다. 전체 구현은 다운로드 소스에 있다.

```swift
@MainActor
struct ProfileScreen: View {
    @State private var model: ProfileModel
    @State private var requestID = 0
    @State private var service: DemoProfileService

    init() {
        let service = DemoProfileService()
        _service = State(initialValue: service)
        _model = State(initialValue: ProfileModel(service: service))
    }

    var body: some View {
        NavigationStack {
            VStack(spacing: 20) {
                Text(status)
                    .accessibilityIdentifier("profileState")
                Button("Reload") { requestID += 1 }
                    .accessibilityIdentifier("reloadProfile")
                Button("Simulate failure") {
                    Task {
                        await service.failNext()
                        requestID += 1
                    }
                }
                .accessibilityIdentifier("failProfile")
            }
            .padding()
            .navigationTitle("Profile")
        }
        .task(id: requestID) {
            await model.load()
        }
    }

    private var status: String {
        switch model.state {
        case .idle: "Idle"
        case .loading: "Loading"
        case .loaded: model.displayName ?? ""
        case .failed(let message): message
        }
    }
}

```

뷰는 모델을 `@State`에 보관한다. `body`가 `model.state`와 `displayName`을 읽으므로 Observation이 화면과 모델의 의존성을 연결한다. 클래스에 값이 바뀌는 프로퍼티만 둔 예제와 달리 이 연결이 있어야 화면이 새 상태를 표시한다.

가짜 서비스도 같은 뷰 수명의 `@State`에 보관한다. 뷰 값이 다시 만들어져도 모델만 이전 것을 유지하고 실패 버튼은 새 서비스에 명령하는 상황을 피하려는 것이다.

`.task(id: requestID)`가 실제 조회를 실행한다. 뷰가 작업을 관리하고, 모델은 `async load()`만 제공한다. 버튼은 ID를 바꾸며, SwiftUI가 이전 작업의 취소를 요청하고 새 작업을 실행한다. 여기서 요청 번호와 뷰의 `requestID`는 다른 값이다. 전자는 모델의 오래된 기록을 막고, 후자는 뷰에서 작업을 다시 시작하는 입력이다.

실패 주입 버튼의 짧은 `Task`는 서비스 설정과 ID 변경을 순서대로 실행하는 데 사용했다. 실제 조회를 새 비구조화 Task로 감싸지 않았다. 뷰가 사라져도 계속되어야 하는 업로드라면 뷰 바깥 소유자의 작업으로 설계하는 편이 맞다.

## 실제로 실패 경로를 검증한다

`ControlledService`는 요청마다 continuation을 보관한다. 테스트가 특정 요청을 성공 또는 실패로 끝낼 때만 `load()`가 재개된다. continuation은 성공·실패 경로 중 한 번만 재개하며, 이 가짜 서비스는 취소를 자동으로 처리하지 않는다. 그래서 모델의 취소 검사도 따로 시험할 수 있다.

코어 테스트 5개가 다음 동작을 확인했다.

| 시나리오 | 확인한 결과 |
| --- | --- |
| 아직 응답하지 않은 첫 요청 | idle → loading |
| 프리미엄 사용자 성공 | loaded, 표시 이름 `★ yep` |
| 실패한 뒤 다시 호출 | failed → loading → loaded |
| Task 취소 후 서비스가 성공 | idle, 늦은 성공 표시 안 함 |
| 새 요청 성공 후 옛 요청 성공·실패 | 새 결과 유지 |

늦은 실패를 검사한 실행 소스의 테스트다.

```swift
    func testOlderFailureCannotOverwriteNewerSuccess() async {
        let service = ControlledService()
        let model = ProfileModel(service: service)
        let old = Task { await model.load() }
        await service.waitForRequests(1)
        let new = Task { await model.load() }
        await service.waitForRequests(2)
        await service.succeed(1, name: "new")
        await new.value
        await service.fail(0)
        await old.value
        XCTAssertEqual(model.displayName, "new")
        print("PROFILE out-of-order failure: new kept")
    }
```

실행 로그에는 다음 결과가 남았다. Box 테스트 6개까지 함께 실행한 SwiftPM 결과는 11개 성공, 실패 0개였다.

```text
PROFILE success: idle -> loading -> loaded, display=★ yep
PROFILE failure -> retry -> loaded
PROFILE cancelled: non-cooperative service result discarded
PROFILE out-of-order success: new kept
PROFILE out-of-order failure: new kept
```

2026년 12월 3일 iPhone 18 Pro / iOS 27.2 시뮬레이터에서 실제 앱을 실행한 UI 테스트도 통과했다. 화면의 `★ yep` 표시를 확인하고 실패 버튼을 눌러 오류 문구로 전환한 뒤, 다시 시도해 `★ yep`로 복구되는 과정을 검사했다. 이는 가짜 서비스와 화면의 연결을 확인한 결과이며 실제 서버 통신이나 실기기 검증은 아니다.

## 도입할 경계와 비용을 함께 정한다

화면에서 계산 프로퍼티 몇 개만 읽으면 되는 경우까지 서비스 프로토콜과 복잡한 상태 기계를 만들 필요는 없다. 이 예제의 분리가 유용한 조건은 비동기 입력, 재시도와 화면 상태를 UI 없이 시험해야 하는 경우다.

또한 모든 오류를 동일한 문구로 바꾸면 화면 처리는 단순해지지만 사용자가 재로그인해야 하는지, 재시도하면 되는지 구분하지 못한다. 제품에서는 서비스의 오류 계약을 바탕으로 사용자 행동을 나눠야 한다. 내부 오류 문자열과 비밀 정보를 그대로 화면에 노출하지 않는다.

현재 모델은 프로필 하나와 마지막 요청 번호만 보관한다. 여러 프로필을 동시에 조회하는 화면, 캐시, 페이지 나누기와 저장 충돌을 처리하는 모델은 아니다. 그 요구가 생기면 상태의 단위와 취소 범위를 다시 정한다.

## 정리

프로필 값은 서비스가 가져오고, 화면 상태는 모델이 기록하며, 뷰는 관찰과 작업 수명을 연결했다. MainActor 격리, Observation 관찰, 협력적 취소와 오래된 결과 방지는 서로 다른 보장이다. 어느 보장을 누가 소유하는지 구분하면 테스트도 해당 경계를 검증할 수 있다.

다음으로 UIKit 화면에서 직접 상태 변경을 전달할 때 필요한 구독과 해제를 [Box 바인딩 예제](/swift/data-binding/)에서 확인한다.

## 참고

- [Apple, Managing model data in your app](https://developer.apple.com/documentation/swiftui/managing-model-data-in-your-app)
- [Swift 언어 안내, Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/)
- [Apple, Task.checkCancellation](https://developer.apple.com/documentation/swift/task/checkcancellation())
- [Apple, SwiftUI task 수정자](https://developer.apple.com/documentation/swiftui/view/task(id:name:priority:file:line:_:))
