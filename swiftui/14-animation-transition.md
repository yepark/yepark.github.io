---
title: "SwiftUI 상태 변경에 애니메이션과 전환 적용하기"
description: "상세 영역을 펼치고 접는 화면으로 withAnimation, transition, 뷰 정체성의 관계를 확인합니다. 동작 줄이기 설정을 읽고 일반·축소 동작의 최종 상태를 검사합니다."
parent: SwiftUI
study_group: presentation
nav_order: 12
permalink: /swiftui/animation-transition/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [SwiftUI, Animation, Transition]
---

# SwiftUI 상태 변경에 애니메이션과 전환 적용하기
{: .no_toc }

{% include article-toc.md %}

배송 안내를 펼치면 화살표가 돌아가고 설명 영역이 나타나는 화면을 만들어 보자. 펼치기 버튼을 다시 누르면 화살표와 설명 영역이 처음 상태로 돌아간다.

화면이 기억할 값은 `expanded` 하나다. 펼쳐진 상태의 화살표 각도와 상세 영역의 존재 여부를 이 값으로 설명한다. 중간 각도와 투명도는 SwiftUI가 계산한다.

## 전체 예제 실행하기

SwiftUI iOS 앱에 `AnimationDemo.swift`를 만들고 아래 코드를 넣는다. 앱 시작 파일의 `WindowGroup`에 `AnimationDemo()`를 표시한다. 이 예제는 iOS 17 배포 대상으로 빌드했다.

```swift
import SwiftUI

struct AnimationDemo: View {
	@Environment(\.accessibilityReduceMotion) private var reduceMotion

	var body: some View {
		DisclosureCard(reduceMotion: reduceMotion)
	}
}

struct DisclosureCard: View {
	let reduceMotion: Bool
	@State private var expanded = false

	var body: some View {
		VStack(alignment: .leading, spacing: 20) {
			Button {
				withAnimation(reduceMotion ? nil : .easeInOut(duration: 0.35)) {
					expanded.toggle()
				}
			} label: {
				HStack {
					Text(expanded ? "상세 접기" : "상세 펼치기")
					Image(systemName: "chevron.down")
						.rotationEffect(.degrees(expanded ? 180 : 0))
				}
			}
			.accessibilityIdentifier("toggle-detail")
			.accessibilityValue(expanded ? "펼쳐짐" : "접힘")

			if expanded {
				VStack(alignment: .leading, spacing: 8) {
					Text("배송 안내").font(.headline)
					Text("오후 2시까지 주문하면 오늘 출발합니다.")
				}
				.padding()
				.frame(maxWidth: .infinity, alignment: .leading)
				.background(.blue.opacity(0.12), in: RoundedRectangle(cornerRadius: 12))
				.transition(.move(edge: .top).combined(with: .opacity))
				.accessibilityIdentifier("shipping-detail")
			}
			Spacer()
		}
		.padding()
	}
}
```

버튼의 화살표는 0도와 180도 사이를 회전한다. 안내 영역은 위쪽에서 이동하며 투명도가 함께 바뀐다. 둘 다 `expanded`를 바꾸는 같은 동작에 연결되어 있다.

## 상태와 화면의 목표값 정하기

`rotationEffect`에 주는 값은 현재 상태의 목표 각도다. 접힌 상태에서는 0도, 펼친 상태에서는 180도다. `expanded`가 바뀌면 `body`가 새 목표를 계산한다.

기본적인 상태 변경만으로도 SwiftUI는 새 화면을 그릴 수 있다. `withAnimation`은 그 변경을 처리할 애니메이션을 지정한다. 여기서는 `easeInOut(duration: 0.35)`로 시작과 끝을 천천히 움직인다. 0.35초는 설정한 시간이며 UI 테스트에서 측정한 렌더링 시간은 아니다.

한 번의 동작에서 바꾼 상태가 여러 시각 효과에 쓰이면 같은 애니메이션 처리에 들어간다. 예제의 회전과 상세 영역은 모두 버튼 동작 안의 `expanded.toggle()`에서 시작한다.

| 화면 부분 | 접힌 상태 | 펼친 상태 |
| --- | --- | --- |
| 화살표 | 0도 | 180도 |
| 버튼 문구 | 상세 펼치기 | 상세 접기 |
| 상세 뷰 | 계층에서 빠져 있음 | VStack 안에 있음 |
| 접근성 값 | 접힘 | 펼쳐짐 |
{: .compare}

버튼 문구의 두 문자열 사이에는 연속적인 숫자 값이 없다. 화살표의 각도처럼 모든 문자열 변화가 자동으로 중간 글자를 만들며 변하는 것은 아니다.

## 속성 변화와 뷰 삽입·제거 이해하기

화살표 `Image`는 계속 같은 위치에 남아 있다. `rotationEffect`의 숫자만 바뀐다. SwiftUI는 회전처럼 애니메이션으로 표현할 수 있는 값을 이전 값에서 목표값까지 이어 준다.

상세 `VStack`은 `if expanded` 안에 있다. 값이 false면 해당 분기의 뷰는 계층에서 빠진다. true면 새로 들어온다. 이 삽입과 제거에 적용할 효과가 `transition`이다.

예제는 `move(edge: .top)`과 `opacity`를 결합했다. 안내 영역이 위에서 제자리로 들어오면서 보이고, 제거될 때에는 반대 방향으로 사라진다. transition은 해당 분기에 선언해 둔다. 버튼 동작에는 그 전환을 사용할 애니메이션이 담긴다.

{: .tip }
같은 뷰의 숫자 속성을 바꾸는 장면은 이전 값과 새 값을 비교한다. 조건문으로 뷰를 넣거나 빼는 장면은 그 뷰가 등장하고 퇴장할 방법을 정한다. 두 상황을 코드에서 먼저 구분하면 어느 수정자를 둘지 판단할 수 있다.

## 뷰 정체성이 바뀌면 무엇이 달라질까

SwiftUI는 뷰의 정체성을 바탕으로 이전 뷰와 새 뷰의 관계를 정한다. 상태를 가진 하위 뷰가 조건 분기에서 제거되면 그 뷰의 수명도 끝난다. 다시 삽입되면 새 수명에서 상태를 시작한다.

이 예제의 상세 영역에는 자체 편집 상태가 없다. 편집 중인 텍스트가 들어간 상세 영역을 접었다가 다시 펼쳐도 내용을 유지해야 한다면 그 값의 소유자를 위로 올려야 한다. 펼치기 애니메이션을 붙였다는 이유로 제거된 뷰의 상태가 보존되는 것은 아니다.

매번 새 UUID를 `id`로 넣는 방식도 피한다. 목표 속성만 바꾸고 싶은데 매번 다른 뷰라고 선언하면 삽입·제거와 상태 초기화가 함께 일어난다. 목록이라면 데이터의 안정된 ID를 쓰고, 교체가 필요한 경우에만 정체성을 바꾼다. [뷰 정체성과 수명](/swiftui/identity-navigation/)

## 동작 줄이기 설정 반영하기

`@Environment`에서 읽은 `accessibilityReduceMotion`은 사용자의 동작 줄이기 설정이다. Apple은 이 설정이 켜졌을 때 큰 움직임을 피하도록 안내한다.

예제는 이 값이 true면 `withAnimation`에 nil을 넘긴다. 접힘과 펼침이라는 최종 상태는 같고, 상태 변경에 명시적인 애니메이션을 지정하지 않는다. 사용자가 상세 내용을 확인하는 기능은 계속 제공한다.

동작을 줄인 상태에서 안내 영역을 아예 표시하지 않으면 정보에 접근하는 기능까지 바뀐다. 움직임에 관한 설정이 어떤 정보를 숨길지 정하는 값으로 쓰이지 않도록 한다.

버튼을 한 번 눌렀을 때 예제가 거치는 순서를 모으면 이렇다.

1. **버튼 탭** 버튼 동작이 시작된다
2. **동작 줄이기가 켜져 있나?**
   - 예: `withAnimation`에 nil을 넘긴다. 최종 상태는 같다
   - 아니오: `easeInOut(duration: 0.35)`로 변경을 처리한다
3. **상태 변경** `expanded.toggle()`로 값 하나를 바꾸고 `body`가 새 목표를 계산한다
4. **바뀐 것이 같은 뷰의 속성인가, 뷰의 삽입·제거인가?**
   - 속성: 화살표의 `rotationEffect`처럼 이전 값에서 목표값까지 이어 준다
   - 삽입·제거: `if expanded` 분기의 상세 영역은 `transition`의 `move`와 `opacity`로 들어오고 나간다
5. **최종 상태** 화살표 각도, 버튼 문구, 상세 영역, 접근성 값이 `expanded`에 맞춰진다
{: .logic-flow data-title="펼치기 버튼이 애니메이션으로 이어지는 흐름"}

## 시스템 설정 읽기와 화면 동작 나누기

예제에는 `AnimationDemo`와 `DisclosureCard` 두 뷰가 있다. 첫 뷰가 시스템 설정을 읽고, 두 번째 뷰가 그 설정에 맞춰 화면을 그린다. 카드의 `reduceMotion`은 읽기 전용 입력이며, 펼침 상태 `expanded`는 카드가 소유한다.

이렇게 두면 카드가 읽는 값을 명확하게 확인할 수 있다. 시스템에서 값을 가져오는 경로와, 값을 받아 애니메이션을 선택하는 경로를 각각 점검한다. 테스트는 두 번째 경로에 true를 직접 전달했다.

실제 앱에서는 `AnimationDemo()`를 사용한다. 운영 코드에 특정 환경의 true나 false를 고정하면 사용자가 시스템에서 바꾼 선택을 화면이 따라갈 수 없다.

## 반복해서 누를 때에도 상태가 기준이다

버튼은 탭할 때마다 `expanded`를 반전한다. 화면이 이동 중일 때에도 다음 탭의 목표는 새 상태로 정해진다. 앱이 자체 타이머로 화살표의 중간 각도를 저장할 필요가 없다.

하지만 이 동작을 네트워크 요청과 연결하면 별도의 결정이 필요하다. 펼칠 때 조회를 시작하고 곧바로 접었다면, 완료 응답을 저장할지와 화면에서 보일지를 구분해야 한다. 조회의 취소는 [화면 작업 취소](/swiftui/task-id/)에서 다룬다.

애니메이션이 끝나기 전에 버튼을 막을지는 인터랙션의 목적에 따라 정한다. 이 화면은 펼침 상태를 즉시 바꿀 수 있게 둔다. 결제 같은 업무의 중복 요청을 막는 상태와, 장식적인 움직임의 실행 여부는 함께 묶지 않는다.

## 화면을 관찰할 때 볼 항목

화살표는 제자리에 있으면서 회전하는지 본다. 상세 영역이 나타날 때 다른 요소가 예상한 방향으로 재배치되는지 살핀다. 영역이 보이지 않을 때 화면의 빈 공간이 계속 남는지도 확인한다.

`transition`은 삽입·제거 효과를 정한다. 상세 영역을 항상 두고 투명도만 바꾸면 그 영역이 차지한 공간은 여전히 레이아웃에 참여한다. 이 예제의 `if`는 영역 자체를 계층에서 제거한다.

화살표와 안내 영역에 서로 다른 애니메이션 시간을 주고 싶다면 각 변화가 적용되는 뷰 범위를 다시 정해야 한다. 한 값을 여러 군데에서 쓰고 있다는 이유만으로 모든 화면 효과에 같은 설정을 강제할 필요는 없다.

## animation(value:)를 사용할 자리

Apple은 상태를 바꾸는 동작에 `withAnimation`을 쓰는 방법 외에, 뷰에 `animation(_:value:)`를 붙이는 방법도 제공한다. 후자는 지정한 값이 바뀔 때 그 뷰 범위에 애니메이션을 적용한다.

어느 코드를 쓰든 어떤 상태 변경이 어떤 화면 범위에 영향을 주는지 먼저 정한다. 한 동작에서 화살표와 상세 뷰를 함께 바꾸는 이 예제는 버튼 안에 애니메이션을 두었다. 여러 자식 뷰가 들어 있는 큰 컨테이너에 애니메이션을 넓게 적용하면 같은 갱신에서 다른 속성까지 영향을 받을 수 있다.

외부 요청의 응답을 기다리는 경우에는 기다리는 작업과 화면 상태 변경을 구분한다. 응답을 받은 다음 화면 상태를 바꾸는 시점에 애니메이션을 지정한다. 애니메이션 클로저는 네트워크 요청의 완료를 기다리는 수단으로 쓰지 않는다.

## 실제로 확인한 상태 변화

Xcode 27.2, iOS 27.2의 iPhone 18 Pro 시뮬레이터에서 UI 테스트를 실행했다. 기본 화면과 `DisclosureCard(reduceMotion: true)`를 직접 표시한 테스트 호스트에서 같은 순서를 확인했다.

| 순서 | 확인한 결과 |
| --- | --- |
| 앱 시작 | 배송 안내가 없고 버튼 값은 접힘 |
| 버튼 한 번 탭 | 배송 안내가 나타나고 버튼 값은 펼쳐짐 |
| 버튼 다시 탭 | 배송 안내가 사라지고 버튼 값은 접힘 |
{: .compare}

이 검사는 삽입·제거와 최종 접근성 값을 확인한다. 프레임별 위치와 투명도, 애니메이션의 실제 지속 시간은 측정하지 않았다. 테스트 호스트는 동작 줄이기 값을 카드에 직접 전달했다. 실제 앱은 `AnimationDemo`가 읽은 시스템 환경값을 카드에 전달한다.

시각적으로 확인할 때에는 시뮬레이터의 느린 애니메이션 기능을 사용해 어느 뷰가 이동하는지 관찰한다. 실제 기기에서는 빠르게 여러 번 누르는 경우와 동작 줄이기 설정에서도 펼치기 기능을 사용할 수 있는지 확인한다. 이 글의 UI 테스트는 빠른 연속 탭 중의 프레임을 관찰하는 범위까지 포함하지 않았다.

{: .question }
상세 영역의 `if expanded`를 없애고 항상 뷰를 남긴 채 opacity만 0으로 만들면, 레이아웃 공간과 뷰 상태는 어떻게 달라질까? 삽입·제거가 발생하는지를 기준으로 생각해 보자.

## 정리

하나의 상태가 목표 각도와 상세 뷰의 존재 여부를 정한다. `withAnimation`은 상태 변경에 애니메이션을 지정하고, `transition`은 뷰가 들어오고 나갈 때의 효과를 정한다. 뷰의 수명과 편집 상태 소유권은 따로 결정한다.

다음에는 컨테이너가 자식 뷰의 크기를 측정하고 위치를 직접 정하는 `Layout`으로 넘어간다. [직접 만드는 레이아웃](/swiftui/custom-layout/)

## 참고

- [Apple Animations](https://developer.apple.com/documentation/swiftui/animations)
- [Apple Animation](https://developer.apple.com/documentation/swiftui/animation)
- [Apple AnyTransition](https://developer.apple.com/documentation/swiftui/anytransition)
- [Apple accessibilityReduceMotion](https://developer.apple.com/documentation/swiftui/environmentvalues/accessibilityreducemotion)
- [Apple 애니메이션의 시간과 움직임 제어](https://developer.apple.com/documentation/swiftui/controlling-the-timing-and-movements-of-your-animations)
