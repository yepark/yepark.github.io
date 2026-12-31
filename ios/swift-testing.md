---
title: "Swift Testing으로 경계값 테스트하기"
description: "Swift Testing의 @Test, #expect, #require를 쓰고 배송비 경계값을 입력별로 실행해 3만 원에서만 실패하는 오류를 찾습니다."
parent: iOS
study_group: testing-build
nav_order: 12
permalink: /ios/swift-testing/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [iOS, Swift, Swift-Testing, Testing]
---

# Swift Testing으로 경계값 테스트하기
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/afb89c72-6a89-4bac-9088-1c038c363783/artifact/45d7e578-dee3-4445-aba5-12332e73474b" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 14분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

배송비가 3,000원이고 30,000원부터 배송비가 무료라고 하자. 이 정책을 세 값으로 확인할 수 있다. 29,999원은 유료, 30,000원과 30,001원은 무료다.

Swift Testing에서는 이 값을 `@Test(arguments: ...)`로 넘기면, 같은 테스트를 값마다 따로 실행한다. 코드가 경계의 딱 한 값에서만 틀리면 결과에 그 값이 찍힌다.

## 배송비 함수 만들기

Swift Testing은 Xcode 16 이상에 들어 있다. 아래 예제는 Swift 6.4.2의 `swift test`로 Mac에서 실행했다. 앱 프로젝트에서는 테스트 타깃에 테스트 파일을 넣고 `Delivery`를 실제 앱 모듈 이름으로 바꾼다.

새 폴더에서 라이브러리 패키지를 만든다.

```sh
mkdir Delivery
cd Delivery
swift package init --type library --name Delivery
```

`Sources/Delivery/Delivery.swift`를 아래 코드로 바꾼다. 주문 금액이 0 이하라면 배송비 계산 결과가 없다는 규칙을 추가했다.

```swift
func deliveryFee(for subtotal: Int) -> Int? {
	guard subtotal > 0 else { return nil }
	return subtotal >= 30_000 ? 0 : 3_000
}
```

## 입력 세 개를 테스트에 넘기기

`Tests/DeliveryTests/DeliveryTests.swift`를 아래 코드로 바꾼다. `Order`에는 입력 금액과 그때 기대하는 배송비를 함께 둔다.

```swift
import Testing
@testable import Delivery

struct Order: Codable, Sendable {
	let subtotal: Int
	let expectedFee: Int
}

@Test("3만 원부터 무료 배송", arguments: [
	Order(subtotal: 29_999, expectedFee: 3_000),
	Order(subtotal: 30_000, expectedFee: 0),
	Order(subtotal: 30_001, expectedFee: 0),
])
func feeAtBoundary(_ order: Order) throws {
	let fee = try #require(deliveryFee(for: order.subtotal))
	#expect(fee == order.expectedFee)
}

@Test("빈 장바구니에는 배송비가 없다")
func emptyCart() {
	#expect(deliveryFee(for: 0) == nil)
}
```

- `@Test`가 붙은 함수가 테스트 목록에 들어간다. `arguments:`에 넣은 `Order` 각각이 독립적인 테스트 케이스가 된다.
- `try #require`는 옵셔널에서 값을 꺼낸다. 배송비가 `nil`이면 실패를 기록하고 그 케이스를 종료한다.
- `#expect`는 값이 같은지 검사한다. 값이 다르면 실제 값과 기대한 값이 결과에 나온다.

`arguments:`에 넣은 입력 하나가 테스트 케이스 하나로 실행되는 순서는 이렇다.

1. **케이스 만들기** `arguments:`의 `Order` 각각이 독립적인 테스트 케이스가 된다
2. **배송비를 꺼낼 수 있나?** `try #require(deliveryFee(for: order.subtotal))`
   - 아니오: 배송비가 `nil`이면 실패를 기록하고 그 케이스를 종료한다
   - 예: 꺼낸 값을 `fee`에 담고 다음 단계로
3. **기대한 배송비와 같은가?** `#expect(fee == order.expectedFee)`
   - 같음: 그 케이스는 통과한다
   - 다름: 실제 값과 기대한 값이 결과에 나온다
4. **결과** 경계의 한 값에서만 틀리면 결과에 그 값이 찍힌다
{: .logic-flow data-title="배송비 경계 테스트 케이스 하나가 실행되는 흐름"}

`swift test`를 실행한다. 출력에서 실행 시간과 시작 줄을 빼고 결과만 발췌했다.

```text
✔ Test "빈 장바구니에는 배송비가 없다" passed
✔ Test "3만 원부터 무료 배송" with 3 test cases passed
✔ Test run with 2 tests in 0 suites passed
```

두 개는 테스트 함수의 수다. 빈 장바구니 함수가 한 번, 배송비 경계 함수가 세 번 실행되어 검사한 케이스는 네 개다. 여러 테스트를 함께 실행하면 출력 순서는 달라질 수 있다.

## 경계 조건을 일부러 바꿔 보기

배송비 함수의 `subtotal >= 30_000`을 잠시 `subtotal > 30_000`으로 바꾸고 `swift test`를 다시 실행한다. 다음은 실제 실패 줄에서 파일과 실행 시간 표기를 뺀 것이다.

```text
✘ Test "3만 원부터 무료 배송" recorded an issue with 1 argument order → Order(subtotal: 30000, expectedFee: 0): Expectation failed: fee == order.expectedFee
↳ fee == order.expectedFee → false
↳   fee → 3000
↳   order.expectedFee → 0
```

`Order`의 `subtotal`이 30,000일 때에만 실패했다. 비교식의 왼쪽에는 실제 배송비 3,000원이, 오른쪽에는 기대한 0원이 찍혔다. 비교 연산자를 `>=`로 돌려놓고 다시 실행하면 모든 케이스가 통과한다.

{: .note }
기존 XCTest 테스트는 같은 테스트 타깃에 둘 수 있다. 화면을 직접 눌러 보는 UI 테스트는 XCTest와 XCUIAutomation을 사용하고, 배송비 함수처럼 로직을 바로 부를 수 있는 부분부터 Swift Testing으로 작성할 수 있다.

## 정리

경계값이 여러 개면 입력과 예상 결과를 한 값으로 묶어서 `arguments:`로 넘긴다. 이렇게 하면 테스트 함수는 한 번 작성하고, 실패한 입력은 따로 찾을 수 있다. Xcode에서는 **Test Navigator**에서 테스트 함수를 펼쳐 실패한 입력 하나만 다시 실행할 수 있다. [Apple의 테스트 실행 안내](https://developer.apple.com/documentation/xcode/running-tests-and-interpreting-results)

[기존 XCTest 예제]({{ '/ios/unit-test/' | relative_url }})와 비교해 보고, 여러 입력을 반복하는 테스트 하나를 바꿔 보면 두 방식의 차이를 확인할 수 있다.

## 참고

- [Apple, Xcode 프로젝트에 테스트 추가하기](https://developer.apple.com/documentation/xcode/adding-tests-to-your-xcode-project)
- [Apple, Implementing parameterized tests](https://developer.apple.com/documentation/testing/parameterizedtesting)
- [Swift.org, Migrating a test from XCTest](https://docs.swift.org/latest/documentation/testing/migratingfromxctest/)
