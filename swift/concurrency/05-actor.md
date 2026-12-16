---
title: "Actor 격리와 재진입"
parent: Concurrency
grand_parent: Swift
nav_order: 5
permalink: /swift/concurrency/actor/
last_modified_at: 2026-12-15
seo:
  type: BlogPosting
date: 2026-11-16
description: "Actor의 상태 격리와 await 경계에서의 재진입, 불변식 보존 및 트랜잭션 설계 문제를 설명합니다."
first_written: 2026-11-16
last_modified_date: 2026-12-15
tags: [Swift, Concurrency, Actor, Data-Race]
---

# Actor 격리와 재진입
{: .no_toc }

{% include article-toc.md %}

서로 다른 실행 흐름이 동기화 없이 같은 메모리에 접근하고 그중 하나가 쓰기라면 **데이터 경쟁(data race)** 이다. 데이터 경쟁이 없어도 작업의 논리적 순서 때문에 결과가 잘못되는 경합 조건(race condition)은 남을 수 있다. actor는 공유하는 가변 상태를 한 격리 영역에 넣어, 그 상태를 한 번에 하나의 작업만 다루도록 만드는 참조 타입이다.

## 읽고 더하고 저장하는 사이

잔액 100에서 두 작업이 동시에 10씩 인출한다고 하자. 둘 다 100을 읽고 각각 90을 쓰면 한 번의 인출이 사라진다. 값 읽기와 쓰기의 순서가 겹친 것이 문제다.

actor는 상태에 접근하는 경계를 만든다. 외부에서 접근할 때 `await`가 필요한 이유는 그 경계에서 실행을 기다릴 수 있기 때문이다. 다만 actor 메서드가 다른 작업을 `await`하는 동안에는 다른 요청이 들어올 수 있으므로, 재개한 뒤에도 예전 조건이 유효한지 확인해야 한다.

## 일반 클래스에서 생기는 문제

아래 클래스의 `increment()`는 단순해 보이지만, 읽기와 쓰기가 하나의 원자적 동작(중간에 다른 작업이 끼어들 수 없는, 쪼개지지 않는 한 덩어리 동작)은 아니다.

```swift
final class Counter {
    private var value = 0

    func increment() {
        value += 1
    }
}
```

두 스레드가 동시에 `value`를 읽으면 둘 다 같은 값을 기준으로 1을 더할 수 있다. 호출 횟수와 최종 값이 달라지는 이유다. 직접 lock을 정확하게 걸 수도 있지만, 상태가 커질수록 보호 범위를 빠뜨리기 쉽다.

## actor로 상태 격리하기

`class`를 `actor`로 바꾸면 저장 프로퍼티와 메서드가 actor에 격리된다. 격리(isolation)는 "이 상태는 이 actor 안에서 실행되는 코드만 직접 만질 수 있다"는 규칙이다. 바깥 코드는 actor에게 요청을 보내고 차례를 기다려야 한다.

```swift
actor Counter {
    private var value = 0

    func increment() {
        value += 1
    }

    func currentValue() -> Int {
        value
    }
}
```

actor 바깥에서 격리된 메서드를 부를 때는 `await`가 필요하다.

```swift
let counter = Counter()

await counter.increment()
let value = await counter.currentValue()
```

호출한 Task는 actor에 접근할 차례가 올 때까지 중단될 수 있다. actor 내부에서 자기 상태를 다루는 동기 메서드는 `await` 없이 접근한다.

> actor는 전용 스레드가 아니다. Swift 런타임이 actor의 격리된 상태에 대한 접근을 직렬화하는 모델이다.

## actor 안의 await는 경계다

actor는 한 시점에 격리된 코드 하나만 실행하지만, 메서드가 `await`에서 중단되면 다른 작업이 actor에 들어올 수 있다. 이를 **재진입(reentrancy)** 이라고 한다.

```swift
actor ImageCache {
    private var images: [URL: Data] = [:]

    func image(for url: URL) async throws -> Data {
        if let cached = images[url] {
            return cached
        }

        let (downloaded, _) = try await URLSession.shared.data(from: url)

        // 기다리는 동안 다른 Task가 같은 이미지를 저장했을 수 있다.
        if let cached = images[url] {
            return cached
        }

        images[url] = downloaded
        return downloaded
    }
}
```

첫 번째 캐시 확인과 다운로드 완료 사이에는 시간이 흐른다. 그동안 actor의 상태가 바뀔 수 있으므로, `await` 뒤에서 이전 가정이 여전히 맞는지 다시 확인해야 한다.

위 코드에 같은 URL을 요청하는 A와 B가 들어오는 상황을 순서대로 보자.

| 시점 | 실행하는 요청 | 캐시 상태와 행동 |
| --- | --- | --- |
| 1 | A | 캐시가 비어 있어 다운로드를 시작하고 중단됨 |
| 2 | B | A가 기다리는 동안 들어옴. 아직 캐시가 비어 있어 별도 다운로드 시작 |
| 3 | A | 먼저 완료돼 데이터를 저장 |
| 4 | B | 재개 후 다시 확인한 캐시에서 A가 저장한 값을 반환 |
{: .compare}

두 요청이 사전의 같은 메모리를 동시에 수정하지는 않는다. 하지만 다운로드는 두 번 발생했다. **데이터 경쟁이 없는 것과 중복 작업이 없는 것은 다르다.**

이 사례처럼 `await` 앞뒤를 하나의 끊기지 않는 작업으로 가정하지 말고, 중간에 다른 요청이 실행되는 시간표를 그려 보면 재진입 문제를 찾기 쉽다. 코드를 쓸 때는 다음 세 가지를 지킨다.

1. `await` 전에 필요한 값을 지역 상수로 복사한다.
2. `await`를 격리 상태 변경의 중간에 두지 않는다.
3. `await` 뒤에는 공유 상태를 다시 읽고 조건을 검증한다.
{: .steps}

## 다운로드를 한 번으로 합치기

실제로 두 번 부르는지 세어 보자. 진짜 서버 대신 0.2초 뒤에 응답하고 호출 횟수를 세는 가짜 서버를 두고, A와 B가 같은 주소를 동시에 요청하게 했다. Swift 6.4.2의 Swift 6 모드로 2026년 12월 15일에 실행한 결과다.

```text
[1] 끝난 데이터만 저장
  서버: 1번째 호출 (A)
  서버: 2번째 호출 (B)
  A: 받음
  B: 받음
  호출 횟수: 2
```

B가 들어왔을 때 캐시에는 아직 아무것도 없다. A가 이미 받고 있다는 사실이 어디에도 적혀 있지 않아서 B도 새로 받는다.

그러니 끝난 데이터뿐 아니라 **진행 중인 Task**도 저장한다.

```swift
actor SharedTaskCache {
    private let server: FakeServer
    private var images: [String: String] = [:]
    private var running: [String: Task<String, Error>] = [:]

    init(server: FakeServer) {
        self.server = server
    }

    func image(for url: String, name: String) async throws -> String {
        if let cached = images[url] {
            return cached
        }
        if let task = running[url] {
            return try await task.value
        }

        let task = Task { try await server.download(url, for: name) }
        running[url] = task
        defer { running[url] = nil }

        let downloaded = try await task.value
        images[url] = downloaded
        return downloaded
    }
}
```

`running`을 확인하고 새 Task를 넣을 때까지 `await`가 없다. 그 사이에는 B가 끼어들 수 없으므로 Task는 하나만 만들어진다. 뒤에 온 B는 A가 만든 Task의 결과를 함께 기다린다.

1. **끝난 데이터가 있나?**
   - 있다: `images[url]`의 값을 바로 반환한다
   - 없다: 다음 단계로
2. **진행 중인 Task가 있나?**
   - 있다: `running[url]`의 Task 결과를 함께 기다린다
   - 없다: 새 Task를 만들어 `running`에 넣는다. 확인부터 넣기까지 `await`가 없어 다른 요청이 끼어들 수 없다
3. **다운로드 기다리기** `try await task.value`로 기다린다. `defer`가 실패한 Task도 `running`에서 지운다
4. **저장** 받은 데이터를 `images[url]`에 넣고 반환한다
{: .logic-flow data-title="SharedTaskCache가 요청을 하나로 합치는 흐름"}

```text
[2] 진행 중인 Task도 저장
  서버: 1번째 호출 (A)
  B: 받음
  A: 받음
  C: 받음
  호출 횟수: 1
```

C는 다운로드가 끝난 뒤에 요청해 캐시에서 받았다. 세 번 요청했지만 서버는 한 번만 불렀다. A와 B 가운데 누가 먼저 받는지는 정해져 있지 않다.

### 실패하면 함께 실패한다

첫 번째 호출만 실패하게 만들면 이렇게 된다.

```text
[3] 첫 요청이 실패한 뒤 다시 요청
  서버: 1번째 호출 (A)
  B: 실패
  A: 실패
  서버: 2번째 호출 (C)
  C: 받음
  호출 횟수: 2
```

같은 Task를 기다리던 A와 B가 함께 실패했다. 그래도 나중에 온 C는 다시 받을 수 있었다. `defer`가 실패한 Task도 `running`에서 지우기 때문이다. 이 줄이 없으면 C도 저장된 실패를 그대로 받는다.

다만 지우는 일은 A가 깨어난 뒤에 한다. B가 실패를 받자마자 다시 요청하면 아직 남아 있는 Task에서 같은 실패를 한 번 더 받을 수 있다. 이 상황을 1,000번 만들어 보니 970번 넘게 그랬다.

### 한 명이 취소해도 다운로드는 계속된다

A와 B가 함께 기다리는 동안 A만 취소했다.

```text
[4] A를 취소
  서버: 1번째 호출 (A)
  B: 받음
  A: 받음
  호출 횟수: 1
```

B는 무사히 받았다. `Task { }`로 만든 작업은 A의 자식이 아니라서 A의 취소가 전해지지 않는다.

대신 취소한 A도 끝까지 기다렸다가 데이터를 받았다. 끝난 데이터만 저장하는 첫 번째 방식에서는 A가 바로 취소됐다.

```text
[5] A를 취소, 끝난 데이터만 저장
  서버: 1번째 호출 (A)
  A: 취소됨
```

취소한 쪽이 결과를 쓰지 않게 하려면 `images[url]`에 저장한 다음 줄에서 `try Task.checkCancellation()`을 부른다. 이렇게 고쳐 돌리면 다운로드가 끝난 뒤 A는 `취소됨`, B는 `받음`이 나온다.

이 검사는 처음 요청한 A에만 듣는다. 기다리던 B도 취소를 알아차리게 하려면 `running`의 Task를 기다린 다음에도 같은 검사를 넣는다.

```swift
if let task = running[url] {
    let downloaded = try await task.value
    try Task.checkCancellation()
    return downloaded
}
```

두 검사 모두 다운로드가 끝난 뒤에야 실행된다. 취소한 순간에 바로 멈추는 것은 아니다.

기다리는 사람이 모두 취소했을 때 다운로드까지 멈추려면 기다리는 사람 수를 따로 세어야 한다. 위 코드에는 그 기능이 없다.

전체 코드는 [main.swift](/assets/examples/swift/actor-reentrancy/main.swift)에 있다.

```bash
swiftc -swift-version 6 main.swift -o actor
./actor
```

## await 없는 작은 연산으로 묶기

한 계좌의 출금처럼 검증과 상태 변경이 하나의 규칙을 이뤄야 한다면, 두 과정을 actor의 동기 메서드 안에 묶는다.

```swift
actor BankAccount {
    enum AccountError: Error {
        case invalidAmount
        case insufficientFunds
    }

    private var balance: Int

    init(balance: Int) {
        self.balance = balance
    }

    func withdraw(_ amount: Int) throws {
        guard amount > 0 else {
            throw AccountError.invalidAmount
        }
        guard balance >= amount else {
            throw AccountError.insufficientFunds
        }

        balance -= amount
    }
}
```

검증과 차감 사이에 `await`가 없으므로 다른 작업이 그 중간 상태를 볼 수 없다. 네트워크 요청처럼 반드시 기다려야 하는 일은 actor 밖에서 먼저 끝낸 뒤, 최종 변경만 actor 메서드에 맡기는 구조가 이해하기 쉽다.

여기서 보장한 것은 한 actor 안의 출금이다. 계좌 A에서 출금한 뒤 별도의 actor인 계좌 B에 입금하는 전체 이체까지 하나의 트랜잭션이 되지는 않는다. 두 번째 단계가 실패하면 복구가 필요하다. 실제 금융 처리는 금액 범위·통화·영구 저장·중복 요청·트랜잭션 정책을 갖춘 저장 계층에서 설계해야 한다.

## nonisolated로 격리 밖에 공개하기

actor의 가변 상태와 관계없는 값은 `nonisolated`로 표시할 수 있다.

```swift
actor DownloadManager {
    nonisolated let serviceName = "Image CDN"
    private var activeDownloads = 0

    func beginDownload() {
        activeDownloads += 1
    }
}

let manager = DownloadManager()
print(manager.serviceName) // await 불필요
```

`nonisolated` 코드는 actor의 격리된 가변 상태에 접근할 수 없다. 단순히 `await`를 없애기 위한 우회 수단이 아니라, actor 상태와 독립적이라는 사실을 표현할 때만 사용한다.

## actor가 잘 맞는 경우

- 여러 Task가 함께 사용하는 캐시, 세션, 연결 상태가 있다.
- 값의 읽기와 변경에 지켜야 할 규칙이 있다.
- 상태의 소유자를 한 곳으로 모으고 싶다.

반대로 단순 데이터 전달에는 `struct`, 화면 상태에는 `@MainActor`, 아예 변경되지 않는 데이터에는 불변 `Sendable` 값이 더 자연스러울 수 있다. 모든 클래스를 actor로 바꾸는 것이 목표는 아니다.

## 주요 API

| API | 역할 |
| --- | --- |
| `actor` | 가변 상태를 격리해 한 번에 한 작업만 접근하게 하는 참조 타입 |
| `await actor.method()` | 외부에서 actor 격리 멤버 호출 |
| `nonisolated` | 격리가 필요 없는 멤버. `await` 없이 호출 |
| `isolated` 매개변수 | 함수를 특정 actor 격리 안에서 실행 |
| `@globalActor` | 여러 타입이 공유하는 전역 actor 정의 |

## 정리

- actor는 공유 가변 상태를 격리해 데이터 경쟁을 막는다.
- actor 밖에서 격리된 상태에 접근할 때는 보통 `await`가 필요하다.
- actor는 스레드가 아니라 격리와 실행 순서를 보장하는 언어 모델이다.
- actor 메서드도 `await`에서 재진입될 수 있으므로 이후의 상태를 다시 검증한다.
- 같은 요청을 하나로 합치려면 끝난 데이터와 함께 진행 중인 `Task`도 저장한다.
- 상태와 무관한 선언만 `nonisolated`로 격리 밖에 공개한다.
{: .summary}

## 다음 편

다음 편에서는 UI 상태 전체를 전역 actor인 `MainActor`에 격리하고, 화면 갱신과 백그라운드 작업의 경계를 정리한다.

→ [MainActor와 UI 상태 관리]({{ '/swift/concurrency/main-actor/' | relative_url }})

## 참고

- [The Swift Programming Language: Actors](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/#Actors)
- [Swift Evolution SE-0306: Actors](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0306-actors.md)
