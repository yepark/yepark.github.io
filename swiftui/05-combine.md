---
title: "Combine의 구독·수요·오류 수명과 SwiftUI 상태 연결하기"
description: "Combine의 demand, 구독 취소와 @Published의 쓰기 전 발행을 실행하고, catch 위치가 다음 사용자 입력에 미치는 영향을 비교합니다."
parent: SwiftUI
study_group: async-storage
nav_order: 8
permalink: /swiftui/combine/
date: 2026-11-26
first_written: 2026-11-26
last_modified_at: 2026-12-04
last_modified_date: 2026-12-04
seo:
  type: BlogPosting
tags: [SwiftUI, iOS, Combine]
---

# Combine의 구독·수요·오류 수명과 SwiftUI 상태 연결하기
{: .no_toc }

{% include article-toc.md %}

검색 API가 한 번 실패한 뒤 검색창이 다시 동작하지 않는다면, 요청 자체보다 Publisher의 **종료 위치**를 살펴봐야 한다. 화면은 살아 있어도 검색 입력을 받던 구독이 이미 끝났을 수 있다. Combine 코드를 읽을 때는 연산자 이름뿐 아니라 값, 수요, 완료와 취소가 어느 방향으로 이동하는지 확인해야 한다.

Combine은 시간에 따라 오는 값을 처리하는 프레임워크다. SwiftUI의 `ObservableObject`는 Combine의 변경 알림을 화면 갱신에 사용하지만, Combine의 모든 동작이 SwiftUI의 화면 수명이나 액터 격리를 자동으로 따르지는 않는다. 이 글은 UI를 그리기 전에 이해해야 할 구독 계약을 다룬다.

## 실행 환경과 실험 범위 {#combine}

[전체 소스 다운로드](/assets/examples/swiftui/combine-contracts.zip)를 풀고 macOS에서 다음 명령으로 실행한다. Swift 6.4.2에서 확인했다. Combine의 기본 API는 iOS 13 이상에서 사용할 수 있다. 이 실험은 Foundation과 Combine을 사용하는 명령줄 코드다. SwiftUI 화면 렌더링과 실제 서버 요청을 실행한 것은 아니다.

```bash
swift -swift-version 6 CombineLab.swift
```

실험은 수요가 없는 Subject, 오류를 처리하는 위치 두 가지, `@Published`의 발행 시점, 구독 핸들 해제를 비교한다. 순서를 결정할 수 있는 동기식 Publisher를 사용하므로 대기 시간을 맞추기 위한 `sleep`은 없다.

## 값보다 먼저 Subscription과 demand가 있다 {#combine-publisher-subscription}

`Publisher`를 구독하면 `Subscriber`는 먼저 `Subscription`을 받는다. Subscriber는 이 구독에 필요한 값의 수를 요청하고, Publisher는 수요(demand)가 허용하는 범위에서 값을 전달한다. 값 수신 메서드의 반환값으로 추가 수요를 알릴 수도 있다.

아래 Subscriber는 처음에 하나만 요청한다. 값을 받은 뒤에는 `.none`을 반환하므로 자동으로 다음 값을 더 요청하지 않는다.

```swift
final class OneAtATime: Subscriber {
    typealias Input = Int
    typealias Failure = Never
    private var subscription: (any Subscription)?
    private(set) var values: [Int] = []

    func receive(subscription: any Subscription) {
        self.subscription = subscription
        subscription.request(.max(1))
    }
    func receive(_ input: Int) -> Subscribers.Demand {
        values.append(input)
        return .none
    }
    func receive(completion: Subscribers.Completion<Never>) {}
    func requestOne() { subscription?.request(.max(1)) }
    func cancel() { subscription?.cancel(); subscription = nil }
}
```

테스트는 1을 보내고, 추가 요청 없이 2를 보낸 뒤, 하나를 더 요청하고 3을 보낸다. 받은 결과는 `[1, 3]`이었다. 이 실험의 `PassthroughSubject`는 수요가 없을 때의 2를 나중을 위해 보관하지 않았다. 모든 Publisher가 같은 버퍼 정책을 갖는다는 뜻은 아니다.

1. **구독** Subscriber가 `Subscription`을 받고 `request(.max(1))`로 하나만 요청한다
2. **값 1 전송** 수요가 있으므로 1을 받고 `.none`을 반환한다
3. **값 2 전송 때 수요가 남아 있나?**
   - 아니오: 추가 요청이 없어서 2는 전달되지 않고, 이 Subject는 보관하지도 않는다
4. **추가 요청** `requestOne()`으로 하나를 더 요청한다
5. **값 3 전송** 수요가 있으므로 3을 받는다
6. **결과** 받은 값은 `[1, 3]`이다
{: .logic-flow data-title="demand가 값 전달을 정하는 순서"}

편의 API인 `sink`와 `assign(to:on:)`은 구독 시 무제한 수요를 요청한다. 그래서 `sink`를 사용했다고 느린 소비자에 맞춰 생산량이 조절되는 것은 아니다. 과도한 입력에서는 생산 API의 특성과 중간 연산자의 버퍼 비용을 함께 확인해야 한다.

## catch를 바깥에 두면 입력 전체가 끝날 수 있다

네트워크를 대신하는 `request`는 ID가 1이면 실패하고, 다른 ID이면 `ok:ID`를 즉시 보낸다. 실제 HTTP 처리가 아니라 오류 경계를 재현하기 위한 함수다.

```swift
enum RequestError: Error { case offline }
func request(_ id: Int) -> AnyPublisher<String, RequestError> {
    if id == 1 { return Fail(error: .offline).eraseToAnyPublisher() }
    return Just("ok:\(id)").setFailureType(to: RequestError.self).eraseToAnyPublisher()
}
```

같은 입력 Subject를 두 방식으로 구독한다.

```swift
let inputs = PassthroughSubject<Int, Never>()
var outsideValues: [String] = []
var insideValues: [String] = []
var outsideFinished = false
let outside = inputs
    .flatMap { request($0) }
    .catch { _ in Just("fallback") }
    .sink(receiveCompletion: { _ in outsideFinished = true },
          receiveValue: { outsideValues.append($0) })
let inside = inputs
    .flatMap { id in request(id).catch { _ in Just("fallback") } }
    .sink { insideValues.append($0) }
```

바깥 `catch`에서는 `flatMap`으로 연결된 요청이 실패하면 전체 upstream을 대체 Publisher인 `Just("fallback")`로 바꾼다. `Just`가 값 하나를 보내고 끝나면서 결과 구독도 끝난다. 나중에 보낸 ID 2는 더 이상 처리하지 않았다.

안쪽 `catch`에서는 개별 요청의 실패만 `Just`로 대체한다. 그 내부 Publisher가 끝나도 입력 Subject의 구독은 유지된다. 그래서 ID 1의 `fallback` 뒤에 ID 2의 `ok:2`도 받았다. 무한 입력과 유한 요청을 합치는 코드에서는 이 종료 범위가 사용자 경험을 결정한다.

1. **입력** 입력 Subject가 ID를 보내고 `flatMap`이 `request`를 연결한다
2. **요청이 실패했나?**
   - 아니오: `ok:ID`를 받는다
   - 예: `catch`가 `Just("fallback")`으로 대체한다
3. **catch는 어디에 있나?**
   - 바깥: 전체 upstream이 `Just`로 바뀌고, `Just`가 끝나면서 결과 구독도 끝난다. 이후 ID 2는 처리하지 않는다
   - 안쪽: 개별 요청만 대체되고 입력 Subject의 구독은 유지된다. ID 2의 `ok:2`도 받는다
4. **결과** 바깥은 `["fallback"]`, 안쪽은 `["fallback", "ok:2"]`
{: .logic-flow data-title="요청 실패 뒤 catch 위치에 따른 흐름"}

단, 안쪽 `catch`가 모든 오류를 성공값으로 숨겨야 한다는 뜻은 아니다. 실제 화면은 네트워크 실패, 인증 만료, 디코딩 실패를 상태로 표현해야 한다. 취소와 오류를 모두 빈 결과로 바꾸면 빈 목록과 실패 상태도 구별할 수 없어진다.

## 최신 검색만 남기는 문제는 따로 해결한다 {#combine-operators}

이 실험은 오류 수명에 집중하려고 `flatMap`을 사용했다. `flatMap`은 여러 내부 요청의 결과를 합칠 수 있다. 먼저 보낸 느린 요청이 나중 요청 뒤에 도착하는 문제를 막아 주지는 않는다.

최신 요청만 받으려면 검색어를 내부 Publisher로 바꾼 뒤 `switchToLatest`로 이전 내부 구독을 취소하는 구성을 검토한다. 이때도 개별 요청의 오류를 안에서 처리해야 입력 구독을 유지할 수 있다. 구독 취소가 실제 전송 중단으로 이어지는지는 원본 Publisher의 구현에 달려 있다.

공백 정리와 `removeDuplicates`의 순서도 의미가 있다. 정리 후 중복을 제거해야 `"swift"`와 `"swift "`가 같은 검색어로 처리된다. `debounce`는 입력이 잠시 멈췄을 때 값을 전달하고, 이미 진행 중인 모든 작업의 결과 유효성을 대신 판정하지는 않는다. 완성된 검색 흐름은 [Combine 검색 화면]({{ '/swiftui/combine-search/' | relative_url }})에서 이어서 읽을 수 있다.

## Published는 새 값을 저장하기 전에 보낸다 {#combine-published}

```swift
final class Draft: ObservableObject {
    @Published var query = "old"
}
let draft = Draft()
var snapshots: [String] = []
let published = draft.$query.dropFirst().sink { incoming in
    snapshots.append("incoming=\(incoming), stored=\(draft.query)")
}
draft.query = "new"
precondition(snapshots == ["incoming=new, stored=old"])
print(snapshots[0])
published.cancel()
```

`sink`가 받은 인자는 `new`인데 그 자리에서 읽은 `draft.query`는 `old`였다. `@Published`가 쓰기 전에 값을 발행하기 때문이다. 수신한 새 값으로 작업해야 하는 코드에서 모델 프로퍼티를 다시 읽으면 시점이 뒤섞일 수 있다.

`$query`는 프로퍼티의 값을 전달하는 Publisher이고, `objectWillChange`는 객체가 바뀌기 전의 알림이다. 둘을 같은 데이터 스트림으로 취급하지 않는다. SwiftUI의 변경 감지에 필요한 알림과 검색 요청에 넣을 문자열은 목적이 다르다.

## 구독 보관과 메모리 수명을 함께 본다

`AnyCancellable`의 마지막 참조가 해제되면 취소된다. 테스트에서는 구독 핸들을 보관하는 동안 값 5를 받고, 핸들을 `nil`로 만든 뒤에는 값 6을 받지 않았다. 반대로 모델이 구독을 보관하고 구독 클로저가 모델을 강하게 참조하면 순환 참조를 만들 수 있다. 구독의 소유자와 클로저가 붙잡는 객체를 함께 살펴야 한다.

`receive(on:)`은 이후 이벤트를 전달할 스케줄러를 정한다. `subscribe(on:)`은 구독·요청·취소의 실행 맥락에 영향을 준다. 이것을 Swift의 `@MainActor`와 같은 개념으로 취급하지 않는다. 메인 큐 전달과 컴파일러의 액터 격리 검사는 서로 다른 계약이다. Swift 6에서는 Publisher를 액터 경계에 연결하는 코드도 실제 컴파일 설정으로 확인해야 한다.

## 실제 실행 결과와 선택 기준

```text
demand=[1, 3]
outside catch=["fallback"], finished=true
inside catch=["fallback", "ok:2"]
incoming=new, stored=old
after releasing token=[5]
```

사용자 입력처럼 계속 살아야 하는 스트림에서는 요청 한 번의 실패가 입력 구독까지 끝내는지 확인한다. 다음으로 최신 결과만 필요한지, 모든 결과가 필요한지에 따라 내부 Publisher를 합치는 방법을 고른다. 마지막으로 구독 소유자가 해제될 때 취소가 실제 자원 정리까지 연결되는지 확인한다.

단발 작업의 순차 처리는 `async/await`로 표현할 수 있다. 여러 입력의 최신값 조합, 시간 기반 필터링과 기존 Combine 기반 코드의 연결이 필요할 때는 Publisher 파이프라인이 유용하다. 화면이 SwiftUI라는 이유만으로 모든 비동기 처리를 Combine으로 바꿀 필요는 없다.

## 참고

- [Apple: Publisher의 구독 계약](https://developer.apple.com/documentation/combine/publisher)
- [Apple: Subscriber와 demand](https://developer.apple.com/documentation/combine/processing-published-elements-with-subscribers)
- [Apple: catch](https://developer.apple.com/documentation/combine/publisher/catch(_:))
- [Apple: Published](https://developer.apple.com/documentation/combine/published)
- [Apple: AnyCancellable](https://developer.apple.com/documentation/combine/anycancellable)
