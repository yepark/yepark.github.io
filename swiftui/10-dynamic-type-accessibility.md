---
robots: noindex
adsense_exclude: true
sitemap: false
nav_exclude: true
search_exclude: true
title: "SwiftUI에서 글자 크기와 VoiceOver 지원하기"
description: "Dynamic Type에서 큰 글자에 맞춰 행을 세로로 배치하고, 아이콘 버튼의 VoiceOver 이름과 값이 바뀌는지 확인합니다."
parent: SwiftUI
study_group: presentation
nav_order: 15
permalink: /swiftui/dynamic-type-accessibility/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [SwiftUI, Dynamic Type, Accessibility, VoiceOver]
---

# SwiftUI에서 글자 크기와 VoiceOver 지원하기
{: .no_toc }

{% include article-toc.md %}

제목 옆에 책갈피 그림 버튼을 두면 한 줄에 정보를 보여 줄 수 있다. 사용자가 시스템 글자를 아주 크게 설정하면 같은 행에서 제목과 버튼이 공간을 나눠 써야 한다. VoiceOver를 사용하는 사람에게는 버튼의 이름과 저장 상태도 필요하다.

**Dynamic Type**은 사용자가 선택한 글자 크기에 앱의 텍스트를 맞추는 iOS 기능이다. **VoiceOver**는 화면 요소에 붙은 이름과 상태를 읽는 스크린 리더다. 같은 행에서 두 기능을 함께 지원한다.

## 큰 글자에서는 버튼을 제목 아래에 두기

아래 코드를 `ArticleRow.swift`에 추가하고 `WindowGroup`에 `ArticleRow()`를 표시한다.

```swift
import SwiftUI

struct ArticleRow: View {
	@Environment(\.dynamicTypeSize) private var textSize
	@State private var saved = false

	var body: some View {
		let layout = textSize.isAccessibilitySize
			? AnyLayout(VStackLayout(alignment: .leading, spacing: 12))
			: AnyLayout(HStackLayout(spacing: 12))

		layout {
			Text("오늘의 SwiftUI 노트")
				.font(.headline)
				.fixedSize(horizontal: false, vertical: true)
				.accessibilityIdentifier("article-title")

			Button {
				saved.toggle()
			} label: {
				Image(systemName: saved ? "bookmark.fill" : "bookmark")
					.font(.body)
					.frame(minWidth: 44, minHeight: 44)
			}
			.accessibilityLabel("즐겨찾기")
			.accessibilityValue(saved ? "추가됨" : "추가 안 됨")
			.accessibilityIdentifier("bookmark-button")
		}
		.padding()
	}
}
```

`.font(.headline)`은 시스템의 제목용 글자 스타일이다. `textSize.isAccessibilitySize`는 시스템의 손쉬운 사용 글자 크기 범위에 들어가는지 알려 준다. 그 범위에서는 세로로 배치해 제목에 행의 너비를 내준다. `.fixedSize(horizontal: false, vertical: true)`는 주어진 너비에서 여러 줄이 생겼을 때 제목이 필요한 높이를 유지하도록 한다.

`AnyLayout`은 서로 다른 레이아웃 타입을 같은 타입으로 감싼다. 그래서 `HStackLayout`과 `VStackLayout` 중 하나를 선택해도 자식 뷰 선언은 한곳에 둘 수 있다. `AnyLayout`은 레이아웃을 바꿀 때 자식 뷰의 정체성을 유지하는 용도로도 쓰인다. 이 예제에서 `saved`는 행 자체가 보관한다.

1. **글자 크기 읽기** 환경에서 `dynamicTypeSize`를 읽는다
2. **손쉬운 사용 글자 크기 범위인가?** `textSize.isAccessibilitySize`
   - 예: `VStackLayout`으로 버튼을 제목 아래에 둔다
   - 아니오: `HStackLayout`으로 버튼을 제목 오른쪽에 둔다
3. **자식 배치** `AnyLayout`으로 감싼 레이아웃 하나에 제목과 버튼을 넣는다
{: .logic-flow data-title="글자 크기에 따라 행 배치를 고르는 흐름"}

## 이름과 현재 상태를 따로 들려주기

- `.accessibilityLabel("즐겨찾기")`는 버튼이 무엇인지 알려 준다.
- `.accessibilityValue(...)`는 현재 즐겨찾기에 추가됐는지 알려 준다.
- `.accessibilityIdentifier(...)`는 UI 테스트가 버튼을 찾는 식별자다.

SwiftUI의 `Button`이 버튼이라는 의미를 제공한다. 이름에는 역할을 반복해 넣지 않고 기능을 짧게 적는다. 화면에서는 아이콘의 채움 여부로 상태를 보여 주고, 접근성 값에는 같은 의미를 글자로 넣는다.

## 일반 크기와 손쉬운 사용 크기 비교하기

시스템 설정을 바꾸지 않고 특정 크기를 확인하려면 테스트 호스트에서 `ArticleRow().dynamicTypeSize(.large)`와 `ArticleRow().dynamicTypeSize(.accessibility3)`를 각각 렌더링할 수 있다. 앱의 실제 화면에서는 위 예제처럼 환경에서 크기를 읽도록 두면 된다.

Xcode 27.2와 iOS 27.2 환경에서 iPhone 17 시뮬레이터 UI 테스트로 두 크기를 확인했다.

| 검사 | 확인한 결과 |
| --- | --- |
| `.large` | 버튼이 제목 오른쪽에 있다 |
| `.accessibility3` | 버튼이 제목 아래에 있다 |
| 버튼의 접근성 이름과 값 | 이름은 `즐겨찾기`. 탭 전에는 `추가 안 됨`, 탭 후에는 `추가됨` |
{: .compare}

이 검사는 앱이 내보낸 버튼의 접근성 이름과 값을 읽는다. VoiceOver의 실제 음성과 화면 탐색 순서는 이 테스트 범위 밖이다.

## 정리

- 시스템 글자 스타일을 사용하고, 큰 글자에서는 여유 있는 방향으로 배치를 바꾼다.
- 그림 버튼에 기능 이름을 붙이고, 바뀌는 상태는 별도의 접근성 값으로 제공한다.
- 큰 글자 크기에서 배치와 접근성 정보를 함께 확인한다.
{: .summary}

[SwiftUI 레이아웃]({{ '/swiftui/layout/' | relative_url }})에서 뷰가 쓸 수 있는 공간을 전달받는 과정도 확인할 수 있다.

## 참고

- [Apple · DynamicTypeSize](https://developer.apple.com/documentation/swiftui/dynamictypesize)
- [Apple · AnyLayout](https://developer.apple.com/documentation/swiftui/anylayout)
- [Apple · Accessibility fundamentals](https://developer.apple.com/documentation/swiftui/accessibility-fundamentals)
- [Apple · Accessible descriptions](https://developer.apple.com/documentation/swiftui/accessible-descriptions)
