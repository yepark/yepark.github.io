---
title: "Swift AsyncStream의 버퍼·취소·구독 수명 설계하기"
description: "AsyncStream의 손실 정책, yield 결과, finish와 break의 차이, 실제 콜백 해제를 Swift 6 실행 예제로 확인하고 이벤트 성격에 맞는 설계를 고릅니다."
parent: Swift
study_group: concurrency
nav_order: 13
permalink: /swift/async-stream/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-04
last_modified_date: 2026-12-04
seo:
  type: BlogPosting
tags: [Swift, Concurrency, AsyncSequence, AsyncStream]
---

# Swift AsyncStream의 버퍼·취소·구독 수명 설계하기
{: .no_toc }

{% include article-toc.md %}

센서 값은 화면에서 천천히 읽는데 센서는 계속 새 값을 보낸다. 화면이 사라진 뒤에도 센서의 콜백이 살아 있다면, `for await`를 썼다는 사실만으로 메모리와 배터리 사용이 멈추지는 않는다. 콜백을 반복문으로 바꾸는 작업에는 **어떤 값을 버릴지와 누가 생산자를 멈출지**라는 두 가지 설계가 함께 필요하다.

`AsyncStream`은 여러 번 오는 콜백을 `AsyncSequence`로 연결한다. 소비자는 `next()` 또는 `for await`에서 다음 값을 기다린다. 생산자는 `Continuation.yield`로 값을 전달한다. 이 둘 사이에 아직 읽지 않은 값을 보관하는 버퍼가 있다. 한 번만 결과를 돌려주는 `withCheckedContinuation`과 적용 대상이 다르다.

이 글은 값의 손실, 종료, 콜백 해제를 직접 확인한다. 네트워크 재접속이나 여러 소비자에게 같은 값을 전달하는 방송 기능은 구현하지 않는다.

## 먼저 손실을 의도적으로 만든다

[전체 소스 다운로드](/assets/examples/swift/stream-lifetime.zip)를 풀고 실행한다. Swift 6.4.2, macOS에서 실행했다. 예제의 `Synchronization.Mutex`는 Swift 6과 macOS 15 또는 iOS 18 이상이 필요하다. iOS 기기 실행은 검증하지 않았다.

```bash
swift -swift-version 6 StreamLab.swift
```

첫 실험은 소비자를 시작하기 **전에** 1, 2, 3을 넣는다. 생산과 소비의 실행 순서가 정해져 있으므로, `sleep`이나 우연한 작업 순서에 기대지 않고 버퍼가 넘친다.

```swift
func probeBuffer(_ policy: AsyncStream<Int>.Continuation.BufferingPolicy) async -> [Int] {
    let pair = AsyncStream<Int>.makeStream(bufferingPolicy: policy)
    for value in 1...3 {
        if case .dropped(let dropped) = pair.continuation.yield(value) {
            print("dropped=\(dropped)")
        }
    }
    pair.continuation.finish()
    var values: [Int] = []
    for await value in pair.stream { values.append(value) }
    if case .terminated = pair.continuation.yield(4) {
        print("yield after finish=terminated")
    } else { preconditionFailure("finished stream accepted a value") }
    return values
}
```

`yield` 결과는 함수가 값을 받았다는 사실과 구별해야 한다. `.enqueued`는 전달 또는 버퍼 보관이 이뤄졌다는 뜻이며, 소비자의 처리 완료 확인이 아니다. `.dropped`에는 실제로 빠진 값이 들어 있다. `.terminated`이면 스트림은 더 이상 값을 받지 않는다.

1. **`yield(value)`** 생산자가 `Continuation.yield`로 값을 전달한다
2. **스트림이 종료됐나?**
   - 예: `.terminated` 스트림은 더 이상 값을 받지 않는다
   - 아니오: 다음 단계로
3. **기다리는 소비자나 보관 공간이 있나?**
   - 있다: `.enqueued` 전달 또는 버퍼 보관이 이뤄졌다. 소비자의 처리 완료 확인은 아니다
   - 없다: `.dropped`에 실제로 빠진 값이 들어 있다
4. **소비** 소비자는 `next()` 또는 `for await`에서 버퍼의 다음 값을 읽는다
{: .logic-flow data-title="yield 결과가 갈리는 흐름"}

| 정책 | 소비 전 1, 2, 3 입력 | 남는 값 | 빠지는 값 |
| --- | --- | --- | --- |
| `bufferingNewest(2)` | 최신 값 우선 | 2, 3 | 1 |
| `bufferingOldest(2)` | 기존 값 우선 | 1, 2 | 3 |
| `bufferingNewest(0)` | 보관 공간 없음 | 없음 | 1, 2, 3 |
{: .compare}

용량 0에서 값이 사라진 이유는 기다리는 소비자도 없었기 때문이다. 소비자가 이미 `next()`에서 기다린다면 바로 전달할 수 있다. 용량 0이 생산자를 기다리게 하는 동기식 채널이라는 뜻은 아니다.

## 버퍼 제한은 역압력과 다르다

역압력(backpressure)은 소비 능력에 맞춰 생산을 늦추는 관계다. 이 예제의 `yield`는 비동기 함수가 아니므로 소비자가 값을 처리할 때까지 생산자를 일시 중단하지 않는다. 용량을 줄이면 메모리에 남는 값은 줄지만, 그만큼 손실 정책이 중요해진다.

온도나 다운로드 진행률처럼 **현재 상태**가 중요하면 최신 한 개가 적합할 수 있다. 결제 완료나 파일 쓰기 명령처럼 **각 사건**을 모두 처리해야 한다면 같은 설계를 쓰면 안 된다. 이벤트 저장소, 재전달과 확인 응답, 또는 생산자가 기다릴 수 있는 채널을 검토해야 한다.

`unbounded`는 이 문제를 없애지 않는다. 소비 속도가 계속 느리면 미처리 값과 값이 붙잡은 객체가 계속 쌓일 수 있다. 일시적인 폭주량, 값 하나의 크기, 처리 지연 한계를 함께 정해야 한다. 모든 값을 남겨야 한다는 요구와 메모리에 모두 쌓겠다는 구현은 다른 결정이다.

## finish는 버퍼를 비우라는 명령이 아니다

실험은 세 값을 넣은 뒤 `finish()`를 호출하지만, 소비자는 남은 값을 끝까지 읽는다. `finish`는 이후 새 값이 없다는 신호다. 정상 종료에서 보관 중인 값을 소비한 뒤 `next()`가 `nil`을 반환한다. 이후 `yield(4)`는 `.terminated`다.

따라서 화면이 이미 사라졌는데 마지막 값들을 계속 처리하고 싶지 않다면, 생산 종료와 소비 작업의 취소를 구분해야 한다. `finish`를 호출했다고 이미 진행 중인 화면 갱신이나 외부 작업이 되돌아가지는 않는다.

## 콜백 등록에는 명시적인 소유자를 둔다

`CallbackSource`는 센서 대신 사용하는 테스트 소스다. 등록된 콜백 한 개와 정지 횟수를 Mutex로 보호한다. 콜백은 잠금 밖에서 실행한다. 그렇지 않으면 콜백이 다시 소스에 접근할 때 같은 잠금을 기다리는 문제가 생길 수 있다. 전체 구현은 압축 파일에 있다.

이 소스에 구독 하나를 연결하는 어댑터다.

```swift
struct ReadingSubscription: Sendable {
    let stream: AsyncStream<Int>
    let stop: @Sendable () -> Void
}

func subscribe(to source: CallbackSource) -> ReadingSubscription {
    let pair = AsyncStream<Int>.makeStream(bufferingPolicy: .bufferingNewest(1))
    pair.continuation.onTermination = { _ in source.stop() }
    source.start { value in _ = pair.continuation.yield(value) }
    return ReadingSubscription(stream: pair.stream, stop: { pair.continuation.finish() })
}
```

`onTermination`은 콜백을 등록하기 전에 설치한다. 종료하면 `source.stop()`이 등록된 핸들러를 제거한다. `stop` 클로저는 소비자 쪽에서 정상 종료를 요청할 수 있게 한다. 이 샘플은 소스 하나에 구독 하나만 연결한다. 기존 구독이 있는 소스에 다시 `start`를 호출하는 사용법은 지원하지 않는다.

생산자가 이미 콜백 참조를 복사한 직후에 정지할 수도 있다. 따라서 등록 해제와 이미 실행 중인 콜백의 철회는 같지 않다. 여기서는 종료된 continuation이 후속 값을 거부하므로 안전하게 끝난다. 실제 SDK가 해제 완료까지 기다리는지, 특정 큐에서 해제해야 하는지는 그 SDK의 계약을 따로 확인해야 한다.

## break와 취소를 같은 것으로 취급하지 않는다

반복문에서 `break`하면 더 읽지 않겠다는 뜻이다. 소비 Task의 취소나 생산 API의 구독 해제를 호출한 것은 아니다. 실험은 subscription을 계속 보관한 상태에서 값 7 하나만 읽고 `break`한다. 그 시점의 정지 횟수는 0이었다. `subscription.stop()`을 호출한 뒤에야 1이 됐다.

반면 다음 실험은 소비 Task를 취소하고 종료까지 기다린다. `AsyncStream`의 종료 핸들러를 통해 소스가 정지했다. 정리를 다시 호출해도 정지 횟수는 늘지 않게 했다. 이처럼 취소와 명시적 종료가 겹쳐도 자원 해제가 한 번만 이뤄지는 구조가 필요하다.

1. **종료 핸들러 설치** 콜백을 등록하기 전에 `onTermination`을 설치한다
2. **콜백 등록** `source.start`의 콜백이 값을 `yield`로 넘긴다
3. **소비자가 어떻게 멈추나?**
   - `break`: 더 읽지 않을 뿐이다. 정지 횟수는 0이다
   - `stop()`: `finish()`로 정상 종료를 요청해 정지 횟수가 1이 된다
   - 취소: 종료 핸들러를 통해 소스가 정지한다. 정리를 다시 호출해도 정지 횟수는 늘지 않는다
4. **정지** `source.stop()`이 등록된 핸들러를 제거하고, 자원 해제는 한 번만 이뤄진다
{: .logic-flow data-title="구독이 생산자를 멈추는 흐름"}

{: .warning }
이 샘플의 `stop()`은 동기식이다. 외부 SDK의 해제가 비동기라면 `onTermination`에서 Task를 만드는 것만으로 해제 완료를 기다렸다고 볼 수 없다. 해제 완료를 기다려야 하는 소유자는 별도의 비동기 `close()` 계약을 제공해야 한다.

## 실제 실행 결과

```text
dropped=1
yield after finish=terminated
newest=[2, 3]
dropped=3
yield after finish=terminated
oldest=[1, 2]
dropped=1
dropped=2
dropped=3
yield after finish=terminated
zero=[]
after break: stops=0
after explicit stop: stops=1
after cancellation: stops=1
```

출력은 버퍼 정책 세 가지, 종료 후 입력 거부, 유지 중인 구독의 `break`, 명시적 해제와 취소 경로를 검사한다. 센서 드라이버와 실기기 전력 소모를 검사한 결과는 아니다.

## 실무에서 고를 기준

콜백의 값이 최신 상태인지 반드시 처리해야 하는 사건인지 먼저 구분한다. 그다음 소비 속도가 느릴 때의 손실 규칙을 정한다. 마지막으로 구독 소유자가 정상 종료와 취소 양쪽에서 생산자를 정지하도록 연결한다.

1. **값의 성격 구분** 콜백의 값이 최신 상태인지 반드시 처리해야 하는 사건인지 정한다
2. **손실 규칙** 소비 속도가 느릴 때 어떤 값을 버릴지 정한다
3. **정지 연결** 구독 소유자가 정상 종료와 취소 양쪽에서 생산자를 정지하게 한다
{: .steps}

여러 화면이 같은 스트림의 모든 값을 각각 받아야 한다면 별도 배포 계층이 필요하다. `AsyncStream` 하나를 여러 번 순회하는 것으로 각 소비자에게 모든 이벤트가 복제된다고 가정하지 않는다.

화면 소유 Task의 종료는 [SwiftUI의 task(id:)와 취소]({{ '/swiftui/task-id/' | relative_url }})에서, 늦게 도착한 응답을 배제하는 문제는 [MVVM의 취소와 상태 갱신]({{ '/swift/mvvm-swift/' | relative_url }})에서 이어서 다룬다.

## 참고

- [Swift Evolution SE-0314: AsyncStream 설계](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0314-async-stream.md)
- [Swift 표준 라이브러리 AsyncStream 구현](https://github.com/swiftlang/swift/blob/main/stdlib/public/Concurrency/AsyncStream.swift)
- [Apple: AsyncStream](https://developer.apple.com/documentation/swift/asyncstream)
- [Apple: Continuation.onTermination](https://developer.apple.com/documentation/swift/asyncstream/continuation/ontermination)
