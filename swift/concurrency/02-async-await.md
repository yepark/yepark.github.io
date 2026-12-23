---
title: "Swift Concurrency 실행 모델과 async/await"
parent: Concurrency
grand_parent: Swift
nav_order: 1
permalink: /swift/concurrency/async-await/
last_modified_at: 2026-12-24
seo:
  type: BlogPosting
date: 2026-11-16
description: "Swift Concurrency의 중단과 재개, Task 실행 단위, 콜백과 async/await의 차이에서 시작해 async throws, await, URLSession과 continuation을 호출 순서·오류 처리·취소 관점에서 설명합니다."
first_written: 2026-11-16
last_modified_date: 2026-12-24
tags: [Swift, Concurrency, Async-Await, Continuation]
redirect_from:
  - /swift/concurrency/why-concurrency/
---

# async/await와 비동기 함수
{: .no_toc }

{% include article-toc.md %}

`async`는 함수가 실행 중 중단될 수 있음을 선언하고, `await`는 그 함수를 호출하는 곳에 중단 가능성을 표시한다. 오류까지 발생할 수 있다면 `async throws`로 선언한다.

앱은 네트워크 응답, 파일 읽기, 데이터베이스 조회처럼 **결과가 바로 나오지 않는 일**을 자주 한다. 결과를 기다리는 동안 메인 스레드를 막으면 화면이 멈춘다. 그렇다고 모든 작업을 직접 스레드와 큐로 관리하면 실행 순서, 오류, 취소, 공유 상태를 함께 추적하기가 어려워진다.

Swift Concurrency는 이 문제를 언어 차원에서 다룬다. 핵심 도구는 `async`/`await`, Task, actor다.

{: .note }
GCD의 `sync`/`async`, Serial/Concurrent Queue가 아직 헷갈린다면 [GCD와 DispatchQueue]({{ '/swift/concurrency/gcd-queue-basics/' | relative_url }})부터 읽는 것을 권한다.

## 먼저 떠올릴 상황


새로고침 버튼을 눌렀을 때 서버 응답이 늦어도 스크롤은 계속 움직여야 한다. ‘요청 결과를 기다리는 일’과 ‘화면 이벤트를 처리하는 일’을 함께 진행할 수 있어야 하기 때문이다.

본문의 `Profile`, `requestProfile`, `show`는 앱마다 달라지는 데이터와 동작을 표현한 예시 이름이다. 그대로 복사해 실행할 완성 앱은 아니다. 먼저 호출 순서를 이해하고 다음 편의 구체적인 네트워크 예제로 연결하자.

## 동기 코드가 화면을 멈추는 이유


동기 함수는 결과가 나올 때까지 호출한 쪽을 붙잡는다.

```swift
func loadProfileSynchronously() -> Profile {
    // 네트워크가 끝날 때까지 현재 스레드를 점유한다고 가정
    requestProfile()
}

let profile = loadProfileSynchronously()
show(profile)
```

이 코드가 메인 스레드에서 실행되고 네트워크에 2초가 걸리면, 그동안 터치 처리와 화면 그리기도 멈춘다. 오래 걸리는 작업은 **기다리는 동안 실행 자원을 양보**할 수 있어야 한다.

## 콜백으로 해결했을 때의 문제


오래된 비동기 API는 완료 클로저로 결과를 돌려주는 경우가 많다.

```swift
func loadProfile(
    completion: @escaping (Result<Profile, Error>) -> Void
) {
    requestProfile { result in
        completion(result)
    }
}

loadProfile { result in
    switch result {
    case .success(let profile):
        loadPosts(userID: profile.id) { postsResult in
            switch postsResult {
            case .success(let posts):
                show(profile: profile, posts: posts)
            case .failure(let error):
                show(error)
            }
        }
    case .failure(let error):
        show(error)
    }
}
```

콜백 자체가 잘못된 것은 아니다. 하지만 작업이 이어질수록 코드가 안쪽으로 깊어지고, 각 단계의 오류 처리와 취소를 직접 연결해야 한다. 함수가 종료된 뒤 클로저가 실행되므로 값의 수명과 캡처도 따로 생각해야 한다.

## async/await로 같은 흐름 표현하기


비동기 함수에는 `async`, 호출 지점에는 `await`를 표시한다.

```swift
func loadProfile() async throws -> Profile {
    try await requestProfile()
}

func loadScreen() async {
    do {
        let profile = try await loadProfile()
        let posts = try await loadPosts(userID: profile.id)
        show(profile: profile, posts: posts)
    } catch {
        show(error)
    }
}
```

코드가 위에서 아래로 읽히고, 반환값과 `throw`를 동기 함수처럼 사용할 수 있다. `await`에서 함수는 잠시 멈출 수 있지만 **스레드를 붙잡고 기다리지는 않는다.** 기다리는 일이 끝나면 런타임이 Task를 다시 실행한다.

`loadScreen()`이 위에서 아래로 진행하는 순서는 이렇다.

1. **프로필 요청** `try await loadProfile()`에서 함수가 중단될 수 있다. 스레드를 붙잡고 기다리지는 않는다
2. **프로필을 받았나?**
   - 실패: `throw`된 오류가 `catch`로 가서 `show(error)`를 호출한다
   - 성공: 런타임이 Task를 다시 실행해 다음 줄로 간다
3. **게시글 요청** `try await loadPosts(userID: profile.id)`도 같은 방식으로 중단되고 이어진다
4. **게시글을 받았나?**
   - 실패: `catch`에서 `show(error)`
   - 성공: 다음 단계로
5. **표시** `show(profile: profile, posts: posts)`
{: .logic-flow data-title="loadScreen이 await마다 이어지는 흐름"}

{: .tip }
`await`는 “여기서 스레드를 멈춘다”가 아니라 “이 함수가 여기서 중단되고 나중에 이어질 수 있다”는 표시다.

## 비동기와 동시성, 병렬성 구분하기


세 용어는 비슷하지만 초점이 다르다.

| 용어 | 뜻 | 예 |
| --- | --- | --- |
| 비동기 | 결과를 기다리는 동안 다른 일을 할 수 있음 | 네트워크 응답 기다리기 |
| 동시성 | 여러 작업의 진행 시간을 겹쳐 관리함 | 사진 여러 장 내려받기 |
| 병렬성 | 여러 코어가 같은 순간에 실제 계산함 | 큰 이미지 여러 장 처리하기 |
{: .compare}

`async` 함수를 두 번 순서대로 `await`하면 여전히 순차 실행이다.

```swift
let profile = try await loadProfile()
let settings = try await loadSettings()
```

두 번째 작업은 첫 번째가 끝난 뒤 시작한다. 서로 의존하지 않는 작업을 함께 시작하려면 `async let`이나 TaskGroup이 필요하다. 4편에서 다룬다.

## Task가 실제 실행 단위다


모든 비동기 함수는 어떤 Task 안에서 실행된다. 함수가 다른 `async` 함수를 호출해도 자동으로 새 Task가 생기지는 않는다. 호출자와 피호출자는 같은 Task의 흐름을 이어 간다.

```swift
Task {
    await loadScreen()
}
```

동기 코드에서 비동기 세계로 들어갈 때 `Task`를 만들 수 있다. Task는 우선순위, 취소 상태, task-local 값(그 Task와 자식 Task 안에서만 보이는 값. 요청 ID 같은 로그 정보를 넘길 때 쓴다) 같은 실행 문맥도 가진다.

## Swift Concurrency가 해결하려는 것


- 중첩 콜백을 순차 코드처럼 읽게 한다.
- 부모와 자식 작업의 관계를 만들어 완료와 취소를 추적한다.
- actor로 공유 가변 상태를 격리한다.
- `Sendable` 검사로 격리 영역 사이의 위험한 값 전달을 막는다.
- Swift 6 언어 모드에서는 잠재적인 데이터 경쟁을 컴파일 오류로 찾는다.

{: .warning }
Swift Concurrency를 사용한다고 모든 코드가 자동으로 빠르거나 안전해지는 것은 아니다. `await` 사이에서 상태가 바뀔 수 있고, 취소는 협력적으로 동작하며, 잘못 만든 무제한 Task는 자원을 과하게 쓸 수 있다. 뒤의 글에서 하나씩 확인한다.

## 함수 선언과 호출을 나눠 읽기


`func` 뒤의 이름은 함수의 이름이고, `async`는 중단 가능성을 가진 함수라는 표시다. 호출하는 쪽은 `await`를 적어 이 지점에서 실행이 잠시 다른 작업에 양보될 수 있음을 드러낸다.

`throws`와 `try`는 오류가 전달될 수 있음을 나타내는 별도의 표시다. 네트워크 예제에서는 ‘응답을 받았는가’, ‘HTTP 상태가 정상인가’, ‘JSON이 모델과 맞는가’를 차례로 확인한다. 하나가 성공해도 다음 단계는 실패할 수 있다.

## async 함수 선언하기


```swift
func fetchName() async -> String {
    "yep"
}

func fetchUser() async throws -> User {
    try await api.user()
}
```

선언 순서는 매개변수 뒤에 `async`, 그다음 `throws`, 반환 화살표다.

```text
func 이름() async throws -> 반환형
```

호출할 때도 같은 의미가 드러난다.

```swift
let name = await fetchName()
let user = try await fetchUser()
```

`try`는 실패 가능성, `await`는 중단 가능성을 나타낸다. 둘의 작성 순서는 `try await`다.

## await 전후의 실행 순서


한 Task 안의 코드는 기본적으로 순서대로 진행된다.

```swift
func load() async throws {
    print("A")
    let user = try await fetchUser()
    print("B: \(user.name)")
}
```

A가 먼저 출력된다. `fetchUser()`가 성공하면 그 결과로 B를 출력한다. 오류를 던지면 B는 실행되지 않는다. 작업이 `await` 지점에서 중단되면 그동안 실행 중이던 스레드는 다른 일을 할 수 있다.

또한 중단 전과 재개 후의 스레드가 같다고 가정하면 안 된다. Swift 코드에서는 “어느 스레드인가”보다 “어느 actor에 격리되어 있는가”를 기준으로 안전성을 판단한다.

## URLSession과 Decodable 예제


Foundation의 `URLSession`은 async API를 제공한다.

```swift
import Foundation

struct User: Decodable, Sendable {
    let id: Int
    let name: String
}

enum APIError: Error {
    case invalidResponse
}

func fetchUser(from url: URL) async throws -> User {
    let (data, response) = try await URLSession.shared.data(from: url)

    guard let http = response as? HTTPURLResponse,
          (200..<300).contains(http.statusCode) else {
        throw APIError.invalidResponse
    }

    return try JSONDecoder().decode(User.self, from: data)
}
```

`fetchUser(from:)`는 세 가지를 차례로 확인한다.

1. **응답을 받았나?**
   - 실패: 네트워크 오류가 `throw`된다
   - 성공: `data`와 `response`를 받는다
2. **HTTP 상태가 정상인가?**
   - 아니오: `HTTPURLResponse`가 아니거나 `200..<300` 밖이면 `APIError.invalidResponse`를 던진다
   - 예: 다음 단계로
3. **JSON이 모델과 맞는가?**
   - 아니오: 디코딩 오류가 `throw`된다
   - 예: `User`를 반환한다
4. **호출자** 던져진 오류는 모두 호출자가 한곳에서 처리한다
{: .logic-flow data-title="fetchUser가 응답을 검사하는 흐름"}

네트워크 오류와 디코딩 오류는 모두 `throw`되어 호출자가 한곳에서 처리할 수 있다.

```swift
func printUser(from url: URL) async {
    do {
        let user = try await fetchUser(from: url)
        print(user.name)
    } catch is CancellationError {
        print("작업 취소")
    } catch let error as URLError where error.code == .cancelled {
        print("요청 취소")
    } catch {
        print("불러오기 실패: \(error)")
    }
}
```

`URLSession`은 취소를 `URLError.cancelled`로 알릴 수 있다. `CancellationError`만 잡으면 취소가 일반 실패로 표시될 수 있으므로 사용 API의 오류 계약도 확인한다. 위 함수는 선언만으로 요청을 시작하지 않는다. 실제 JSON이 `{"id": 1, "name": "yep"}` 형태인 URL을 `await printUser(from: url)`에 넘겨야 한다. HTTP 성공과 JSON 모델 일치는 별도 검사다.

## async 함수는 어디서 호출할 수 있나


`await`는 이미 비동기 문맥인 `async` 함수나 Task 안에서 사용한다.

```swift
func refresh() async {
    let name = await fetchName()
    print(name)
}

Task {
    await refresh()
}
```

동기 함수에 무조건 `Task`를 추가하기보다, 가능하면 호출 체인을 `async`로 유지한다. 그래야 상위 작업이 완료와 취소를 구조적으로 기다릴 수 있다. 이벤트 핸들러처럼 동기 세계와 맞닿는 경계에서 Task를 만드는 것이 자연스럽다.

## 순차 실행이 필요한 경우


두 번째 작업이 첫 번째 결과를 요구하면 순차 `await`가 맞다.

```swift
let user = try await fetchUser()
let posts = try await fetchPosts(userID: user.id)
```

반대로 두 작업이 서로 독립적이라면 이 코드는 불필요하게 오래 걸린다.

```swift
let profile = try await fetchProfile()
let notices = try await fetchNotices()
```

1초씩 걸리는 두 작업으로 시간을 재 보았다. 실제 네트워크 대신 `Task.sleep`으로 기다리게 했다. 이 글의 출력은 macOS 27.2.1에서 Swift 6.4.2의 Swift 6 모드로 2026년 12월 15일에 실행한 결과다.

```text
차례로: 2.1초
async let: 1.1초
```

{% include viz/bars.html title="1초씩 걸리는 두 작업을 기다린 시간" data="차례로:2.1|async let:1.1" unit="초" note="Task.sleep으로 대기, macOS 27.2.1, Swift 6.4.2" %}

차례로 부르면 두 시간을 더한 만큼, 함께 시작하면 긴 쪽 하나만큼 걸린다. 함께 시작하는 코드는 이렇다.

```swift
async let profile = fetchProfile()
async let notices = fetchNotices()
let result = try await (profile, notices)
```

전체 코드는 [timing.swift](/assets/examples/swift/continuation-checks/timing.swift)에 있다.

오류와 취소까지 포함한 자세한 규칙은 [구조화된 동시성과 TaskGroup]({{ '/swift/concurrency/parallel-work/' | relative_url }})의 `async let`에서 다룬다. 먼저 데이터 의존성이 있는지 확인한 뒤 병렬화를 선택해야 한다.

## 콜백 API를 continuation으로 연결하기


기존 완료 클로저 API가 async 버전을 제공하지 않는다면 checked continuation을 사용할 수 있다. continuation은 "멈춰 있는 async 함수를 나중에 결과와 함께 다시 이어 가게 하는 핸들"이다. checked 버전은 재개 횟수를 런타임에 검사한다. 재개 없이 마지막 참조가 사라지면 경고를 내고, 두 번 재개하면 프로그램이 종료된다.

```swift
func requestToken() async throws -> String {
    try await withCheckedThrowingContinuation { continuation in
        legacyRequestToken { result in
            continuation.resume(with: result)
        }
    }
}
```

`withCheckedThrowingContinuation`은 콜백의 `Result`를 async 함수의 반환 또는 오류로 바꾼다.

{: .warning }
continuation은 모든 경로에서 **정확히 한 번** `resume`해야 한다. 한 번도 호출하지 않으면 Task가 영원히 기다리고, 두 번 호출하면 잘못된 동작이다. 직접 제어하지 않는 API를 감쌀 때는 성공·실패·취소 경로를 모두 확인한다.

continuation은 기존 콜백 API의 결과 하나를 현재 작업으로 전달한다. 값이 올 때마다 반복 호출되는 콜백은 [AsyncStream]({{ '/swift/async-stream/' | relative_url }})으로 연결할 수 있다.

### 두 번 재개하면 앱이 종료된다

```swift
func requestToken() async -> String {
    await withCheckedContinuation { continuation in
        continuation.resume(returning: "첫 번째")
        continuation.resume(returning: "두 번째")
    }
}
```

```text
Fatal error: SWIFT TASK CONTINUATION MISUSE: requestToken() tried to resume
its continuation more than once, returning 두 번째!
```

오류를 처리하면서 `return`을 빠뜨리면 이런 일이 생기기 쉽다. 실패로 한 번 재개하고, 아래로 내려가 성공으로 또 재개한다. 메시지는 화면에 맞춰 줄을 나눴다. 함수 이름과 두 번째로 넘긴 값이 나오므로 그 값을 넘긴 줄부터 찾는다. 전체 코드는 [twice.swift](/assets/examples/swift/continuation-checks/twice.swift)에 있다.

### 재개하지 않으면 끝나지 않는다

```swift
func requestToken(succeeds: Bool) async -> String {
    await withCheckedContinuation { continuation in
        guard succeeds else {
            return
        }
        continuation.resume(returning: "토큰")
    }
}
```

`succeeds`가 `false`면 재개하지 않고 나간다. 앱은 종료되지 않고 콘솔에 경고만 남는다.

```text
SWIFT TASK CONTINUATION MISUSE: requestToken(succeeds:) leaked its continuation
without resuming it. This may cause tasks waiting on it to remain suspended forever.
```

기다리던 Task는 1초 뒤에도, 취소하고 1초를 더 기다린 뒤에도 끝나지 않았다.

```text
성공: 토큰
1초 뒤: 아직 끝나지 않음
취소하고 1초 뒤: 아직 끝나지 않음
```

화면의 로딩 표시가 사라지지 않는데 오류도 없다면 콘솔에서 `leaked its continuation`을 찾아본다. 전체 코드는 [never.swift](/assets/examples/swift/continuation-checks/never.swift)에 있다.

### 취소까지 연결하기

맨 처음 예제는 `legacyRequestToken`이 성공이나 실패로 정확히 한 번 완료된다는 계약을 가정한다. 기다리는 Task를 취소한다고 legacy 요청이 자동으로 취소되거나 continuation이 자동 재개되지는 않는다. 실제 어댑터에는 원래 API의 취소 수단을 연결하고, 취소와 완료 콜백이 거의 동시에 도착해도 한 경로만 `resume`하도록 동기화하는 설계가 필요하다.

아래 코드에서 `LegacyRequest`는 완료 콜백을 주는 옛 API를 흉내 낸 것이다. 완료와 취소는 모두 `OneShot`의 `finish`로 모이고, 먼저 온 쪽만 재개한다.

```swift
// 완료와 취소 가운데 먼저 온 쪽만 재개한다.
final class OneShot: Sendable {
    private enum State {
        case waiting
        case ready(CheckedContinuation<String, Error>)
        case done(Result<String, Error>)
        case finished
    }

    private let state = Mutex(State.waiting)

    func set(_ continuation: CheckedContinuation<String, Error>) {
        let result: Result<String, Error>? = state.withLock { state in
            if case .done(let result) = state {
                state = .finished
                return result
            }
            state = .ready(continuation)
            return nil
        }
        if let result {
            continuation.resume(with: result)
        }
    }

    func finish(_ result: Result<String, Error>) {
        let continuation: CheckedContinuation<String, Error>? = state.withLock { state in
            switch state {
            case .waiting:
                state = .done(result)
                return nil
            case .ready(let continuation):
                state = .finished
                return continuation
            case .done, .finished:
                return nil
            }
        }
        continuation?.resume(with: result)
    }
}

func requestToken(after seconds: Double) async throws -> String {
    let request = LegacyRequest()
    let once = OneShot()
    return try await withTaskCancellationHandler {
        try await withCheckedThrowingContinuation { continuation in
            once.set(continuation)
            request.start(after: seconds) { once.finish($0) }
        }
    } onCancel: {
        request.cancel()
        once.finish(.failure(CancellationError()))
    }
}
```

`onCancel`은 continuation이 만들어지기 전에도 불릴 수 있다. 그래서 결과가 먼저 오면 `.done`에 담아 두었다가 `set`에서 재개한다. `resume`은 락을 푼 뒤에 부른다. `Mutex`는 iOS 18과 macOS 15부터 쓸 수 있다.

1. **모이기** 완료 콜백과 `onCancel`이 모두 `once.finish`를 부른다
2. **지금 상태가 무엇인가?**
   - `.waiting`: continuation이 아직 없으므로 결과를 `.done`에 담아 둔다. 이후 `set`에서 재개한다
   - `.ready`: `.finished`로 바꾸고 continuation을 꺼낸다
   - `.done`·`.finished`: 이미 처리됐으므로 아무것도 하지 않는다
3. **재개** 락을 푼 뒤 `resume`을 부른다. 완료와 취소 가운데 먼저 온 쪽만 재개한다
{: .logic-flow data-title="OneShot이 한 번만 재개하는 흐름"}

1초 걸리는 요청을 세 가지로 돌렸다.

```text
그대로 기다림: 토큰 받음, 1.1초
0.2초 뒤 취소: 취소됨, 0.2초
시작하자마자 취소: 취소됨, 0.0초
```

완료와 취소가 거의 동시에 오도록 2,000번 되풀이해도 두 번 재개해 종료되거나 끝나지 않는 경우는 없었다.

```text
거의 동시에 2000번: 받음 424, 취소됨 1576
```

받음과 취소됨의 개수는 돌릴 때마다 다르다. 전체 코드는 [cancellable.swift](/assets/examples/swift/continuation-checks/cancellable.swift)에 있다.

API가 지원하는 async 버전이 있다면 그 계약을 먼저 확인하는 편이 안전하다.

## async가 필요 없는 함수


계산을 바로 끝내고 중단할 이유가 없다면 동기 함수로 둔다.

```swift
func displayName(first: String, last: String) -> String {
    "\(first) \(last)"
}
```

“나중에 필요할 것 같아서” 모든 함수에 `async`를 붙이면 호출자까지 불필요하게 비동기화된다. 네트워크, 파일 I/O, actor 전환처럼 실제 중단 지점이 있거나 비동기 API를 호출할 때 사용한다.

## 주요 API


| API | 역할 |
| --- | --- |
| `async` / `await` | 중단 가능한 함수 선언과 호출 지점 표시 |
| `async throws` / `try await` | 오류를 던질 수 있는 비동기 함수 |
| `URLSession.shared.data(from:)` | 비동기 네트워크 요청. `(Data, URLResponse)` |
| `async let` | 독립 작업을 함께 시작하고 나중에 `await` |
| `Task { }` | 동기 코드에서 비동기 작업 시작 |
| `withCheckedContinuation` / `withCheckedThrowingContinuation` | 콜백 API를 async 함수로 감싼다 |
| `continuation.resume(returning:)` / `resume(throwing:)` | 결과를 정확히 한 번 돌려준다 |
| `CancellationError` | 취소를 나타내는 오류 |

## 정리


- 비동기 함수는 `async`, 실패도 가능하면 `async throws`로 선언한다.
- 호출 지점에는 `await`와 필요할 경우 `try`를 쓴다.
- `await` 전후의 코드 순서는 유지되지만 같은 스레드에서 재개된다고 가정하지 않는다.
- 의존하는 작업은 순서대로 기다리고, 독립 작업만 함께 실행한다.
- 콜백 API는 checked continuation으로 연결하되 정확히 한 번 재개한다. 두 번 재개하면 종료되고, 재개하지 않으면 취소해도 끝나지 않는다.
- 오래 걸리는 작업을 메인 스레드에서 동기로 기다리면 UI가 멈춘다.
- `async` 함수는 중단될 수 있고, `await`는 그 가능성이 있는 호출 지점이다.
- `async`/`await`는 콜백 흐름을 반환값과 오류 처리로 다시 표현한다.
- `async`만 붙인다고 여러 일이 동시에 시작되지는 않는다.
- 비동기 코드는 Task 안에서 실행된다.
{: .summary}

## 다음 편


다음 편에서는 Task를 직접 만들고, 결과를 기다리고, 화면이나 검색 조건이 바뀌었을 때 작업을 취소하는 방법을 다룬다.

→ [Task 수명과 취소]({{ '/swift/concurrency/task-cancellation/' | relative_url }})

## 참고


- [The Swift Programming Language: Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/)
- [Swift Evolution SE-0296: Async/await](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0296-async-await.md)
- [Swift Evolution SE-0300: Continuations](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0300-continuation.md)
- [Apple · withTaskCancellationHandler](https://developer.apple.com/documentation/swift/withtaskcancellationhandler(operation:oncancel:isolation:))
- [Apple · Mutex](https://developer.apple.com/documentation/synchronization/mutex)
- [Apple · withCheckedContinuation](https://developer.apple.com/documentation/swift/withcheckedcontinuation(function:_:))
- [Swift Evolution SE-0304: Structured Concurrency](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0304-structured-concurrency.md)
