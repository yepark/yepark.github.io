---
title: "Sendable과 Swift 6 동시성 검사"
parent: Concurrency
grand_parent: Swift
nav_order: 7
permalink: /swift/concurrency/sendable-swift-6/
last_modified_at: 2026-12-15
seo:
  type: BlogPosting
date: 2026-11-16
description: "Swift 6에서 자주 나오는 동시성 오류 세 가지를 실제 컴파일 문구와 함께 고치고, Sendable과 언어 모드의 차이를 설명합니다."
first_written: 2026-11-16
last_modified_date: 2026-12-15
tags: [Swift, Concurrency, Sendable, Swift-6]
---

# Sendable과 Swift 6 동시성 검사
{: .no_toc }

{% include article-toc.md %}

actor가 자기 상태를 안전하게 보호해도, actor나 Task 사이로 안전하지 않은 참조를 넘기면 다시 데이터 경쟁이 생길 수 있다. `Sendable`은 값이 하나의 동시성 격리 영역에서 다른 영역으로 안전하게 전달될 수 있음을 나타내는 프로토콜이다.

Swift 6 언어 모드는 이 경계를 엄격하게 검사해, 잠재적인 데이터 경쟁을 컴파일 오류로 다룬다.

이 글의 경고와 오류는 macOS 27.2.1, Xcode 27.2의 Swift 6.4.2로 2026년 12월 15일에 컴파일한 결과다. 오류 문구는 컴파일러 버전에 따라 달라질 수 있다.

## 안전하게 넘긴다는 말의 의미

값을 다른 작업에 넘겼는데 원래 작업도 같은 내부 데이터를 바꿀 수 있다면 동시 접근 문제가 생길 수 있다. `Sendable`은 이런 경계를 넘어 전달해도 안전하도록 설계된 타입이라는 약속이다.

구조체라고 내부가 자동으로 전부 안전한 것은 아니다. 구조체가 변경 가능한 클래스 참조를 보관하면 그 참조도 함께 검토해야 한다. 컴파일 오류를 만나면 먼저 어떤 값이 어느 격리 영역에서 어디로 넘어가는지 찾아보자.

## 값 타입과 Sendable

저장 프로퍼티가 모두 `Sendable`인 구조체와 열거형은 안전하게 전달할 수 있다.

```swift
struct User: Sendable {
    let id: UUID
    let name: String
}

enum LoadingState: Sendable {
    case idle
    case loading
    case loaded(User)
}
```

`UUID`, `String`과 위의 `User`가 Sendable이므로 `LoadingState`도 Sendable 조건을 만족한다. 값 타입은 전달할 때 독립된 값처럼 다루기 쉬워 동시성 경계에서 좋은 기본 선택이다.

```swift
struct UnsafeContainer: Sendable {
    var object: NSMutableString // Sendable이 아닌 변경 가능한 참조
}
```

반면 변경 가능한 참조를 저장하면 컴파일러가 경고하거나 Swift 6 언어 모드에서 오류를 낸다. 선언에 `Sendable`만 붙인다고 내부 참조가 안전해지는 것은 아니다.

## 변경 가능한 클래스가 위험한 이유

클래스 인스턴스를 두 Task에 넘기면 두 곳이 같은 객체를 가리킨다.

```swift
final class Session {
    var token: String = ""
}
```

두 Task가 `token`을 동시에 변경할 수 있으므로 이 클래스는 그대로 Sendable일 수 없다.

동시에 바꾸면 실제로 값이 틀어진다. 자식 Task 8개가 같은 숫자를 10만 번씩 올리면 80만이 되어야 한다. 보호하지 않은 클래스, 락으로 감싼 클래스, actor를 나란히 세 번 돌렸다.

```text
1번째: 보호 없음 565290, 락 800000, actor 800000
2번째: 보호 없음 538943, 락 800000, actor 800000
3번째: 보호 없음 491127, 락 800000, actor 800000
```

보호하지 않은 쪽은 더한 값이 사라졌고, 돌릴 때마다 결과도 달랐다. `value += 1`은 읽기, 더하기, 쓰기로 나뉜다. 두 Task가 같은 값을 읽고 각각 1을 더해 쓰면 한 번은 없던 일이 된다.

코드는 [race.swift](/assets/examples/swift/sendable-checks/race.swift)에 있다.

해결 방향은 상태의 성격에 따라 다르다.

- **전달용 데이터** 불변 `struct`로 바꾼다.
- **공유 가변 상태** `actor`가 소유하게 한다.
- **UI 상태** `@MainActor`에 격리한다.
- **불변 클래스** 클래스가 꼭 필요하고 완전히 불변이라면 `final` 클래스와 `let` 프로퍼티로 모델링한다.
- **lock 기반 구현** lock 기반 구현이 필요하다면 모든 접근을 실제로 동기화한다.
{: .card-grid}

actor 타입은 자체 격리로 가변 상태를 보호하므로 암시적으로 Sendable이다.

```swift
actor TokenStore {
    private var token = ""

    func update(_ newValue: String) {
        token = newValue
    }

    func current() -> String {
        token
    }
}
```

## @Sendable 클로저

Task처럼 동시에 실행될 수 있는 곳에 전달되는 클로저에는 `@Sendable` 제약이 붙을 수 있다.

```swift
func perform(
    operation: @escaping @Sendable () async -> Void
) -> Task<Void, Never> {
    Task {
        await operation()
    }
}
```

`@Sendable` 클로저는 캡처한 값도 안전해야 한다. 변경 가능한 지역 변수나 Sendable이 아닌 클래스 인스턴스를 여러 Task가 공유하도록 캡처하면 컴파일러가 문제를 지적한다. 실제 문구는 아래 [오류 2](#오류-2-task-안에서-바깥-변수를-바꿀-때)에 있다.

## @unchecked Sendable은 마지막 수단

컴파일러가 내부 동기화 구현을 확인할 수 없을 때 `@unchecked Sendable`로 개발자가 안전성을 직접 보증할 수 있다.

```swift
final class LockedCache: @unchecked Sendable {
    // 모든 읽기와 쓰기가 동일한 lock으로 보호된 구현이어야 한다.
}
```

이 선언을 붙이면 컴파일러는 안을 확인하지 않는다. 앞에서 값이 틀어진 "보호 없음" 클래스도 `@unchecked Sendable`을 붙여 Swift 6 모드를 오류 없이 통과한 코드다.

누락된 lock이나 외부로 새어 나간 변경 가능한 참조가 있으면 컴파일은 성공해도 데이터 경쟁은 남는다. 검증된 lock 기반 구현처럼 명확한 불변식이 있을 때만 제한적으로 사용하고, 주석과 테스트로 근거를 남긴다.

## Swift 컴파일러 버전과 언어 모드는 다르다

Swift 6 컴파일러를 사용한다고 모든 타깃이 자동으로 Swift 6 언어 모드가 되는 것은 아니다. 프로젝트는 타깃별로 Swift 언어 모드를 선택할 수 있다.

- **Swift 5 언어 모드**: 엄격한 동시성 검사를 단계적으로 경고로 확인할 수 있다.
- **Swift 6 언어 모드**: 완전한 데이터 경쟁 안전성 검사가 기본이며 위반이 오류가 된다.

따라서 큰 프로젝트는 한 번에 모든 코드를 바꾸기보다 타깃별로 옮길 수 있다.

같은 코드를 세 가지 설정으로 컴파일하면 차이가 보인다. 숫자는 나온 경고와 오류의 개수다.

| 코드 | Swift 5 / 5 + complete | Swift 6 |
| --- | --- | --- |
| 전역 변수 | 없음 / 경고 2 | 오류 2 |
| 바깥 변수 변경 | 없음 / 경고 1 | 오류 1 |
| 넘긴 뒤 다시 사용 | 없음 / 경고 1 | 오류 1 |
| `Sendable` 구조체에 가변 참조 | 경고 1 / 경고 1 | 오류 1 |
{: .compare}

앞의 세 가지는 Swift 5 모드의 기본 설정에서 아무 말도 나오지 않는다. 그래서 Swift 6으로 바꾸는 순간 처음 보는 오류가 쏟아진다.

## Swift 6에서 자주 만나는 오류 세 가지

아래 문구는 Swift 6 모드의 출력이다. 화면에 맞춰 줄을 나누고, 설명에 필요한 `error`와 `note`만 옮겼다.

### 오류 1. 전역 변수와 싱글턴

```swift
final class Counter {
    static let shared = Counter()
    static var launchCount = 0
    var value = 0
}
```

```text
global.swift:2:16: error: static property 'shared' is not concurrency-safe
because non-'Sendable' type 'Counter' may have shared mutable state
[#MutableGlobalVariable]

global.swift:3:16: error: static property 'launchCount' is not concurrency-safe
because it is nonisolated global shared mutable state
[#MutableGlobalVariable]
```

두 줄의 까닭이 다르다. `launchCount`는 `var`라서 누구나 바꿀 수 있다. `shared`는 `let`이지만, 가리키는 객체 안의 `value`를 누구나 바꿀 수 있다.

화면에서 쓰는 상태라면 클래스에 `@MainActor`를 붙인다.

```swift
@MainActor
final class Counter {
    static let shared = Counter()
    static var launchCount = 0
    var value = 0
}
```

이제 세 설정 모두 경고 없이 컴파일된다. 대신 메인 actor 밖에서 `Counter`를 쓸 때는 `await`가 필요하다. 화면과 상관없이 여러 작업이 함께 쓰는 상태라면 `actor`로 바꾸고, 바뀌지 않는 값이라면 `let`으로 둔다.

컴파일러는 `nonisolated(unsafe)`로 검사를 끄는 방법도 함께 알려 준다. 오류는 사라지지만 보호가 생기는 것은 아니다.

### 오류 2. Task 안에서 바깥 변수를 바꿀 때

```swift
func countJobs() async -> Int {
    var total = 0
    await withTaskGroup(of: Void.self) { group in
        for _ in 0..<10 {
            group.addTask {
                total += 1
            }
        }
    }
    return total
}
```

```text
capture.swift:5:19: error: passing closure as a 'sending' parameter risks
causing data races between code in the current isolation context and
concurrent execution of the closure
[#RegionIsolation::SendingClosureRisksDataRace]

note: closure captures reference to mutable var 'total' which remains
modifiable by code in the current isolation context
```

첫 문장은 어렵지만 원인은 아래 `note`에 있다. 자식 Task 열 개가 바깥의 `total`을 함께 바꾸려 한다는 뜻이다.

자식은 결과만 돌려주고, 더하는 일은 부모가 맡으면 된다.

```swift
func countJobs() async -> Int {
    await withTaskGroup(of: Int.self, returning: Int.self) { group in
        for _ in 0..<10 {
            group.addTask { 1 }
        }
        var total = 0
        for await count in group {
            total += count
        }
        return total
    }
}
```

`total`을 바꾸는 곳이 한 군데뿐이라 락도 actor도 필요 없다.

### 오류 3. 넘긴 객체를 다시 쓸 때

```swift
final class Session {
    var token = ""
}

actor Uploader {
    func send(_ session: Session) {
        print(session.token)
    }
}

func login(uploader: Uploader) async {
    let session = Session()
    session.token = "A"
    await uploader.send(session)
    session.token = "B"
}
```

```text
passing.swift:14:20: error: sending 'session' risks causing data races
[#RegionIsolation::SendingRisksDataRace]

note: sending 'session' to actor-isolated instance method 'send' risks causing
data races between actor-isolated and local nonisolated uses

note: access can happen concurrently
```

오류는 14번째 줄에 표시되지만, 마지막 `note`는 15번째 줄을 가리킨다. 문제를 만드는 것은 그 줄의 `session.token = "B"`다. `Uploader`가 `session`을 보관하고 있을 수 있는데 이쪽에서 또 바꾸기 때문이다.

15번째 줄을 지우면 `Session`이 `Sendable`이 아니어도 컴파일된다. 컴파일러는 넘긴 뒤에 다시 쓰는지까지 따져 본다. 그러니 이 오류를 보고 곧바로 `@unchecked Sendable`을 붙일 필요는 없다.

1. **준비** `session.token = "A"`로 값을 넣는다
2. **전달** `await uploader.send(session)`으로 actor에 넘긴다. `Uploader`가 `session`을 보관하고 있을 수 있다
3. **넘긴 뒤 다시 쓰나?**
   - 예: `session.token = "B"` 때문에 Swift 6 모드에서 `sending 'session' risks causing data races` 오류가 난다
   - 아니오: `Session`이 `Sendable`이 아니어도 컴파일된다
4. **고치기** 넘긴 뒤 쓰는 코드를 옮기거나 지우고, 양쪽에서 써야 하면 `struct`, 함께 바꿔야 하면 `actor`로 만든다
{: .logic-flow data-title="넘긴 객체를 다시 쓸 때 컴파일러가 따지는 흐름"}

1. 넘긴 뒤에 쓰는 코드를 앞으로 옮기거나 지운다.
2. 양쪽에서 계속 써야 하면 `struct`로 바꿔 값을 복사한다.
3. 같은 상태를 함께 바꿔야 하면 `actor`로 만든다.

### 직접 비교하기

[check.sh](/assets/examples/swift/sendable-checks/check.sh)는 파일 하나를 세 설정으로 차례로 컴파일한다. 문제 코드는 [global.swift](/assets/examples/swift/sendable-checks/global.swift), [capture.swift](/assets/examples/swift/sendable-checks/capture.swift), [passing.swift](/assets/examples/swift/sendable-checks/passing.swift)이고, 고친 코드는 이름 뒤에 `_fixed`가 붙는다([global_fixed.swift](/assets/examples/swift/sendable-checks/global_fixed.swift), [capture_fixed.swift](/assets/examples/swift/sendable-checks/capture_fixed.swift), [passing_fixed.swift](/assets/examples/swift/sendable-checks/passing_fixed.swift)). 표의 마지막 줄은 [container.swift](/assets/examples/swift/sendable-checks/container.swift)다.

```bash
sh check.sh capture.swift
```

명령줄에서 확인할 때 `swiftc -typecheck`만 쓰면 안 된다. 오류 2와 3은 `-typecheck`에서 Swift 6 모드로도 나오지 않았고, `-c`로 실제 컴파일했을 때 나왔다.

## 현실적인 마이그레이션 순서

### 1. 경고를 먼저 켠다

Swift 5 언어 모드에서 Strict Concurrency Checking을 `Complete`로 설정해 잠재 문제를 확인한다. 명령줄에서는 상황에 따라 다음 옵션을 사용할 수 있다.

```text
-strict-concurrency=complete
```

### 2. 소유권과 격리를 정한다

경고를 무조건 억제하기 전에 “이 상태는 누가 소유해야 하는가?”를 먼저 결정한다.

| 문제 | 우선 고려할 해결책 |
| --- | --- |
| 전역으로 변경되는 UI 상태 | `@MainActor` |
| 여러 작업이 공유하는 캐시·세션 | `actor` |
| 작업 사이로 전달하는 데이터 | 불변 `Sendable` 값 타입 |
| 병렬 클로저가 지역 변수를 변경 | 결과를 반환해 부모가 집계 |
| 기존 콜백 API의 격리가 불명확 | API 경계에 격리 선언 또는 continuation 적용 |

### 3. 라이브러리 경계를 확인한다

아직 동시성 주석이 충분하지 않은 모듈은 `@preconcurrency import`가 마이그레이션에 도움을 줄 수 있다. 이것도 영구적인 해결보다는 외부 라이브러리가 적절한 Sendable·격리 정보를 제공할 때까지 쓰는 호환 장치에 가깝다.

### 4. 타깃 단위로 Swift 6 모드를 켠다

경고를 해결한 타깃부터 Swift 6 언어 모드로 전환하고 테스트한다. 컴파일 성공뿐 아니라 취소, actor 재진입, UI 갱신 순서 같은 런타임 동작도 함께 확인한다.

## Swift 6.2에서 달라진 선택지

Swift 6.2는 프로젝트가 원할 때 **기본 MainActor 격리**를 선택할 수 있게 했다. 이 설정을 켜면 명시적인 격리 선언이 없는 코드가 기본적으로 MainActor에 격리되고, 동시 실행기에서 실행해야 하는 async 함수는 `@concurrent`로 의도를 표시할 수 있다.

중요한 점은 다음과 같다.

- 기존 프로젝트의 동작이 컴파일러 업데이트만으로 자동 변경되지는 않는다.
- 기본 MainActor 격리는 프로젝트·타깃 설정으로 선택한다.
- 라이브러리와 서버 코드는 UI 앱과 다른 기본값이 더 적합할 수 있다.
- 오류 1의 문제 코드에 `-default-isolation MainActor`를 주면 소스를 고치지 않아도 Swift 6 모드에서 오류 없이 컴파일됐다.
- `@concurrent`는 CPU 작업을 어디서 실행할지 명시하는 도구이지, 모든 async 함수에 붙이는 장식이 아니다.

마이그레이션 문서는 사용하는 Xcode와 Swift 버전에 맞춰 확인해야 한다.

## 전체 흐름 다시 보기

Swift Concurrency의 도구들은 서로 다른 문제를 해결한다.

| 도구 | 해결하는 문제 |
| --- | --- |
| `async` / `await` | 중단될 수 있는 비동기 흐름 표현 |
| `Task`, `async let`, TaskGroup | 비동기 작업의 생명주기와 구조 |
| actor, `@MainActor` | 공유 가변 상태의 격리 |
| `Sendable`, `@Sendable` | 격리 영역 사이로 전달되는 값의 안전성 |
| Swift 6 검사 | 위 규칙을 컴파일 단계에서 강제 |

한 기능을 전부 actor로 바꾸거나 모든 함수에 `@MainActor`를 붙이는 것이 목표는 아니다. 값의 소유자, 실행 경계, 취소 범위를 코드에 정확히 표현하면 컴파일러가 그 설계를 검증해 준다.

## 주요 API

| API | 역할 |
| --- | --- |
| `Sendable` | 격리 영역 사이로 안전하게 넘길 수 있는 타입 |
| `@Sendable` | 동시에 실행돼도 안전한 클로저 |
| `@unchecked Sendable` | 컴파일러 검사 대신 개발자가 안전을 보장 |
| `sending` | 값을 넘긴 뒤 보내는 쪽에서 더 쓰지 않음을 표시 |
| `nonisolated(unsafe)` | 전역·정적 변수의 격리 검사를 끈다 |
| `Mutex` | `Synchronization` 모듈. 락으로 보호하는 상태 |
| Swift 6 언어 모드 | 데이터 경쟁 가능성을 컴파일 오류로 검사 |

## 정리

- `Sendable`은 격리 영역 사이로 안전하게 전달할 수 있는 값을 나타낸다.
- 변경 가능한 참조는 값 타입, actor, 전역 actor 또는 실제 동기화로 다시 설계한다.
- `@Sendable` 클로저가 캡처하는 값도 동시성에 안전해야 한다.
- `Sendable`이 아닌 객체도 넘긴 뒤에 다시 쓰지 않으면 컴파일된다.
- `@unchecked Sendable`은 안전성을 개발자가 실제로 보장할 때만 사용한다.
- Swift 6 컴파일러와 Swift 6 언어 모드는 별개이며 타깃별로 단계적으로 전환할 수 있다.
- Swift 6.2의 기본 MainActor 격리는 선택 사항이고, 기존 프로젝트에 자동 적용되지 않는다.
{: .summary}

## 참고

- [Swift 6 Migration Guide](https://www.swift.org/migration/documentation/migrationguide/)
- [Swift Evolution SE-0302: Sendable and @Sendable closures](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0302-concurrent-value-and-concurrent-closures.md)
- [Swift Evolution SE-0414: Region based isolation](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0414-region-based-isolation.md)
- [Swift 컴파일러 문서: MutableGlobalVariable](https://docs.swift.org/compiler/documentation/diagnostics/mutable-global-variable)
- [Swift 컴파일러 문서: SendingRisksDataRace](https://docs.swift.org/compiler/documentation/diagnostics/sending-risks-data-race)
- [Swift 6.2 Released](https://www.swift.org/blog/swift-6.2-released/)
- [Swift Evolution SE-0466: Control default actor isolation inference](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0466-control-default-actor-isolation.md)
