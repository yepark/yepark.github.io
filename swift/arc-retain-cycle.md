---
title: "ARC와 순환 참조: weak·unowned와 캡처 목록으로 해제 시점 확인하기"
description: "deinit이 찍히는 순서로 ARC가 객체를 놓는 시점을 확인하고, 객체끼리와 클로저가 만드는 순환 참조를 weak·unowned·캡처 목록으로 끊습니다. 끝나지 않는 Task가 self를 붙잡는 경우와 unowned가 프로그램을 멈추는 경우도 실행합니다."
parent: Swift
study_group: language
nav_order: 15
permalink: /swift/arc-retain-cycle/
date: 2026-12-17
first_written: 2026-12-17
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
seo:
  type: BlogPosting
tags: [Swift, ARC, Memory, Closure, Concurrency]
---

# ARC와 순환 참조: weak·unowned와 캡처 목록으로 해제 시점 확인하기
{: .no_toc }

{% include article-toc.md %}

화면을 닫았는데 그 화면의 모델에 넣어 둔 `deinit` 로그가 찍히지 않는다. 앱은 멀쩡히 돌아가고 오류도 없다. 그런데 같은 화면을 열고 닫을 때마다 모델이 하나씩 쌓이고, 이미 닫힌 화면의 모델이 계속 알림을 받아 네트워크 요청을 보낸다.

Swift는 ARC(Automatic Reference Counting)로 클래스 인스턴스의 메모리를 관리한다. 강한 참조가 하나도 남지 않은 순간 인스턴스를 해제한다. 가비지 컬렉터처럼 나중에 한꺼번에 찾아서 치우는 단계가 없으므로, 서로를 강하게 붙잡은 객체는 영원히 남는다.

[클로저 글](/swift/swift-closure/)에서 캡처 목록과 순환 참조를 짧게 봤다. 이 글은 실행 예제 하나로 해제 순서를 직접 찍고, 순환이 생기는 모양 네 가지와 끊는 방법, 그리고 `weak`와 `unowned`를 고르는 기준을 정리한다.

## 예제를 실행한다

[arc-lifetimes 전체 소스 다운로드](/assets/examples/swift/arc-lifetimes.zip)를 풀고 `arc-lifetimes` 폴더에서 실행한다. Swift 6 언어 모드의 Swift 패키지이고, macOS 13 이상이 필요하다.

<!-- RUN-ON-MAC: `swift --version`과 macOS 버전을 확인해 "Swift x.y.z, macOS xx.x에서 실행했다." 한 문장으로 이 자리에 넣는다 -->

```bash
swift run ArcLab           # 실험 1~7
swift run ArcLab crash     # 마지막에 unowned 오류로 일부러 멈춘다
```

모든 클래스는 `init`과 `deinit`에서 자기 이름을 출력한다. 객체가 살아 있는지는 `weak var` 탐침(probe)으로 확인한다. `weak` 참조는 개수를 올리지 않으므로, 탐침을 걸어 둔다고 객체의 수명이 늘어나지 않는다. 객체가 해제되면 탐침은 자동으로 `nil`이 된다.

## 강한 참조가 0이 되는 순간 해제된다

변수 두 개가 같은 `Room`을 가리키게 한 뒤 하나씩 `nil`로 바꾼다.

```swift
var first: Room? = Room("거실")
var second = first
print("  first = nil")
first = nil
print("  second = nil")
second = nil
```

<!-- RUN-ON-MAC: `swift run ArcLab` 출력에서 "== 1. 강한 참조 두 개" 블록 전체를 ```text 코드 블록으로 붙인다 -->

클래스는 참조 타입이므로 `var second = first`는 인스턴스를 복사하지 않고 같은 인스턴스를 가리키는 참조를 하나 더 만든다. 강한 참조가 둘이 되고, 하나를 `nil`로 바꿔도 하나가 남는다. `deinit`은 마지막 강한 참조가 사라질 때 불린다. 값 타입과 참조 타입의 차이는 [구조체와 클래스](/swift/struct-class/)에서 다뤘다.

### deinit 본문이 먼저, 저장 프로퍼티는 그다음

`House`는 저장 프로퍼티로 `Lamp`를 가진다. `House`가 해제될 때의 순서를 찍는다.

```swift
final class House {
    let lamp = Lamp()

    deinit {
        print("  deinit House (lamp에 아직 접근할 수 있다: \(type(of: lamp)))")
    }
}
```

<!-- RUN-ON-MAC: "== 2. 소멸 순서" 블록 전체를 ```text 코드 블록으로 붙인다 -->

`deinit` 본문은 인스턴스의 모든 프로퍼티에 접근할 수 있다. 그래서 본문이 끝나기 전에 프로퍼티가 먼저 사라질 수는 없다. 본문이 끝난 뒤에 `House`가 갖던 강한 참조가 놓이고, `Lamp`의 개수가 0이 되어 `Lamp`의 `deinit`이 이어서 불린다. `deinit`에서 정리 작업을 할 때 자기 프로퍼티를 믿고 써도 되는 이유다.

## 모양 1: 두 객체가 서로를 강하게 잡는다

폴더는 파일 목록을 갖고, 파일은 자기가 들어 있는 폴더를 안다. 양쪽을 모두 강한 참조로 만들면 순환이 된다.

```swift
final class LeakyFolder {
    var files: [LeakyFile] = []
}

final class LeakyFile {
    var folder: LeakyFolder?          // 강한 역참조
}
```

`do` 블록 안에서 폴더와 파일을 만들어 서로 연결한 뒤 블록을 벗어난다. 지역 변수 `folder`와 `file`이 사라지면서 강한 참조가 하나씩 줄지만, 폴더는 파일이, 파일은 폴더가 붙잡고 있어 둘 다 1에서 멈춘다.

<!-- RUN-ON-MAC: "== 3-1"과 "== 3-2" 블록 전체를 ```text 코드 블록 하나로 붙인다 -->

1. **연결** 폴더 → 파일, 파일 → 폴더 두 강한 참조가 생긴다. 각자 지역 변수까지 합쳐 개수는 2다
2. **범위 종료** 지역 변수 `folder`, `file`이 사라져 각자 1이 된다
3. **역참조가 강한가?**
   - 예: 서로 1에서 멈춘다. `deinit`이 불리지 않고, 이 두 객체에 닿을 길도 없다
   - 아니오(`weak`): 폴더는 0이 되어 해제되고, 폴더가 놓은 파일도 0이 되어 해제된다
{: .logic-flow data-title="역참조가 강할 때와 약할 때"}

고치는 방법은 둘 중 한쪽, 보통 **소유하지 않는 쪽**의 참조를 `weak`로 바꾸는 것이다. 폴더가 파일을 소유하고 파일은 폴더를 가리키기만 하므로 파일 쪽을 약하게 만든다.

```swift
final class File {
    weak var folder: Folder?          // 개수를 올리지 않는다
}
```

`weak` 참조는 언제든 `nil`이 될 수 있으므로 타입이 항상 옵셔널이다. 대상이 해제되면 ARC가 자동으로 `nil`을 넣는다. 위임자 패턴의 `weak var delegate`도 같은 이유다. 화면이 위임 객체를 소유하는 경우가 많으므로, 거꾸로 가리키는 `delegate`를 약하게 둔다. 이때 프로토콜은 `AnyObject`를 상속해야 한다. 구조체에는 참조 개수가 없어서 `weak`를 붙일 수 없기 때문이다.

```swift
protocol DownloadDelegate: AnyObject {
    func downloadDidFinish()
}
```

## 모양 2: 클로저가 self를 강하게 잡는다

클로저도 참조 타입이다. 클로저가 `self`를 쓰면 기본적으로 `self`를 강하게 캡처한다. 그 클로저를 `self`의 프로퍼티에 저장하면 `self → 클로저 → self` 순환이 된다.

```swift
final class Downloader {
    var onFinish: (() -> Void)?

    func prepareStrong() {
        onFinish = {
            self.finishedCount += 1
            print("  \(self.name) 완료 \(self.finishedCount)회")
        }
    }
}
```

Swift가 클래스의 탈출 클로저(escaping closure) 안에서 `self.`를 명시하게 하는 이유가 이것이다. 강한 캡처가 일어나는 자리를 코드에서 눈으로 보이게 한다.

실험 4-1은 이 `Downloader`를 범위 밖으로 보낸 뒤 살아 있는지 보고, `onFinish = nil`로 순환을 직접 끊은 다음 다시 확인한다.

<!-- RUN-ON-MAC: "== 4-1" 블록 전체를 ```text 코드 블록으로 붙인다 -->

순환은 어느 한 고리만 끊어도 풀린다. 작업이 끝나는 시점이 분명하다면 끝날 때 `onFinish = nil`로 클로저를 놓는 것도 올바른 방법이다. 다만 "끝날 때"가 오지 않는 경로(취소, 오류, 화면 닫기)가 하나라도 있으면 그 경로에서 누수가 난다. 그래서 보통은 처음부터 약하게 캡처한다.

### [weak self]와 guard let self

```swift
func prepareWeak() {
    onFinish = { [weak self] in
        guard let self else {
            print("  이미 해제된 Downloader라 아무것도 하지 않는다")
            return
        }
        self.finishedCount += 1
        print("  \(self.name) 완료 \(self.finishedCount)회")
    }
}
```

`[weak self]`는 캡처 목록이다. 클로저가 만들어지는 순간 `self`를 약한 참조로 캡처한다. 클로저 안의 `self`는 `Downloader?` 타입이 되고, `guard let self`로 꺼내면 그 실행 동안에만 강한 참조가 생긴다. 실행이 끝나면 놓인다.

실험 4-2는 클로저만 바깥 변수 `keptCallback`에 따로 보관해 두고 `Downloader`를 범위 밖으로 보낸다. 그다음 보관해 둔 클로저를 부른다.

<!-- RUN-ON-MAC: "== 4-2" 블록 전체를 ```text 코드 블록으로 붙인다 -->

클로저가 살아 있어도 `Downloader`는 해제된다. 늦게 불린 클로저는 `guard`에서 빠져나간다. 이미 닫힌 화면에 결과를 그리려다 생기는 문제를 이 분기가 막는다.

## 모양 3: 순환이 아니라 수명 연장

모든 강한 캡처가 순환은 아니다. 클로저를 `self`가 아닌 **다른 곳**이 갖고 있으면 순환은 생기지 않는다. 대신 그곳이 클로저를 놓을 때까지 객체의 수명이 늘어난다.

```swift
var pendingWork: [() -> Void] = []
do {
    let room = Room("회의실")
    pendingWork.append { print("  예약 작업 실행: \(room.name)") }
}
// room은 pendingWork가 놓을 때까지 산다
pendingWork.removeAll()
```

<!-- RUN-ON-MAC: "== 4-3" 블록 전체를 ```text 코드 블록으로 붙인다 -->

실무에서 이 모양은 이렇게 나타난다.

| 클로저를 가진 쪽 | 언제 놓나 | 누수가 되는 조건 |
| --- | --- | --- |
| `DispatchQueue.main.async { self... }` | 클로저가 한 번 실행된 뒤 | 없다. 실행 시점까지만 늦게 해제된다 |
| `UIView.animate(withDuration:) { self... }` | 애니메이션이 끝난 뒤 | 없다 |
| `Timer.scheduledTimer(withTimeInterval:repeats: true) { self... }` | `invalidate()`를 부를 때 | 반복 타이머를 무효화하지 않으면 계속 남는다 |
| `NotificationCenter.addObserver(forName:object:queue:using:)` | 돌려받은 토큰으로 관찰을 해제할 때 | 해제하지 않으면 블록과 `self`가 함께 남는다 |
| `self.onFinish = { self... }` | `self`가 놓을 때 | 항상 순환이다 |
{: .compare}

반복 타이머와 블록 기반 알림 관찰은 `self`가 타이머나 토큰을 프로퍼티로 갖지 않아도 남는다. 실행 루프와 알림 센터가 블록을 놓지 않기 때문이다. 이 둘은 `[weak self]`로 객체가 해제되게 만든 뒤, `deinit`에서 `invalidate()`나 관찰 해제를 불러 블록까지 정리한다. `[weak self]`가 없으면 `deinit`이 불리지 않으니 `deinit`의 정리 코드도 실행되지 않는다.

{: .note }
판단 기준은 "`self`를 썼는가"가 아니라 "**이 클로저를 누가, 언제까지 갖고 있는가**"다. 클로저의 소유자가 `self`이거나 `self`가 소유한 객체면 순환이다. 소유자가 바깥에 있고 언젠가 놓는다면 수명 연장이고, 놓지 않는다면 누수다.

## 캡처 목록은 그 순간의 값을 복사한다

캡처 목록에는 `weak self`만 쓰는 게 아니다. 값 타입 변수를 적으면 클로저가 만들어지는 순간의 값을 복사한다.

```swift
func captureListDemo() {
    var count = 1
    let readsVariable = { print("  캡처 목록 없음: count = \(count)") }
    let copiedValue = { [count] in print("  [count]로 복사: count = \(count)") }
    count = 2
    readsVariable()
    copiedValue()
}
```

<!-- RUN-ON-MAC: "== 5" 블록 전체를 ```text 코드 블록으로 붙인다 -->

캡처 목록이 없으면 클로저는 변수 자체를 캡처하므로, 클로저를 부르는 시점의 값을 읽는다. `[count]`는 클로저를 만드는 시점에 값을 평가해 클로저 안의 상수로 넣는다. `[weak self]`도 같은 규칙이다. 클로저를 만드는 순간에 `self`를 약한 참조로 바꿔 담는다.

이 규칙은 순환을 피할 때도 쓸모가 있다. 클로저가 `self` 전체가 아니라 `self`의 값 몇 개만 필요하면, 그 값만 캡처 목록에 담는다.

```swift
onFinish = { [name] in
    print("\(name) 완료")             // self를 캡처하지 않는다
}
```

## 모양 4: 끝나지 않는 Task가 self를 붙잡는다

Swift Concurrency로 넘어오면 같은 문제가 조금 다른 모양으로 나타난다. 화면 모델이 `AsyncStream`을 구독하는 `Task`를 만들어 프로퍼티에 저장한다고 하자. `Task`의 클로저가 `self`를 강하게 잡고 있으면, 스트림이 끝나지 않는 한 `Task`도 끝나지 않고 `self`도 놓이지 않는다.

`[weak self]`를 붙였는데도 새는 경우가 있다. `guard let self`를 **반복문 앞**에 둔 경우다.

```swift
func startHoldingSelf(_ prices: AsyncStream<Int>) {
    task = Task { [weak self] in
        guard let self else { return }
        for await price in prices {      // 여기서 기다리는 동안에도 self는 강한 참조다
            self.lastPrice = price
        }
    }
}
```

`guard let self`가 만든 강한 참조는 그 범위가 끝날 때까지 산다. 그 범위 안에 끝나지 않는 `for await`가 있으니, 결국 처음부터 강하게 캡처한 것과 같다. 강한 참조를 **값 하나를 처리하는 동안**으로 좁혀야 한다.

```swift
func startWeakPerValue(_ prices: AsyncStream<Int>) {
    task = Task { [weak self] in
        for await price in prices {
            guard let self else { break }
            self.lastPrice = price
        }
    }
}

deinit {
    task?.cancel()
}
```

1. **Task 시작** 클로저가 `self`를 약하게 캡처하고, `for await`에서 다음 값을 기다린다
2. **기다리는 동안 강한 참조가 있나?**
   - 반복 앞 `guard`: 있다. 화면이 놓아도 `self`는 남는다
   - 값마다 `guard`: 없다. 화면이 놓으면 개수가 0이 된다
3. **`deinit`** `task?.cancel()`로 구독 작업을 취소한다
4. **반복 종료** 취소된 작업에서 `AsyncStream`의 다음 값 대기가 `nil`로 끝나 `for await`를 빠져나온다
{: .logic-flow data-title="AsyncStream을 구독하는 Task와 self"}

실험 6-1은 반복 앞에서 `guard`한 모델을 범위 밖으로 보낸 뒤 확인하고, 스트림을 끝낸 다음 다시 확인한다. 6-2는 값마다 `guard`한 모델이다.

<!-- RUN-ON-MAC: "== 6-1"과 "== 6-2" 블록 전체를 ```text 코드 블록 하나로 붙인다 -->

6-1의 모델은 스트림이 끝나 `Task`가 완료된 뒤에야 해제된다. 위치 정보나 소켓 메시지처럼 앱이 켜져 있는 동안 계속 오는 스트림이라면 사실상 영원히 남는다. 6-2의 모델은 범위를 벗어나는 순간 `deinit`이 불리고, `deinit`의 `cancel()`이 구독 작업까지 끝낸다. 스트림의 버퍼와 종료 규칙은 [AsyncStream 글](/swift/async-stream/)에서 따로 다뤘다.

{: .note }
이 예제의 `PriceBoard`는 `@MainActor` 클래스다. 클래스의 `deinit`은 기본적으로 메인 액터에 격리되지 않으므로, 여기서는 `Sendable`인 `Task` 프로퍼티에 `cancel()`만 부르고 UI 상태는 건드리지 않는다.

SwiftUI의 `.task` 수정자는 이 문제를 구조적으로 피한다. 화면이 사라지면 SwiftUI가 작업을 취소하므로 모델이 `Task`를 직접 저장할 필요가 없다. [task(id:)로 화면과 함께 작업 취소하기](/swiftui/task-id/)에서 확인할 수 있다.

## unowned는 약속을 어기면 멈춘다

`unowned`도 참조 개수를 올리지 않는다. `weak`와 다른 점은 옵셔널이 아니고 `nil`이 되지 않는다는 것이다. 대신 "이 참조가 가리키는 객체는 나보다 오래 산다"는 약속을 개발자가 한다.

주문과 영수증을 예로 든다. 영수증은 주문이 있어야 존재할 수 있고, 주문이 영수증을 소유한다.

```swift
final class Order {
    let number: Int
    var receipt: Receipt?
}

final class Receipt {
    unowned let order: Order          // 주문 없이 영수증만 남는 일은 없다는 약속
    var summary: String { "주문 \(order.number)의 영수증" }
}
```

약속이 지켜지는 실험 7이다. 주문을 놓으면 주문과 영수증이 차례로 해제된다.

<!-- RUN-ON-MAC: "== 7" 블록 전체를 ```text 코드 블록으로 붙인다 -->

`crash` 인자를 주면 실험 8이 약속을 깬다. 영수증을 주문 바깥에서 따로 붙잡아 둔 채 주문을 놓고, 영수증의 `summary`를 읽는다.

```swift
var order: Order? = Order(number: 7)
let receipt = Receipt(order: order!)   // 영수증을 주문 밖에서 강하게 보관한다
order = nil
print("  \(receipt.summary)")           // 이미 해제된 주문을 읽는다
```

<!-- RUN-ON-MAC: `swift run ArcLab crash`의 "== 8" 블록과 그 아래 런타임 오류 메시지(Fatal error 줄과 종료 신호)를 ```text 코드 블록으로 붙인다. 오류 메시지의 메모리 주소는 그대로 둔다 -->

기본 `unowned`는 해제된 객체를 읽으려 하면 그 자리에서 프로그램을 멈춘다. 엉뚱한 메모리를 읽고 계속 진행하는 것보다 낫지만, 사용자에게는 앱이 꺼지는 것과 같다. `unowned(unsafe)`는 이 검사마저 하지 않으므로 해제된 메모리를 그대로 읽는다. 성능 측정으로 필요가 증명된 경우가 아니면 쓰지 않는다.

| | 강한 참조 | `weak` | `unowned` |
| --- | --- | --- | --- |
| 참조 개수 | 올린다 | 올리지 않는다 | 올리지 않는다 |
| 타입 | 그대로 | 항상 옵셔널 | 옵셔널이 아니어도 된다 |
| 대상이 해제되면 | 해제되지 않는다 | 자동으로 `nil` | 읽는 순간 프로그램이 멈춘다 |
| 맞는 관계 | 소유 | 가리키기만 하고 대상이 먼저 사라질 수 있음 | 대상이 반드시 나보다 오래 삶 |
| 예 | 폴더 → 파일, 화면 → 모델 | 파일 → 폴더, `delegate`, 콜백의 `self` | 영수증 → 주문, 소유자의 `lazy` 클로저 속 `self` |
{: .compare}

`[unowned self]`가 안전한 대표적인 자리는 `self`가 소유하고 `self`보다 먼저 사라지는 클로저, 예를 들어 `self`의 `lazy var` 안의 클로저다. 네트워크 콜백처럼 **다른 곳**이 갖고 있다가 나중에 부르는 클로저에는 쓰지 않는다. 화면을 닫은 뒤에 응답이 오면 그대로 멈춘다. 확신이 없으면 `weak`를 쓴다. `weak`가 틀리면 아무 일도 안 일어나고, `unowned`가 틀리면 앱이 꺼진다.

## 최적화 빌드에서는 마지막 사용까지만 보장된다

위 실험은 지역 변수가 범위 끝까지 객체를 붙잡는다고 보고 출력을 읽었다. 언어가 보장하는 것은 이보다 약하다. 객체는 **마지막으로 사용된 지점**까지만 살아 있으면 되고, 최적화 빌드는 그 뒤 어디서든 해제할 수 있다. WWDC21의 "ARC in Swift: Basics and beyond"가 이 차이로 생기는 버그를 다룬다.

같은 실험을 최적화 빌드로 돌린 결과다.

<!-- RUN-ON-MAC: `swift run -c release ArcLab` 전체 출력을 debug 출력(`swift run ArcLab`)과 `diff`로 비교해, 차이가 없으면 "debug 빌드와 출력이 같았다." 한 줄을, 차이가 있으면 다른 줄만 ```diff 블록으로 붙인다 -->

결과와 상관없이 **`weak` 참조로만 객체에 닿는 코드**는 이 차이에 기대면 안 된다. 강한 참조를 가진 변수가 더 이상 쓰이지 않으면, 그 객체를 `weak`로 읽는 순간에 이미 `nil`일 수 있다. 객체가 특정 지점까지 살아 있어야 한다면 `withExtendedLifetime`으로 범위를 명시한다.

```swift
let account = Account()
let observer = Observer(target: account)   // observer는 account를 weak로 가리킨다
withExtendedLifetime(account) {
    observer.check()                        // 이 블록이 끝날 때까지 account는 산다
}
```

## 순환을 찾는 방법

실행 중인 앱에서 순환을 찾을 때는 세 가지를 차례로 쓴다.

1. **deinit 로그** 의심 가는 모델과 화면의 `deinit`에 로그를 넣고 화면을 열고 닫는다. 로그가 안 찍히면 누군가 붙잡고 있다
2. **Xcode 메모리 그래프** 디버그 영역의 Debug Memory Graph 버튼을 누르면 앱이 멈추고 객체 사이의 참조가 화살표로 그려진다. 남아 있으면 안 되는 인스턴스를 골라 누가 가리키는지 따라간다
3. **테스트로 고정** 찾은 순환은 해제를 확인하는 테스트로 남겨 다시 생기지 않게 한다
{: .steps}

예제에서 쓴 탐침을 그대로 테스트에 옮기면 된다.

```swift
func testDownloaderIsReleased() {
    weak var probe: Downloader?
    do {
        let downloader = Downloader("테스트")
        downloader.prepareWeak()
        downloader.finish()
        probe = downloader
    }
    XCTAssertNil(probe, "Downloader가 해제되지 않았다")
}
```

`do` 블록이 끝나면 지역 변수 `downloader`가 사라진다. 다른 곳이 붙잡고 있지 않다면 탐침은 `nil`이다. 이 테스트는 `prepareWeak()`를 `prepareStrong()`으로 바꾸면 실패해야 한다. 고친 코드가 통과하는 것만 보지 말고, 고치기 전 코드로 실패하는지도 한 번 확인한다.

## 흔한 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| 모든 클로저에 습관적으로 `[weak self]`를 붙인다 | 순환이 아닌 곳까지 옵셔널 처리가 퍼져 "조용히 아무것도 안 함" 경로가 늘어난다 | 클로저를 누가 갖고 있는지 먼저 본다. `self`가 소유하거나 끝나지 않는 클로저에만 붙인다 |
| `[weak self]`를 붙이고 반복문 앞에서 `guard let self` | 끝나지 않는 반복 동안 강한 참조가 유지돼 붙이지 않은 것과 같다 | 값 하나를 처리하는 범위 안에서 꺼내고, `deinit`에서 `Task`를 취소한다 |
| 네트워크 콜백에 `[unowned self]` | 화면이 먼저 닫히면 응답이 올 때 앱이 멈춘다 | 다른 곳이 갖는 클로저에는 `weak`를 쓴다 |
| `delegate`를 강한 참조로 선언 | 화면과 위임 객체가 서로를 붙잡는다 | `weak var delegate`, 프로토콜은 `AnyObject` 상속 |
| 반복 타이머·블록 알림 관찰을 정리하지 않는다 | 실행 루프와 알림 센터가 블록을 계속 갖고 있다 | `[weak self]`로 해제되게 하고 `deinit`에서 `invalidate()`·관찰 해제 |
| `deinit` 로그가 없으니 누수도 없다고 판단 | `deinit`이 아예 불리지 않는 것이 누수의 증상이다 | 로그가 "찍히는지"를 확인하고, 메모리 그래프로 남은 인스턴스를 찾는다 |
{: .compare}

## 정리

- ARC는 마지막 강한 참조가 사라지는 순간 인스턴스를 해제한다. `deinit` 본문이 먼저 실행되고 저장 프로퍼티는 그 뒤에 놓인다.
- 순환은 서로를 강하게 잡는 두 객체, 또는 `self`가 소유한 클로저가 `self`를 강하게 잡을 때 생긴다. 소유하지 않는 쪽을 `weak`로 바꿔 끊는다.
- 클로저를 바깥이 갖고 있으면 순환이 아니라 수명 연장이다. 반복 타이머와 알림 관찰처럼 바깥이 놓지 않는 경우에만 누수가 된다.
- 캡처 목록은 클로저를 만드는 순간에 평가된다. `[weak self]`의 `guard let self`는 끝나지 않는 반복문 앞에 두지 않는다.
- `unowned`는 대상이 반드시 더 오래 산다는 약속이고, 어기면 앱이 멈춘다. 확신이 없으면 `weak`를 쓴다.
{: .summary}

## 참고

- [The Swift Programming Language: Automatic Reference Counting](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/automaticreferencecounting/)
- [The Swift Programming Language: Deinitialization](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/deinitialization/)
- [WWDC21: ARC in Swift: Basics and beyond](https://developer.apple.com/videos/play/wwdc2021/10216/)
- [Swift Evolution SE-0365: guard let self 이후 암시적 self 허용](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0365-implicit-self-weak-capture.md)
- [Apple: Gathering information about memory use](https://developer.apple.com/documentation/xcode/gathering-information-about-memory-use)
