---
title: "Layout으로 줄바꿈하는 태그 목록 만들기"
description: "SwiftUI Layout의 크기 제안과 배치 단계를 나누고, 자식 크기를 측정해 줄바꿈하는 태그 목록을 직접 구현합니다."
parent: SwiftUI
study_group: presentation
nav_order: 13
permalink: /swiftui/custom-layout/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [SwiftUI, Layout, UI]
---

# Layout으로 줄바꿈하는 태그 목록 만들기
{: .no_toc }

{% include article-toc.md %}

태그 다섯 개를 한 줄에 놓았는데 화면 너비가 줄었다고 하자. 남은 태그를 다음 줄로 내려야 한다. 각 태그는 글자가 차지하는 너비가 다르고, 줄마다 가장 높은 태그에 맞춰 다음 줄을 시작해야 한다.

SwiftUI의 `Layout`은 자식 뷰의 크기를 물어보고 위치를 정하는 프로토콜이다. iOS 16부터 사용할 수 있다. 여기서는 부모가 제안한 너비 안에서 태그를 왼쪽부터 채우고, 자리가 부족하면 줄을 바꾸는 `FlowLayout`을 만든다.

## 완성할 화면

**좁게**를 누르면 목록의 너비가 320포인트에서 160포인트로 바뀐다. 같은 태그들이 다음 줄로 내려간다. **넓게**를 누르면 원래 너비로 돌아온다.

새 SwiftUI App 프로젝트에 아래 코드를 `FlowLayout.swift`로 추가하고 앱 진입점의 `WindowGroup`에 `TagsView()`를 넣는다. 이 예제에서 레이아웃은 태그의 이상적인 크기를 보존한다. 부모가 제안한 너비보다 태그 하나가 길면 그 태그 한 개는 부모 너비 밖으로 나올 수 있다.

```swift
import SwiftUI

struct FlowLayout: Layout {
	var spacing: CGFloat = 8

	struct Plan {
		let size: CGSize
		let origins: [CGPoint]
	}

	func plan(sizes: [CGSize], width: CGFloat?) -> Plan {
		let largestWidth = sizes.map(\.width).max() ?? 0
		let limit = width.flatMap { $0.isFinite ? max(largestWidth, $0) : nil }
			?? sizes.reduce(0) { $0 + $1.width }
				+ CGFloat(max(0, sizes.count - 1)) * spacing
		var origins: [CGPoint] = []
		var x: CGFloat = 0
		var y: CGFloat = 0
		var rowHeight: CGFloat = 0
		var usedWidth: CGFloat = 0

		for size in sizes {
			if x > 0 && x + size.width > limit {
				x = 0
				y += rowHeight + spacing
				rowHeight = 0
			}
			origins.append(CGPoint(x: x, y: y))
			usedWidth = max(usedWidth, x + size.width)
			rowHeight = max(rowHeight, size.height)
			x += size.width + spacing
		}
		return Plan(
			size: CGSize(width: usedWidth, height: sizes.isEmpty ? 0 : y + rowHeight),
			origins: origins
		)
	}

	func sizeThatFits(
		proposal: ProposedViewSize,
		subviews: Subviews,
		cache: inout ()
	) -> CGSize {
		plan(sizes: subviews.map { $0.sizeThatFits(.unspecified) },
			 width: proposal.width).size
	}

	func placeSubviews(
		in bounds: CGRect,
		proposal: ProposedViewSize,
		subviews: Subviews,
		cache: inout ()
	) {
		let sizes = subviews.map { $0.sizeThatFits(.unspecified) }
		let result = plan(sizes: sizes, width: bounds.width)
		for index in subviews.indices {
			let point = result.origins[index]
			subviews[index].place(
				at: CGPoint(x: bounds.minX + point.x, y: bounds.minY + point.y),
				anchor: .topLeading,
				proposal: ProposedViewSize(sizes[index])
			)
		}
	}
}

struct TagsView: View {
	@State private var narrow = false
	private let tags = ["Swift", "SwiftUI", "UIKit", "Core Data", "Test"]

	var body: some View {
		VStack(alignment: .leading, spacing: 20) {
			Button(narrow ? "넓게" : "좁게") { narrow.toggle() }
			FlowLayout {
				ForEach(tags, id: \.self) { tag in
					Text(tag)
						.font(.body)
						.padding(.horizontal, 12)
						.padding(.vertical, 8)
						.background(.blue.opacity(0.15), in: Capsule())
						.accessibilityIdentifier(tag)
				}
			}
			.frame(width: narrow ? 160 : 320, alignment: .leading)
			.border(.gray)
			Spacer()
		}
		.padding()
	}
}
```

## 부모의 제안과 자식이 고른 크기

SwiftUI 부모는 자식에게 쓸 수 있는 크기를 **제안**한다. 자식은 그 제안을 받아 자신이 필요한 크기를 돌려준다.

`ProposedViewSize`의 `width`와 `height`는 옵셔널이다. `nil`은 그 방향의 크기를 지정하지 않았다는 뜻이다. `CGSize`의 0과 뜻이 다르다.

예제는 자식에게 `.unspecified`를 전달해 태그가 고른 이상적인 크기를 묻는다. 텍스트에 좌우 12포인트씩 패딩이 붙은 크기도 여기에 포함된다.

| 제안 | 예제가 처리하는 방법 |
| --- | --- |
| 유한한 너비 | 그 너비에서 줄바꿈을 계산한다 |
| 너비가 `nil` | 모든 태그를 한 줄에 놓는 데 필요한 너비를 계산한다 |
| 무한한 너비 | 한 줄에 놓는 너비로 바꿔 유한한 결과를 돌려준다 |
| 너비가 0 | 가장 넓은 태그 너비를 최소 너비로 삼아 줄을 계산한다 |
{: .compare}

{: .note }
레이아웃이 돌려주는 너비와 높이는 유한한 값이어야 한다. 제안이 무한하다는 이유로 결과에도 무한대를 돌려주면 화면에 놓을 실제 사각형을 만들 수 없다.

## 두 메서드가 같은 배치 규칙을 사용한다

`sizeThatFits`는 "이 자식들을 놓는 데 나는 이만큼 필요하다"고 답한다. `placeSubviews`는 최종적으로 받은 `bounds` 안에서 자식들을 실제로 배치한다.

두 곳에서 줄바꿈 규칙을 따로 쓰면 한쪽은 두 줄 높이를 보고하고 다른 쪽은 세 줄을 놓는 문제가 생긴다. 예제에서는 계산을 `plan(sizes:width:)`에 모았다. 결과에는 전체 크기와 각 자식의 시작점이 있다.

1. `sizeThatFits`는 자식들의 크기와 제안 너비로 계획을 만든다.
2. 반환된 크기를 바탕으로 SwiftUI가 실제 배치 영역을 정한다.
3. `placeSubviews`는 실제 `bounds.width`를 사용해 다시 계산한다.
4. 각 시작점에 `bounds.minX`와 `bounds.minY`를 더해 자식을 놓는다.
{: .steps}

`bounds`의 원점이 항상 `(0, 0)`이라고 가정하면, 부모 안에서 레이아웃이 이동했을 때 자식 위치가 어긋난다. `point`는 레이아웃 안의 상대 위치다.

## 줄을 바꾸는 조건을 따라가기

`x`는 다음 자식을 놓을 가로 좌표다. `rowHeight`는 현재 줄에서 가장 큰 높이다. 다음 태그까지 놓았을 때 `limit`을 넘고 현재 줄에 이미 태그가 있다면 다음 줄로 내려간다.

`x > 0` 조건이 필요한 이유도 여기 있다. 너비가 160인데 태그 하나가 200이라면, 빈 줄에서 줄만 바꿔서는 해결되지 않는다. 예제는 먼저 가장 넓은 태그의 너비까지 한 줄의 최소 너비를 늘린다. 그래도 첫 자식의 배치 전에 빈 줄을 추가하지 않도록 현재 줄에 자식이 있는지 확인한다.

계산이 끝난 뒤 높이는 `y + rowHeight`다. 마지막 줄 뒤에 불필요한 세로 간격을 더하지 않는다. 자식이 하나도 없으면 너비와 높이가 모두 0인 결과가 나온다.

`plan(sizes:width:)`이 태그 하나씩 처리하는 순서는 이렇다.

1. **준비** `limit`은 제안 너비와 가장 넓은 태그 너비 중 큰 값이고(너비가 `nil`이거나 무한하면 한 줄에 놓는 너비), `x`, `y`, `rowHeight`는 0에서 시작한다
2. **다음 태그를 놓으면 `limit`을 넘고 현재 줄에 이미 태그가 있나?**
   - 예: `x`를 0으로, `y`에 `rowHeight + spacing`을 더하고 `rowHeight`를 0으로 돌려 다음 줄로 내려간다
   - 아니오: 현재 줄에 이어서 놓는다
3. **시작점 기록** `(x, y)`를 저장하고 `rowHeight`를 현재 줄의 최대 높이로 갱신한 뒤 `x`에 태그 너비와 `spacing`을 더한다
4. **남은 태그가 있나?**
   - 있다: 2단계로 돌아간다
   - 아니오: 다음 단계로
5. **전체 크기** 너비는 사용한 최대 너비, 높이는 `y + rowHeight`. 자식이 없으면 0이다
{: .logic-flow data-title="FlowLayout이 줄을 바꾸는 흐름"}

계산에서 최소 너비를 가장 넓은 자식에 맞추는 이유는 보고한 크기와 배치 때의 너비를 일치시키기 위해서다. 너비 0으로 계산한 다음 실제 너비 80에서 다른 규칙으로 배치하면, 줄 개수가 달라져 보고한 높이와 실제 높이가 어긋날 수 있다.

## 자식을 측정한 크기로 배치하기

`place(at:anchor:proposal:)`의 `anchor`를 `.topLeading`으로 두면 전달한 점이 자식의 왼쪽 위를 가리킨다.

예제는 배치할 때 측정한 `CGSize`를 다시 제안한다. 이 태그는 `Text`와 패딩으로 이루어져 측정한 크기를 사용한다. 실제 프로젝트의 자식이 너비에 따라 여러 줄 텍스트로 바뀌어야 한다면 그 너비로 측정하는 규칙부터 바꿔야 한다.

이 레이아웃의 정의는 "태그의 크기는 유지하고 줄만 바꾼다"이다. 말줄임이나 태그 내부의 줄바꿈까지 필요하다면 허용할 최대 너비를 먼저 정하고, 같은 너비 제안으로 측정과 배치를 수행한다.

## 직접 확인한 동작

Xcode 27.2의 iPhone 17e 시뮬레이터, iOS 27.2에서 실행했다. UI 테스트는 다음 순서로 버튼을 눌렀다.

| 단계 | 확인한 결과 |
| --- | --- |
| 320포인트 | `Swift`와 `UIKit` 태그가 같은 줄에 있다 |
| **좁게** | `UIKit`이 `Swift` 아래 줄로 내려간다 |
| 남은 태그 | 마지막 `Test`도 화면에 남아 있다 |
| **넓게** | `Swift`와 `UIKit`이 다시 같은 줄에 있다 |
{: .compare}

순수 배치 함수에는 너비 0, 유한한 너비, 너비 생략, 무한대, 빈 목록을 넣어 결과가 유한한지도 확인했다. UI 테스트의 좌표 비교는 이 예제와 기본 글자 크기에 대한 결과다.

{: .question }
태그마다 높이가 다르다면 다음 줄의 `y`에는 어떤 값을 더해야 할까? 바로 앞 태그의 높이와 현재 줄의 최대 높이를 각각 써서 위치를 비교해 보자.

## 계산을 캐시할 시점

`cache: inout ()`는 이 예제가 별도 캐시를 사용하지 않는다는 뜻이다. 다섯 태그를 측정하는 예제에서는 측정 결과를 보관하는 코드를 추가하지 않았다.

자식이 많아 측정 비용이 실제 문제가 되면 `makeCache`와 `updateCache`로 크기를 보관하는 방식을 검토한다. 자식 내용, 글자 크기, 사용 가능한 너비가 달라지면 이전 계산을 언제 버릴지도 함께 정해야 한다. 캐시를 추가한 뒤에는 Instruments로 실제 시간이 줄었는지 확인한다.

## 이 예제에서 정한 범위

간격은 `spacing` 하나로 고정했다. SwiftUI 각 자식이 선호하는 간격을 반영하려면 `LayoutSubview.spacing`에서 이웃 뷰 사이의 거리를 계산할 수 있다.

배치 순서는 왼쪽부터다. 오른쪽에서 왼쪽으로 읽는 언어까지 지원하려면 앱의 `layoutDirection`과 배치 방향을 함께 설계하고 실제 언어 환경에서 확인한다.

## 정리

`Layout`에서는 필요한 크기를 답하는 단계와 실제 좌표를 주는 단계를 구현한다. 태그가 다음 줄로 넘어가는 규칙은 한 함수에서 계산하고, 측정과 배치가 같은 규칙을 사용하게 했다.

다음 글에서는 긴 목록에서 특정 ID의 항목을 찾아 화면 안으로 이동시킨다. [ScrollViewReader로 원하는 노트로 이동하기]({{ '/swiftui/scroll-control/' | relative_url }})

## 참고

- [Apple, Layout](https://developer.apple.com/documentation/swiftui/layout)
- [Apple, ProposedViewSize](https://developer.apple.com/documentation/swiftui/proposedviewsize)
- [Apple, LayoutSubview.sizeThatFits](https://developer.apple.com/documentation/swiftui/layoutsubview/sizethatfits(_:))
- [Apple, Composing custom layouts with SwiftUI](https://developer.apple.com/documentation/swiftui/composing-custom-layouts-with-swiftui)
