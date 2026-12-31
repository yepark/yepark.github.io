---
robots: noindex
adsense_exclude: true
sitemap: false
nav_exclude: true
search_exclude: true
title: "SwiftUI에서 화면과 함께 작업 취소하기"
description: "SwiftUI task(id:)로 선택이 바뀌면 이전 조회를 취소하고, 최신 결과만 표시되는지 iPhone 시뮬레이터에서 확인합니다."
parent: SwiftUI
study_group: async-storage
nav_order: 10
permalink: /swiftui/task-id/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [SwiftUI, Concurrency, Task]
---

# SwiftUI에서 화면과 함께 작업 취소하기
{: .no_toc }

{% include article-toc.md %}

항목 A를 누르고 응답이 오기 전에 B를 누르면 화면에는 B의 결과가 보여야 한다. A가 늦게 끝나서 B의 결과를 덮어쓰면 선택한 항목과 화면 내용이 어긋난다.

SwiftUI의 `.task(id:)`에 선택한 항목을 넘기면 아이디가 바뀔 때 SwiftUI가 기존 작업의 취소를 요청하고 새 작업을 시작한다. 앱 쪽에서는 취소된 작업이 늦게 돌아와도 결과를 기록하지 않도록 확인한다.

## 버튼으로 느린 조회를 빠른 조회로 바꾸기

새 SwiftUI 앱에 `LookupView.swift`를 추가한다. 앱 진입점의 `WindowGroup` 안에는 `LookupView()`를 표시한다.

```swift
import SwiftUI

private enum Item: String, Equatable {
	case slow = "느린 항목"
	case fast = "빠른 항목"

	func load() async throws -> String {
		let delay: UInt64 = self == .slow ? 30_000_000_000 : 50_000_000
		try await Task.sleep(nanoseconds: delay)
		return "\(rawValue) 조회 완료"
	}
}

struct LookupView: View {
	@State private var selected: Item?
	@State private var status = "항목을 선택하세요"
	@State private var cancelled = ""

	var body: some View {
		VStack {
			Button("느린 항목 조회") { selected = .slow }
			Button("빠른 항목 조회") { selected = .fast }
			Text(status)
			Text(cancelled)
		}
		.task(id: selected) { [item = selected] in
			guard let item, selected == item, !Task.isCancelled else { return }
			status = "\(item.rawValue) 조회 중"
			do {
				let result = try await item.load()
				try Task.checkCancellation()
				guard selected == item else { return }
				status = result
			} catch {
				if Task.isCancelled {
					cancelled = "\(item.rawValue) 취소"
					return
				}
				guard selected == item else { return }
				status = "조회 실패"
			}
		}
	}
}
```

`item.load()`는 조회 시간을 흉내 내려고 느린 항목은 30초, 빠른 항목은 50밀리초 기다린다. **느린 항목 조회**를 누른 다음 **빠른 항목 조회**를 누른다. Xcode 27.2와 iOS 27.2의 iPhone 17 시뮬레이터에서 UI 테스트로 버튼 두 개를 순서대로 눌렀다. 아래 두 줄이 화면에 표시됐고, 느린 항목의 완료 문구는 없었다.

```text
빠른 항목 조회 완료
느린 항목 취소
```

## 선택값과 실행 중인 작업을 연결하기

`.task(id: selected)`는 앞뒤 `selected` 값이 같은지 비교한다. 선택이 바뀌면 작업을 교체한다. 같은 항목을 연속으로 누르면 아이디가 그대로라서 이 예제는 조회를 다시 시작하지 않는다.

`[item = selected]`는 작업을 만들 때의 선택값을 그 작업의 `item`에 담는다. `await`로 기다리는 동안 화면의 선택은 바뀔 수 있다. 작업은 처음 요청한 항목의 이름으로 시작과 취소를 기록한다.

## 결과를 쓰기 직전에 취소 확인하기

Swift의 취소는 **협력적**이다. 취소 요청을 받은 작업이 스스로 멈출 지점을 정한다. 예제 속 `Task.sleep`은 취소에 반응해 오류를 던진다. 실제 서비스는 다를 수 있어서 결과를 받은 뒤에도 `Task.checkCancellation()`을 호출한다. 취소된 작업이라면 이 호출이 오류를 던지므로 `status = result`까지 가지 않는다. `selected == item`도 확인한다. 사용자가 이미 다른 항목을 골랐고 SwiftUI가 아직 작업 교체를 처리하지 않은 동안에도 이전 결과는 건너뛴다.

`catch` 안에서는 현재 작업이 취소됐는지 확인한다. 사용자가 항목을 바꿔 취소한 경우에는 예제용 취소 기록만 남긴다. 실패 문구는 다른 오류가 발생했을 때 표시한다.

`.task(id: selected)` 안의 작업 하나가 따라가는 순서는 이렇다.

1. **작업 시작** 작업을 만들 때의 선택값을 `item`에 담는다
2. **선택이 있고 아직 같은 항목이며 취소되지 않았나?**
   - 아니오: 아무것도 하지 않고 끝낸다
   - 예: `조회 중`을 표시하고 `item.load()`를 기다린다
3. **기다리는 동안 오류가 났나?**
   - 아니오: 다음 단계로
   - 예: `catch`로 간다. 작업이 취소됐으면 취소 기록만 남기고, 아니면 아직 같은 항목일 때 `조회 실패`를 표시한다
4. **취소 확인** 결과를 받은 뒤 `Task.checkCancellation()`을 호출한다. 취소된 작업이면 오류를 던져 `catch`로 간다
5. **아직 같은 항목인가?**
   - 다름: 이전 결과는 건너뛴다
   - 같음: `status = result`로 결과를 쓴다
{: .logic-flow data-title="선택이 바뀔 때 작업이 결과를 쓰는 흐름"}

{: .note }
SwiftUI는 뷰가 화면 계층에서 사라진 뒤 그 뷰에 달린 작업도 취소할 수 있다. 수정자 바깥에서 별도 `Task { ... }`를 시작하면 그 작업의 수명은 직접 관리해야 한다. 이 글의 실행은 아이디 변경 경로를 확인했다.

## 정리

- 화면이 나타날 때 시작할 작업이면 `.task`를 쓴다. 입력이 바뀔 때 작업도 교체하려면 `.task(id:)`를 쓴다.
- 결과를 쓰기 전에 취소 여부와 현재 선택값을 함께 확인한다.
- 사용자가 선택을 바꿔 취소한 경우와 조회에 실패한 경우를 구분한다.
{: .summary}

이어서 [SwiftUI에서 글자 크기와 VoiceOver 지원하기]({{ '/swiftui/dynamic-type-accessibility/' | relative_url }})에서 시스템 설정에 반응하는 행을 만든다.

## 참고

- [Apple · View.task(id:)](https://developer.apple.com/documentation/swiftui/view/task(id:name:priority:file:line:_:))
- [Apple · Task.checkCancellation()](https://developer.apple.com/documentation/swift/task/checkcancellation())
- [Apple · Executing work asynchronously](https://developer.apple.com/tutorials/instruments/executing-work-asynchronously)
