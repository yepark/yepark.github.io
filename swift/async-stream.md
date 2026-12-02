---
title: "Swift AsyncStream으로 콜백 여러 번 받기"
description: "AsyncSequence를 for await로 읽고, AsyncStream의 yield, finish, 버퍼, 취소 시 구독 정리를 실행으로 확인합니다."
parent: Swift
study_group: concurrency
nav_order: 13
permalink: /swift/async-stream/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [Swift, Concurrency, AsyncSequence, AsyncStream]
---

# Swift AsyncStream으로 콜백 여러 번 받기
{: .no_toc }

{% include article-toc.md %}

온도를 한 번 읽는 함수는 `await`로 결과 하나를 기다릴 수 있다. 센서가 바뀔 때마다 값을 보내면 한 번의 성공으로 끝낼 수 없다. **AsyncSequence**는 다음 값이 준비될 때까지 기다릴 수 있는 값의 나열이다. `for await`를 쓰면 값이 올 때마다 같은 반복문에서 처리할 수 있다.

## 콜백으로 받은 값을 for await에서 읽기

아래에서 `emitReadings`는 값을 전달하는 함수인 **콜백**을 세 번 호출한다. `AsyncStream`이 콜백을 반복문에서 읽을 수 있는 형태로 연결한다. 코드를 `async-stream.swift`로 저장하고 `swift -swift-version 6 async-stream.swift`를 실행한다.

```swift
func emitReadings(_ receive: (Int) -> Void) {
	for value in [20, 21, 22] {
		receive(value)
	}
}

func readings() -> AsyncStream<Int> {
	AsyncStream(bufferingPolicy: .bufferingNewest(2)) { source in
		emitReadings { value in
			if case .dropped(let old) = source.yield(value) {
				print("버퍼에서 빠진 값:", old)
			}
		}
		source.finish()
	}
}

for await value in readings() {
	print("읽은 값:", value)
}
print("정상 종료")
```

Swift 6.4.2에서 확인한 출력이다.

```text
버퍼에서 빠진 값: 20
읽은 값: 21
읽은 값: 22
정상 종료
```

`source`는 스트림에 값을 넣는 쪽이다. `yield`로 값을 넣으면 반복문이 받는다. 반복문이 아직 기다리지 않는다면 값은 버퍼에 머문다. **버퍼**는 소비자가 아직 읽지 않은 값을 잠시 보관하는 공간이다.

이 예제는 반복을 시작하기 전에 값 세 개를 전달한다. `.bufferingNewest(2)`는 두 개까지만 남기므로 첫 값인 20이 빠진다. `finish()`를 호출한 뒤에도 버퍼에 남은 21과 22는 소비자가 읽을 수 있다. 남은 값까지 읽고 나면 반복문이 끝난다.

| 버퍼 정책 | 넘치는 값 처리 |
| --- | --- |
| `.bufferingNewest(2)` | 먼저 보관한 값을 버리고 최신 두 개를 유지 |
| `.bufferingOldest(2)` | 먼저 보관한 두 개를 유지하고 새 값을 버림 |
| `.unbounded` | 용량 제한 없이 쌓음. 정책을 생략할 때 사용 |

{: .warning }
`yield`는 소비자가 값 하나를 읽을 때까지 생산자를 기다리게 하는 기능이 없다. 모든 이벤트가 필요한 흐름에서는 값이 빠지는 정책을 피하고, 얼마나 쌓일 수 있는지와 생산 속도를 따로 관리한다.

## 기다리는 쪽이 취소되면 구독 정리하기

콜백을 등록하는 API를 연결했다면 스트림이 끝날 때 등록도 해제해야 한다. `onTermination`은 이 정리 작업을 연결하는 자리다.

아래 코드는 값 전달 없이 기다리는 반복 작업을 취소한다. 정리 자리에는 출력만 넣었다. 실제 센서에 연결한다면 같은 자리에 API가 제공하는 구독 해제나 센서 중지 호출을 둔다. `cancel-stream.swift`로 저장하고 `swift -swift-version 6 cancel-stream.swift`를 실행한다.

```swift
let (stream, source) = AsyncStream<Int>.makeStream()
source.onTermination = { reason in
	if case .cancelled = reason {
		print("구독 정리")
	}
}

let consumer = Task {
	for await value in stream {
		print("읽은 값:", value)
	}
	print("반복 종료")
}

consumer.cancel()
await consumer.value
```

실행 결과는 다음과 같다.

```text
구독 정리
반복 종료
```

이 경로에서 `onTermination`은 `.cancelled`를 받는다. 이어 `for await`가 다음 값 없이 끝난다. 종료 콜백에서 사용하는 구독 해제 함수도 호출되는 동시성 환경에 맞게 안전해야 한다. 센서 정리에 특정 액터가 필요하다면 해당 액터로 작업을 보내도록 연결한다.

## 정리

- `AsyncSequence`에서는 `for await`로 값이 준비될 때마다 읽는다.
- `AsyncStream`은 콜백의 반복 호출을 `yield`로 연결한다. 완료하면 `finish()`로 다음 값이 없음을 알린다.
- 생산 속도가 소비 속도보다 빠를 때 어떤 값을 남길지 버퍼 정책으로 정한다.
- 소비 작업이 취소될 때 콜백 등록을 해제하도록 `onTermination`을 사용한다.

화면에서 작업을 언제 취소할지 [SwiftUI에서 화면과 함께 작업 취소하기]({{ '/swiftui/task-id/' | relative_url }})에서 이어서 확인할 수 있다.

## 참고

- [Apple · AsyncSequence](https://developer.apple.com/documentation/swift/asyncsequence)
- [Apple · AsyncStream](https://developer.apple.com/documentation/swift/asyncstream)
- [Apple · AsyncStream.Continuation.onTermination](https://developer.apple.com/documentation/swift/asyncstream/continuation/ontermination)
- [Apple · AsyncStream.Continuation.BufferingPolicy](https://developer.apple.com/documentation/swift/asyncstream/continuation/bufferingpolicy)
