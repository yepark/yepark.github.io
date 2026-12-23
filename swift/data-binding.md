---
title: "Swift Box 바인딩에 구독 해제와 전달 순서 구현하기"
parent: "Swift"
study_group: design
nav_order: 11
permalink: /swift/data-binding/
last_modified_at: 2026-12-04
seo:
  type: BlogPosting
date: 2026-11-01
description: "MainActor에 격리한 Box에서 초기 값, 다중 구독, 취소 토큰, 콜백 중 구독 변경과 중첩 대입을 구현하고 테스트합니다. Observation·Combine과의 선택 기준도 구분합니다."
first_written: 2026-11-01
last_modified_date: 2026-12-04
tags: [Swift, Data-Binding, MVVM, Observation]
---

# Swift Box 바인딩에 구독 해제와 전달 순서 구현하기
{: .no_toc }

{% include article-toc.md %}

{: .note }
2021년 5월에 쓰다 만 초안을 2026년 11월에 새로 써서 처음 공개했다.

화면을 닫았는데 모델이 계속 이전 화면의 클로저를 호출한다. 상태를 담는 `Box`에 listener 하나만 넣으면 값 전달은 만들 수 있지만, 누가 구독을 소유하고 언제 제거하는지는 해결되지 않는다.

이 글에서는 구독 등록이 취소 토큰을 반환하는 작은 UI용 `ValueBox`를 완성한다. 한 값을 여러 곳에서 관찰하고, 구독을 해제하고, 알림 중에 다른 구독이 바뀌는 경우까지 실제 출력으로 확인한다.

## 실행할 소스와 범위를 정한다

[StateFlowStudy 전체 소스](/assets/examples/swift/state-flow.zip)를 풀고 `state-flow`에서 `swift test`를 실행한다. 같은 소스의 [MVVM 예제](/swift/mvvm-swift/)도 함께 검사한다.

Swift 도구 6.4 이상을 요구한다. Swift 6.4.2, Swift 6 언어 모드, macOS 27.2.1에서 테스트를 실행했다. 토큰의 `isolated deinit`은 Swift 6.2에 구현된 기능이며, 이 예제는 구형 Swift 컴파일러 호환을 제공하지 않는다.

이 Box는 **메인 액터 전용 UI 바인딩**이다. 메인 액터는 UI 상태를 접근할 실행 경계를 Swift 타입에 선언하는 방법이다. 여러 스레드에서 자유롭게 호출하는 범용 스트림이나 Combine 대체 구현이 아니다.

## 등록·값 전달·취소를 하나의 수명으로 묶는다

구독에는 세 객체가 관여한다.

| 객체 | 보관하는 것 | 수명이 끝날 때 |
| --- | --- | --- |
| `ValueBox` | 현재 값, 순서와 ID로 구분한 listener | listener 클로저도 함께 해제 |
| `ObservationToken` | 자기 ID를 제거할 취소 클로저 | 해당 구독 해제 |
| 화면 또는 소비자 | 필요한 토큰 | 명시적 취소 또는 토큰 해제 |
{: .compare}

토큰이 Box를 강하게 잡으면 토큰을 오래 보관할수록 Box도 살아 있다. 아래 구현은 취소 클로저에서 Box를 약하게 캡처한다. 반대로 listener가 화면을 강하게 잡으면 `화면 → 토큰`, `Box → listener → 화면` 관계로 화면이 원치 않게 남을 수 있다. 화면에 연결할 때는 listener의 캡처도 검토한다.

## 전체 구현

실행 소스 `ValueBox.swift`다. 값 전달 중에 들어온 새 값은 `pending`에 넣고 현재 이벤트가 끝난 뒤 처리한다.

```swift
import Foundation

@MainActor
public final class ObservationToken {
    private var cancellation: (() -> Void)?

    init(_ cancellation: @escaping () -> Void) {
        self.cancellation = cancellation
    }

    public func cancel() {
        let action = cancellation
        cancellation = nil
        action?()
    }

    isolated deinit {
        cancellation?()
    }
}

@MainActor
public final class ValueBox<Value> {
    public typealias Listener = @MainActor (Value) -> Void
    private var listeners: [UUID: Listener] = [:]
    private var order: [UUID] = []
    private var pending: [Value] = []
    private var isDelivering = false
    private var storedValue: Value

    public init(_ value: Value) {
        storedValue = value
    }

    public var value: Value {
        get { storedValue }
        set {
            storedValue = newValue
            pending.append(newValue)
            drain()
        }
    }

    public func observe(_ listener: @escaping Listener) -> ObservationToken {
        let id = UUID()
        listeners[id] = listener
        order.append(id)
        let token = ObservationToken { [weak self] in
            self?.listeners.removeValue(forKey: id)
            self?.order.removeAll { $0 == id }
        }
        listener(storedValue)
        return token
    }

    private func drain() {
        guard !isDelivering else { return }
        isDelivering = true
        defer { isDelivering = false }
        var index = 0
        while index < pending.count {
            let event = pending[index]
            index += 1
            let ids = order
            for id in ids {
                listeners[id]?(event)
            }
        }
        pending.removeAll(keepingCapacity: true)
    }
}
```

`@MainActor`는 등록·대입·해제가 같은 격리 영역에서 실행되게 한다. 코드에 lock을 추가하지 않았고 `@unchecked Sendable`로 검사를 피하지 않았다. 백그라운드 작업의 결과를 이 UI 상태에 쓰려면 호출자가 메인 액터로 전달해야 한다.

제네릭 `Value`에 클래스 참조가 들어 있어도 Box는 객체를 깊은 복사하지 않는다. listener들이 같은 객체를 볼 수 있고, 객체 내부 변경은 `box.value` 재대입 없이 자동 알림을 만들지 않는다. 내부 참조의 변경 책임도 별도로 정해야 한다.

## 처음 관찰할 때 현재 값도 전달한다

`observe`는 ID와 클로저를 저장하고, 토큰을 만든 뒤 현재 값을 즉시 전달한다. 따라서 호출자가 토큰을 받기 전에 초기 콜백이 실행된다. API 사용자는 이 순서를 알아야 한다. 초기 콜백에서 아직 대입되지 않은 자기 토큰을 참조하는 코드로 설계하지 않는다.

1. **저장** 새 `UUID`와 listener 클로저를 저장하고 순서 배열에 ID를 넣는다
2. **토큰 생성** Box를 약하게 캡처한 취소 클로저로 토큰을 만든다
3. **초기 전달** 현재 값을 listener에 즉시 전달한다
4. **반환** 호출자는 초기 콜백이 끝난 뒤에 토큰을 받는다
{: .flow}

다운로드 소스의 `StateFlowProbe` 실행 파일이다. `swift run StateFlowProbe`로 실행한다.

```swift
import StateFlowCore

@main
struct StateFlowProbe {
    @MainActor
    static func main() {
        let name = ValueBox("initial")
        let first = name.observe { print("A:", $0) }
        let second = name.observe { print("B:", $0) }
        name.value = "one"
        first.cancel()
        first.cancel()
        name.value = "two"
        withExtendedLifetime(second) {}
    }
}
```

실제로 나온 값은 다음과 같다.

```text
A: initial
B: initial
A: one
B: one
B: two
```

다음은 테스트가 확인한 구독 순서다.

```text
초기 값 initial
A 등록 → A는 initial 수신
B 등록 → B는 initial 수신
one 대입 → A와 B 수신
A 취소 → A 취소 재호출
two 대입 → B만 수신
```

실제 테스트는 A에 `[initial, one]`, B에 `[initial, one, two]`가 남았는지 검사했다. 두 번째 `cancel()`은 아무 일도 하지 않았다. `cancel`이 먼저 취소 클로저를 비우고 꺼낸 클로저를 호출하기 때문이다.

토큰을 보관하지 않으면 등록 직후 토큰이 해제돼 이후 변경을 받지 못한다. 초기 콜백을 받았다는 사실만으로 구독 수명을 보관했다고 판단하면 안 된다.

## 알림 중 구독이 바뀌면 어떻게 될까

딕셔너리를 순회하면서 바로 수정하는 구현은 전달 순서와 컬렉션 변경을 함께 다뤄야 한다. 여기서는 현재 ID 순서를 `ids`로 복사한다. 각 ID의 클로저는 **호출 직전** 딕셔너리에서 다시 찾는다.

따라서 A 콜백이 B를 취소하면, B의 ID가 복사본에 있어도 실제 클로저가 없어 그 이벤트를 받지 않는다. A 콜백이 C를 등록하면 C는 등록 시점의 현재 값을 초기 전달로 한 번 받는다. 현재 알림의 ID 복사본에는 C가 없어 같은 이벤트를 두 번 전달하지 않는다.

이것은 이 작은 Box에서 정한 정책이다. 모든 관찰 라이브러리가 같은 순서를 보장하는 것은 아니다. 구독자마다 알림 중 등록·취소가 생기는 UI라면 이 정책이 요구와 맞는지 확인한다.

## 콜백에서 값을 다시 쓰면 재귀 대신 다음 이벤트로 보낸다

A가 값 1을 받고 Box에 2를 대입한다고 하자. 그 자리에서 모든 listener를 재귀 호출하면 B는 2를 먼저 받고 나중에 1을 받을 수 있다. 현재 구현은 새 값을 큐에 넣고 원래 이벤트의 전달을 먼저 끝낸다.

테스트에서 관찰한 순서는 다음과 같다.

```text
A1 B1 A2 B2
```

`isDelivering`이 켜져 있으면 안쪽 `drain()`은 반환한다. 바깥 `while`이 `pending`에 추가된 이벤트를 이어서 처리한다. 매번 `removeFirst()`로 배열 앞을 이동시키는 대신 인덱스로 읽고 마지막에 비운다.

값 대입부터 전달까지의 순서는 이렇다.

1. **대입** setter가 `storedValue`를 즉시 바꾸고 새 값을 `pending`에 넣은 뒤 `drain()`을 부른다
2. **이미 전달 중인가?**
   - 예: 안쪽 `drain()`은 반환한다. 바깥 `while`이 추가된 이벤트를 이어서 처리한다
   - 아니오: `isDelivering`을 켜고 전달을 시작한다
3. **이벤트 꺼내기** 인덱스로 `pending`의 다음 값을 읽고 현재 ID 순서를 `ids`로 복사한다
4. **listener 호출** 각 ID의 클로저를 호출 직전 딕셔너리에서 다시 찾는다. 취소된 listener는 건너뛴다
5. **`pending`에 남은 이벤트가 있나?**
   - 있다: 3단계로 돌아간다
   - 없다: `pending`을 비우고 `defer`가 `isDelivering`을 끈다
{: .logic-flow data-title="ValueBox가 이벤트를 전달하는 흐름"}

현재 값 `storedValue`는 대입 즉시 바뀐다. 그래서 B가 이벤트 1을 받는 중 `box.value`를 다시 읽으면 이미 2일 수 있다. **이번 이벤트의 값은 콜백 인자**로 읽는다. 현재 값과 모든 이벤트의 순간을 같은 개념으로 사용하지 않는다.

이 Box는 같은 값 대입을 걸러 내거나 여러 값을 하나로 합치지 않는다. 1을 두 번 쓰면 두 번 전달한다. listener가 매 이벤트마다 새 값을 끝없이 쓰면 큐도 계속 늘고 호출이 끝나지 않는다. 재귀를 큐로 바꾼 것이 무한 피드백을 해결한 것은 아니다. 입력과 출력의 방향, 중복 제거 조건은 호출하는 쪽에서 정한다.

## 명시적 취소와 deinit을 구분한다

토큰의 `isolated deinit`은 자기 취소 클로저를 메인 액터에서 실행한다. 이번 테스트에서는 메인 액터에서 마지막 참조를 제거했고 다음 값이 전달되지 않았다.

다른 실행 문맥에서 마지막 참조를 제거하면 해당 액터에서 deinit을 실행할 작업이 예약될 수 있다. 해제 순간에 모든 정리가 이미 끝났다고 가정하지 않는다. 화면 종료 시 즉시 관찰을 끝내야 하면 메인 액터에서 `cancel()`을 명시적으로 호출한다. Swift Evolution SE-0371도 해제 시점의 비결정성 때문에 빠르고 예측 가능한 자원 정리에는 명시적 종료를 권한다.

토큰 해제가 화면의 `viewDidDisappear`와 같은 사건도 아니다. 화면이 다른 객체에 보관돼 있으면 계속 살아 있다. 보이지 않을 때 구독을 끊을지, 다음 표시 때 새로 구독할지는 화면의 정책으로 정한다.

## 검증한 경계

테스트 6개가 다음 결과를 확인했다. 시간 지연이나 UI 수동 조작 없이 메인 액터에서 등록·대입·해제를 실행했다.

| 조건 | 결과 |
| --- | --- |
| 초기 전달과 두 구독 | 각자 초기 값과 이후 값 수신 |
| 같은 토큰을 두 번 취소 | 중복 취소 없이 이후 전달 중단 |
| 토큰의 마지막 참조 해제 | 해당 구독이 다음 값을 받지 않음 |
| 콜백 안에서 다음 구독 취소 | 취소된 listener를 건너뜀 |
| 콜백 안에서 구독 추가 | 초기 전달 한 번, 다음 값 정상 수신 |
| 콜백 안에서 중첩 대입 | `A1 B1 A2 B2` 순서 |
| 토큰만 남기고 Box 해제 | Box가 해제됨. 취소 재호출 가능 |

실행 로그 일부다.

```text
BOX initial+cancel twice: A=[initial, one], B=[initial, one, two]
BOX token deinit: no later delivery
BOX remove during callback: cancelled listener skipped
BOX nested writes: A1 B1 A2 B2
BOX weak cancellation capture: box released
```

## 직접 만든 Box를 선택할 기준

현재 구현의 값 한 번 전달은 현재 구독자 수에 비례한다. 취소 시 순서 배열에서 ID를 지우는 일도 구독자 수에 비례한다. ID 딕셔너리와 순서 배열, 대기 이벤트를 함께 보관한다. 이 비용은 설계에서 계산한 특성이며 실제 기기 처리량을 측정한 수치는 아니다.

| 요구 | 검토할 방법 |
| --- | --- |
| 작은 UIKit 화면의 한 값 전달, 동작 원리 학습 | 이처럼 범위를 제한한 Box |
| SwiftUI가 읽은 모델 속성에 따라 화면 갱신 | Observation |
| 여러 입력 조합, 오류·완료·스케줄러 제어 | Combine 또는 기존 반응형 도구 |
| 비동기 소비와 생산 속도 관리 | AsyncSequence와 버퍼·수명 정책 |
{: .compare}

기능이 늘 때마다 이 Box에 연산자를 계속 붙이기 전에 기존 도구가 제공하는 보장을 비교한다. 한 값의 변경 알림과 네트워크 요청의 취소는 같은 API가 아니다.

## 정리

바인딩은 값을 저장하는 것과 값을 전달하는 것, 전달을 끝내는 것을 함께 설계해야 한다. 구독 토큰을 실제 ID 제거에 연결하고, 알림 중 구독 변경과 중첩 쓰기의 순서를 정해 실행했다. UI에만 필요한 관찰이라면 격리 범위도 UI 상태의 소유자와 맞춘다.

이어서 [UIKit 입력을 SwiftUI에 연결하기](/swiftui/uikit-preview/)에서 UIKit의 입력 이벤트를 Binding으로 전달하는 경계를 확인한다.

## 참고

- [Apple, Observation](https://developer.apple.com/documentation/observation)
- [Swift Evolution SE-0371, Isolated synchronous deinit](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0371-isolated-synchronous-deinit.md)
- [Apple, Combine](https://developer.apple.com/documentation/combine)
- [Apple, AsyncStream](https://developer.apple.com/documentation/swift/asyncstream)
