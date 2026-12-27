---
title: "비동기 XCTest로 응답 순서와 화면 복구 검증하기"
parent: "iOS"
study_group: testing-build
nav_order: 13
permalink: /ios/unit-test/
last_modified_at: 2026-12-04
seo:
  type: BlogPosting
date: 2026-11-01
description: "실행 가능한 Swift 패키지와 iOS 테스트 앱에서 응답 역전·취소·실패 후 재시도와 UI 입력을 검증하고, 의도적으로 버그를 넣어 테스트가 실패하는지도 확인합니다."
first_written: 2026-11-01
last_modified_date: 2026-12-04
tags: [iOS, Xcode, XCTest, UI-Test]
---

# 비동기 XCTest로 응답 순서와 화면 복구 검증하기
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/afb89c72-6a89-4bac-9088-1c038c363783/artifact/32f10ae5-bc82-4bc8-b9f5-359d188aa41d" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 25분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

{: .note }
2021년 4월에 처음 쓴 글을 2026년 11월에 새로 썼다. 지금 본문은 2026년에 다시 쓴 내용이다.

테스트가 성공 응답 하나만 확인하면 “먼저 보낸 느린 요청이 나중 결과를 덮는 버그”를 놓칠 수 있다. 비동기 테스트에서는 입력과 기대값뿐 아니라 **어느 요청을 언제 완료시킬지**를 통제해야 한다. UI 테스트에서는 모델 값이 맞는지에 더해 실제 화면에서 실패와 복구를 볼 수 있어야 한다.

이 글은 서버와 연결하지 않는 프로필 앱으로 테스트의 경계를 나눈다. 모델에는 수동으로 응답을 완료하는 서비스를 넣고, 앱 화면에는 고정 학습 데이터를 제공한다. 테스트 대상 클래스가 빠진 코드 조각을 조립할 필요 없이 같은 소스에서 단위 테스트와 UI 테스트를 실행할 수 있다.

## 먼저 실행 가능한 프로젝트를 받는다

[StateFlowStudy 전체 소스 다운로드](/assets/examples/swift/state-flow.zip)를 풀고 `state-flow`에서 실행한다. Xcode 27.2, Swift 6.4.2, XcodeGen 2.49.0과 iPhone 18 Pro Max / iOS 27.2 Simulator에서 확인했다. 패키지는 Swift tools 6.4를 사용한다. 배포 대상 최소 버전과 실제 실행한 OS를 같은 검증 결과로 해석하지 않는다.

```bash
swift test
xcodegen generate --spec project.yml
xcrun simctl list devices available
```

시뮬레이터 목록에서 사용할 UUID를 선택한다. 아래는 이번 실행에서 사용한 값이다. 자신의 환경에서는 설치된 장치의 UUID로 바꾼다.

```bash
xcodebuild -project StateFlowStudy.xcodeproj -scheme StateFlowDemo \
  -destination 'platform=iOS Simulator,id=11EF5219-1FAD-4C8E-B082-E02D78618E08' \
  -derivedDataPath /tmp/state-flow-derived-data \
  -parallel-testing-enabled NO test
```

코어 테스트와 앱 호스트 테스트, UI 테스트는 목적과 실행 프로세스가 다르다. 여기서 테스트 대상의 상태 모델 구현 자체는 [MVVM의 상태·취소 설계](/swift/mvvm-swift/)에서 설명한다. 이 글은 그 구현을 어떻게 관찰하고 깨뜨려 확인하는지에 집중한다.

| 층 | 확인할 것 | 이 예제 |
| --- | --- | --- |
| 코어 모델 | 상태 전이·응답 유효성·구독 수명 | Swift 패키지 테스트 11개 |
| 앱 호스트 | UIKit과 SwiftUI 연결의 실제 객체·바인딩 | hosted 테스트 4개 |
| 사용자 화면 | 버튼·텍스트·키 입력과 실패 후 복구 | UI 테스트 2개 |
{: .compare}

## 대기 시간을 고정하지 않고 응답을 제어한다

`ControlledService`는 실제 네트워크 대신 continuation을 저장한다. 테스트가 `succeed`나 `fail`을 부르기 전까지 요청은 완료되지 않는다. `waitForRequests`는 원하는 수의 요청이 서비스에 도착했는지 확인하는 게이트다.

```swift
actor ControlledService: ProfileService {
    private var nextID = 0
    private var continuations: [Int: CheckedContinuation<Profile, any Error>] = [:]
    private var waiters: [(Int, CheckedContinuation<Void, Never>)] = []

    func fetchProfile() async throws -> Profile {
        let id = nextID
        nextID += 1
        return try await withCheckedThrowingContinuation { continuation in
            continuations[id] = continuation
            let ready = waiters.filter { nextID >= $0.0 }
            waiters.removeAll { nextID >= $0.0 }
            ready.forEach { $0.1.resume() }
        }
    }

    func waitForRequests(_ count: Int) async {
        if nextID >= count { return }
        await withCheckedContinuation { waiters.append((count, $0)) }
    }

    func succeed(_ id: Int, name: String, premium: Bool = false) {
        continuations.removeValue(forKey: id)!.resume(
            returning: Profile(name: name, isPremium: premium)
        )
    }

    func fail(_ id: Int) {
        continuations.removeValue(forKey: id)!.resume(throwing: Failure.offline)
    }

    enum Failure: Error { case offline }
}
```

actor가 요청 번호와 continuation 저장소에 대한 접근을 직렬화한다. 각 요청 번호를 제거하면서 한 번만 resume한다. 이 테스트 더블은 취소 신호만으로 응답을 끝내지 않으므로, 취소에 협력하지 않는 서비스의 늦은 성공도 재현할 수 있다.

게이트에 도달한 뒤 assertion을 실행하기 때문에 “아마 100ms면 요청이 시작됐겠지”라는 시간 추정이 필요 없다. 다만 이 테스트용 게이트 자체에는 내부 timeout이 없다. 요청이 영원히 시작되지 않는 결함까지 다루는 CI에는 테스트 실행 상한과 대기 실패 진단도 필요하다. 제품용 요청 큐 구현이 아니다.

## 응답 순서를 뒤집어 오래된 성공을 차단하는지 본다

```swift
func testOlderSuccessCannotOverwriteNewerSuccess() async {
    let service = ControlledService()
    let model = ProfileModel(service: service)
    let old = Task { await model.load() }
    await service.waitForRequests(1)
    let new = Task { await model.load() }
    await service.waitForRequests(2)
    await service.succeed(1, name: "new")
    await new.value
    await service.succeed(0, name: "old")
    await old.value
    XCTAssertEqual(model.displayName, "new")
    print("PROFILE out-of-order success: new kept")
}
```

실행 순서는 명시적이다. 첫 load가 서비스에 도착한 뒤 두 번째 load를 시작한다. 두 요청이 준비되면 두 번째를 먼저 성공시키고, 그 Task가 끝난 뒤 첫 번째를 성공시킨다. 마지막 표시 이름은 `new`여야 한다.

1. **첫 요청** `old` Task로 load를 시작하고 `waitForRequests(1)`로 서비스 도착을 기다린다
2. **두 번째 요청** `new` Task로 load를 시작하고 `waitForRequests(2)`로 기다린다
3. **두 번째 먼저 성공** `succeed(1, name: "new")` 뒤 `await new.value`
4. **첫 번째 늦게 성공** `succeed(0, name: "old")` 뒤 `await old.value`
5. **표시 이름이 `new`로 남았나?**
   - 예: 모델이 요청의 최신성을 구분해 오래된 성공을 차단했다
   - 아니오: `guard request == revision`을 뺀 복사본처럼 `old`가 남아 실패한다
{: .logic-flow data-title="응답 순서를 뒤집는 테스트의 흐름"}

`await new.value`와 `await old.value`는 해당 모델 갱신 경로가 끝난 뒤 결과를 검사하기 위한 대기다. 테스트가 자식 작업을 시작만 하고 끝나면 늦게 실패하거나 잘못된 성공으로 기록할 수 있다. 이처럼 완료를 기다리는 것과 서버 응답 순서를 통제하는 것은 서로 다른 역할이다.

취소 테스트와도 구분한다. 이 케이스는 두 작업 중 하나를 취소하지 않는다. 그래서 취소 여부 검사만으로는 통과할 수 없고, 모델이 요청의 최신성을 구분해야 한다. 별도 테스트에서는 Task를 취소한 뒤 서비스가 성공해도 그 결과가 표시되지 않는지 확인한다.

## 테스트가 실제 결함을 잡는지 확인한다

별도의 임시 소스 복사본에서 모델의 성공 경로에 있는 `guard request == revision` 한 줄을 제거했다. 응답 역전 테스트를 골라 실행하자 기대값 `new` 대신 `old`가 남아 실패했다. 정상 소스는 바꾸지 않았고 내려받는 ZIP에도 변형 코드는 들어 있지 않다.

```bash
swift test --filter ProfileModelTests.testOlderSuccessCannotOverwriteNewerSuccess
```

이 실행은 결함을 넣은 복사본에서 실패하는 것이 정상이다. 테스트 안의 `print`는 assertion이 실패한 뒤에도 실행될 수 있으므로 로그 문구만 보고 통과라고 판단하지 않는다. 이번 변형에서도 runner가 기록한 실패와 실제 assertion 결과를 기준으로 확인했다.

이는 커버리지 숫자와 다른 질문이다. 코드를 통과해 실행했다는 사실만 아니라, 지키려는 동작이 깨졌을 때 assertion이 실패하는지 확인했다. 이번 변형 한 가지가 모든 잠재 결함을 잡는다는 뜻은 아니다.

## UI 테스트에서는 실제 화면의 실패와 복구를 본다

```swift
func testProfileFailureAndRetryChangeVisibleUI() {
    let app = XCUIApplication()
    app.launch()
    let state = app.staticTexts["profileState"]
    XCTAssertTrue(state.waitForExistence(timeout: 5))
    XCTAssertTrue(app.staticTexts["★ yep"].waitForExistence(timeout: 5))
    app.buttons["failProfile"].tap()
    XCTAssertTrue(app.staticTexts["프로필을 불러오지 못했습니다."].waitForExistence(timeout: 5))
    app.buttons["reloadProfile"].tap()
    XCTAssertTrue(app.staticTexts["★ yep"].waitForExistence(timeout: 5))
    print("UI PROFILE loaded -> failed -> loaded visible")
}
```

이 테스트는 앱을 실행하고 프로필 로딩 결과를 기다린다. 실패 버튼을 누르면 오류 문구가, 재시도 버튼을 누르면 성공한 이름이 화면에 나타나야 한다. 모델 프로퍼티를 직접 읽는 테스트와 달리 앱의 화면 연결까지 거친다. 실제 서버 장애를 만든 것은 아니고 앱의 고정 서비스가 실패를 재현한다.

1. **앱 실행** `profileState`가 나타나길 기다린다
2. **로딩 성공** `★ yep`이 보인다
3. **실패 버튼** `failProfile`을 누르면 오류 문구가 나타난다
4. **재시도 버튼** `reloadProfile`을 누르면 다시 `★ yep`이 보인다
{: .flow}

`profileState`, `failProfile`, `reloadProfile`은 앱 소스에 붙인 접근성 식별자다. 식별자는 테스트가 요소를 찾는 수단이고 VoiceOver가 사용자에게 읽어 줄 이름과 구분한다. UI 테스트를 녹화해 얻은 화면 좌표나 요소 인덱스를 그대로 유지하는 것보다 의미 있는 식별자로 찾는 편이 구조를 설명하기 쉽다.

`waitForExistence(timeout: 5)`는 최대 5초 안에 요소가 나타나는지를 기다린다. 매번 5초를 고정 대기하는 `sleep`이 아니며, 성공했다는 사실이 응답 성능 기준을 충족했다는 뜻도 아니다. 다른 UI 테스트는 실제 영문 키 입력, 외부 값 변경, Binding 교체와 입력 필드 제거까지 확인한다.

## async 테스트와 expectation을 고르는 기준

완료를 `async` 결과로 받을 수 있다면 테스트도 비동기 함수로 쓰고 그 결과를 기다릴 수 있다. 콜백 기반 API는 expectation을 등록하고 완료 시 fulfill하는 방식으로 다룰 수 있다. 둘 다 테스트 함수가 검증 전에 끝나지 않게 하려는 수단이다.

메인 액터에서 비동기 UI 상태를 검사할 때는 액터가 진행할 수 있게 대기해야 한다. 어떤 큐를 막는 동기 wait가 필요한 완료 작업까지 가로막지 않는지도 확인한다. 콜백의 중복 완료, 실패와 취소도 테스트 입력에 포함해야 한다.

`@testable import StateFlowCore`는 테스트 빌드가 허용한 모듈의 internal 선언 접근에 쓰인다. private 선언을 전부 여는 기능은 아니다. 이 예제의 성공 여부는 내부 구현의 호출 횟수보다 사용자에게 드러나는 상태·이름·구독 전달을 중심으로 검사한다.

## 검증한 범위

코어 11개, hosted iOS 4개와 UI 2개를 실행했다. 정상 소스에서는 통과했고, 성공 경로의 최신 요청 검사를 제거한 임시 복사본에서는 응답 역전 테스트가 실패했다. 실행 로그는 이 글의 상태 전이와 UI 동작을 확인하는 근거이며 성능 벤치마크가 아니다.

실제 HTTP, 인증 만료, 한국어 IME 조합, VoiceOver 음성·탐색 순서와 실기기 동작은 검사하지 않았다. 모델 테스트가 통과한 것을 화면 테스트나 서비스 통합 검증이 끝났다는 의미로 확대하지 않는다.

테이블 입력으로 순수 함수의 경계를 확인하려면 [Swift Testing 경계값 테스트](/ios/swift-testing/)로 이어진다. 테스트 도구를 바꿔도 무엇을 관찰하고 어떤 실패를 재현할지 정하는 책임은 남는다.

## 참고

- [Apple: Asynchronous Tests and Expectations](https://developer.apple.com/documentation/xctest/asynchronous-tests-and-expectations)
- [Apple: waitForExistence](https://developer.apple.com/documentation/xcuiautomation/xcuielement/waitforexistence(timeout:))
- [Apple: Adding tests to your Xcode project](https://developer.apple.com/documentation/xcode/adding-tests-to-your-xcode-project)
