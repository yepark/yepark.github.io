---
title: "DivKit 처음 시작하기: 플레이그라운드부터 이벤트 연결까지"
description: "DivKit 웹 플레이그라운드에서 JSON 카드를 만들고 iOS 앱에 띄운 뒤, 변수·템플릿·state와 버튼 이벤트를 하나씩 붙이는 과정을 실행 예제로 설명합니다. UIKit의 DivView에서 JSON 두 개를 바꿔 끼우는 짧은 예제도 부록으로 담았습니다."
parent: iOS
study_group: screens
nav_order: 4
permalink: /ios/divkit-playground-events/
date: 2026-12-15
last_modified_at: 2026-12-24
last_modified_date: 2026-12-24
seo:
  type: BlogPosting
tags: [Swift, SwiftUI, DivKit, SDUI]
redirect_from:
  - /ios/divkit/
---

# DivKit 처음 시작하기: 플레이그라운드부터 이벤트 연결까지
{: .no_toc }

{% include article-toc.md %}

DivKit은 화면을 JSON으로 적으면 그 JSON을 읽어 iOS, Android, 웹에 그려 주는 오픈소스 프레임워크다. 서버가 JSON을 바꿔 보내면 앱을 새로 배포하지 않고도 화면이 바뀐다. 이런 방식을 **서버 주도 UI**(Server-Driven UI)라고 부른다.

이 글에서는 작은 공부 기록 카드를 만든다. 먼저 설치 없이 웹 브라우저에서 JSON을 써 보고, 같은 JSON을 iOS 앱에 넣는다. 그다음 버튼, 입력칸, 앱으로 보내는 이벤트를 하나씩 붙인다.

<div style="display: flex; flex-wrap: wrap; gap: 1rem;">
  <figure style="flex: 1 1 15rem; margin: 0;">
    <img src="/assets/images/divkit/counter-done.png" alt="푼 문제 3 / 3과 목표를 채웠다는 문장, 버튼 두 개가 있는 카드" style="display: block; width: 100%;">
    <figcaption>버튼을 세 번 누른 카드</figcaption>
  </figure>
  <figure style="flex: 1 1 15rem; margin: 0;">
    <img src="/assets/images/divkit/memo.png" alt="메모 입력칸과 스위치가 있는 카드 아래에 앱이 받은 이벤트 두 줄이 보이는 화면" style="display: block; width: 100%;">
    <figcaption>카드가 보낸 이벤트를 앱이 받은 화면</figcaption>
  </figure>
</div>

예제는 **DivKit iOS 33.15.0**(2026년 12월 8일 배포)을 기준으로 2026년 12월 15일에 확인했다. Xcode 27.2와 iPhone 18 Pro 시뮬레이터(iOS 27.2)에서 실행했고, 실제 기기에서는 확인하지 않았다. UIKit에서 JSON 두 개를 바꿔 끼우는 가장 짧은 예제는 [부록](#부록-uikit에서-json-두-개를-바꿔-끼우기)에 있다.

## 1. DivKit이 맡는 일과 앱이 맡는 일


DivKit을 쓰면 일이 둘로 나뉜다.

- **JSON**: 카드 안에 무엇을 어떤 순서로 놓을지, 눌렀을 때 어떤 일이 일어날지 적는다. 주로 서버가 만든다.
- **앱**: 카드를 놓을 자리를 정하고, 로그인이나 화면 이동처럼 앱만 할 수 있는 일을 한다.

식당에 비유하면 JSON은 주문서고 DivKit은 주방이다. 주문서에는 주방이 아는 음식만 적을 수 있다. DivKit도 글자, 이미지, 목록처럼 자기가 아는 요소만 그린다.

같은 화면을 만드는 다른 방법과 비교하면 이렇다.

| 방법 | 화면을 바꾸려면 | 얻는 것 | 치르는 값 |
| --- | --- | --- | --- |
| SwiftUI | 앱을 새로 배포한다 | 컴파일러가 잘못을 잡아 주고 플랫폼 기능을 모두 쓴다 | 이미 설치된 앱의 화면은 배포 전까지 그대로다 |
| 직접 만든 JSON 형식 | 서버의 JSON을 바꾼다 | 우리 서비스에 필요한 만큼만 만든다 | 해석기, 버전 관리, 도구를 플랫폼마다 직접 만든다 |
| DivKit | 서버의 JSON을 바꾼다 | 해석기와 플레이그라운드가 이미 있고 여러 플랫폼이 같은 형식을 쓴다 | 라이브러리 크기, JSON 문법 학습, 플랫폼별 차이 확인이 따라온다 |
{: .compare}

내용과 배치가 자주 바뀌는 홈 배너, 안내 카드, 이벤트 목록에는 DivKit이 잘 맞는다. 설정이나 로그인처럼 잘 바뀌지 않고 앱 상태와 깊이 얽힌 화면은 SwiftUI로 만드는 편이 단순하다. 앱 전체를 바꿀 필요 없이 화면 속 카드 하나만 DivKit으로 그려도 된다.

## 2. 설치 없이 웹 플레이그라운드에서 첫 카드


[DivKit 웹 플레이그라운드](https://divkit.tech/playground)를 연다. 왼쪽은 JSON 편집기, 오른쪽은 결과 화면이다. 가입이나 로그인은 필요 없다.

편집기를 클릭하고 전체 선택(⌘A)한 뒤 아래 JSON을 붙여 넣는다.

```json
{
  "card": {
    "log_id": "study_card",
    "states": [
      {
        "state_id": 0,
        "div": {
          "type": "text",
          "text": "안녕, DivKit!",
          "font_size": 24,
          "margins": { "left": 16, "right": 16, "top": 16, "bottom": 16 }
        }
      }
    ]
  }
}
```

오른쪽에 **안녕, DivKit!**이 나타난다. `"text"`의 글자를 고치면 결과도 바로 바뀐다.

JSON은 바깥에서 안쪽으로 읽는다.

- `card`: 카드 하나다. 그릴 내용이 모두 이 안에 들어간다.
- `log_id`: 기록에 남길 카드 이름이다. 화면에는 나오지 않는다.
- `states`: 카드가 가질 수 있는 모습의 목록이다. 지금은 하나뿐이라 `state_id`에 `0`을 쓴다.
- `div`: 실제로 그릴 요소다. `type`으로 종류를 정한다. 여기서는 글자를 그리는 `text`다.
- `margins`: 요소 바깥의 여백이다.

DivKit에서는 이렇게 화면을 이루는 조각을 모두 **div**라고 부른다.

## 3. 같은 카드를 iOS 앱에 띄우기


### 패키지 추가

1. Xcode에서 iOS **App** 프로젝트를 만든다. 인터페이스는 **SwiftUI**, 최소 배포 버전은 **iOS 16.0**으로 정한다. DivKit 자체는 iOS 13.0부터 지원하지만, 아래 예제가 쓰는 `sizeThatFits`가 iOS 16부터 있다.
2. **File → Add Package Dependencies**에서 `https://github.com/divkit/divkit-ios.git`을 넣는다.
3. 버전 규칙은 **Exact Version**, 값은 `33.15.0`으로 정하고 `DivKit` 제품을 앱 타깃에 추가한다.
4. 앞의 JSON을 `card.json`으로 저장해 프로젝트에 넣고 앱 타깃의 **Target Membership**을 켠다.
{: .steps}

### 카드를 SwiftUI에 놓는 뷰

DivKit에서 카드를 그리는 기본 뷰는 UIKit의 `DivView`다. 이것을 SwiftUI에 놓는 `StudyCard.swift`를 만든다.

```swift
import DivKit
import SwiftUI
import VGSL

struct StudyCard: UIViewRepresentable {
	let components: DivKitComponents
	let source: DivViewSource

	func makeUIView(context: Context) -> StudyCardView {
		StudyCardView(components: components, source: source)
	}

	func updateUIView(_ view: StudyCardView, context: Context) {}

	func sizeThatFits(_ proposal: ProposedViewSize, uiView: StudyCardView, context: Context) -> CGSize? {
		uiView.fittingSize(proposal.replacingUnspecifiedDimensions(by: CGSize(width: CGFloat.infinity, height: .infinity)))
	}
}

final class StudyCardView: UIView {
	private let divView: DivView
	private var sizeObserver: Disposable?

	init(components: DivKitComponents, source: DivViewSource) {
		divView = DivView(divKitComponents: components)
		super.init(frame: .zero)
		addSubview(divView)
		sizeObserver = divView.addObserver { [weak self] _ in
			self?.invalidateIntrinsicContentSize()
		}
		Task { await divView.setSource(source) }
	}

	@available(*, unavailable)
	required init?(coder: NSCoder) { fatalError("init(coder:)를 쓰지 않는다") }

	func fittingSize(_ size: CGSize) -> CGSize? {
		divView.cardSize?.sizeFor(parentViewSize: size)
	}

	override func layoutSubviews() {
		super.layoutSubviews()
		divView.frame = bounds
		divView.onVisibleBoundsChanged(to: bounds)
	}
}
```

`StudyCardView`가 하는 일은 세 가지다.

1. 만들어질 때 **한 번만** `setSource`로 JSON을 넣는다.
2. 카드 크기가 바뀌면 `invalidateIntrinsicContentSize()`로 SwiftUI에 알린다. 글자가 늘거나 숨은 줄이 나타나면 높이를 다시 잰다.
3. 자리가 정해지면 `onVisibleBoundsChanged(to:)`로 화면에 보이는 영역을 알린다. 뒤에 나올 "보이면 실행하는 이벤트"가 이 정보를 쓴다.

{: .note }
DivKit에는 SwiftUI용 `DivHostingView`도 들어 있다. 내용이 바뀌지 않는 카드라면 `DivHostingView(divkitComponents:source:)` 한 줄로 충분하다. 다만 33.15.0에서 버튼으로 줄을 늘려 보니 처음 높이가 그대로 남아 [아래쪽이 잘렸다](#카드-아래쪽이-잘린다). 그래서 이 글에서는 크기 변화를 전달하는 뷰를 직접 만들었다.

### 앱 화면

이제 카드를 화면에 놓는다. 앱 시작 파일을 아래 코드로 바꾼다.

```swift
import DivKit
import SwiftUI

@main
struct StudyApp: App {
	var body: some Scene {
		WindowGroup {
			StudyScreen()
		}
	}
}

struct StudyScreen: View {
	@StateObject private var model = StudyModel(cardName: "card")

	var body: some View {
		VStack(alignment: .leading, spacing: 8) {
			StudyCard(components: model.components, source: model.source)
			Spacer(minLength: 0)
		}
	}
}

@MainActor
final class StudyModel: ObservableObject {
	let components = DivKitComponents()
	let source: DivViewSource

	init(cardName: String) {
		guard let file = Bundle.main.url(forResource: cardName, withExtension: "json"),
		      let data = try? Data(contentsOf: file) else {
			preconditionFailure("\(cardName).json의 Target Membership을 확인한다")
		}
		source = DivViewSource(kind: .data(data), cardId: DivCardID(rawValue: cardName))
	}
}
```

새 이름이 두 개 나온다.

- **`DivKitComponents`**는 변수 저장소, 이벤트 처리기처럼 카드가 쓰는 도구를 모아 둔 상자다. 화면을 다시 그릴 때마다 새로 만들면 카드의 상태가 사라지므로 `StudyModel`에 하나만 두고 계속 쓴다.
- **`DivViewSource`**는 JSON 데이터와 `cardId`를 묶는다. `cardId`는 앱이 카드를 구분하는 이름이다. JSON의 `log_id`와는 다르다.

실행하면 웹에서 본 글자가 앱에도 나온다.

## 4. 요소를 쌓아 카드 모양 만들기


글자 하나를 카드 모양으로 바꾸자. 여러 요소를 담을 때는 `container`를 쓴다. SwiftUI의 `VStack`과 `HStack`을 합친 것과 비슷하다.

- `"orientation": "vertical"`이면 `items`를 위에서 아래로, `"horizontal"`이면 옆으로 놓는다.
- `item_spacing`은 요소 사이 간격이다.
- `margins`는 바깥 여백, `paddings`는 안쪽 여백이다.
- `background`와 `border.corner_radius`로 배경색과 둥근 모서리를 준다.

```json
{
  "card": {
    "log_id": "study_card",
    "states": [
      {
        "state_id": 0,
        "div": {
          "type": "container",
          "orientation": "vertical",
          "item_spacing": 12,
          "margins": { "left": 16, "right": 16, "top": 16, "bottom": 16 },
          "paddings": { "left": 20, "right": 20, "top": 20, "bottom": 20 },
          "background": [{ "type": "solid", "color": "#EAF2FF" }],
          "border": { "corner_radius": 16 },
          "items": [
            {
              "type": "container",
              "orientation": "horizontal",
              "content_alignment_vertical": "center",
              "item_spacing": 12,
              "items": [
                {
                  "type": "image",
                  "image_url": "https://yepark.github.io/assets/images/apple-touch-icon.png",
                  "width": { "type": "fixed", "value": 44 },
                  "height": { "type": "fixed", "value": 44 },
                  "border": { "corner_radius": 10 },
                  "accessibility": { "mode": "exclude" }
                },
                {
                  "type": "text",
                  "text": "오늘의 공부",
                  "font_size": 22,
                  "font_weight": "bold",
                  "text_color": "#1F2937"
                }
              ]
            },
            {
              "type": "text",
              "text": "DivKit의 container, text, image를 배웠다.",
              "font_size": 16,
              "text_color": "#374151"
            }
          ]
        }
      }
    ]
  }
}
```

이 JSON을 플레이그라운드에 붙여 넣으면 아이콘과 제목이 옆으로 놓이고, 그 아래에 설명이 나온다.

![아이콘과 오늘의 공부라는 제목, 설명 한 줄이 있는 파란 카드](/assets/images/divkit/layout.png){: width="402" }

크기를 정하는 방법은 세 가지다.

| 값 | 뜻 | 기본으로 쓰이는 곳 |
| --- | --- | --- |
| `{ "type": "match_parent" }` | 부모가 주는 자리를 채운다 | `width` |
| `{ "type": "wrap_content" }` | 내용 크기에 맞춘다 | `height` |
| `{ "type": "fixed", "value": 44 }` | 정한 크기를 쓴다 | 직접 적을 때 |

가로로 놓은 요소의 기본 너비가 `match_parent`라는 점이 헷갈리기 쉽다. 가로 `container`에 글자와 스위치를 넣으면 둘이 자리를 나눠 갖는다. 스위치를 제 크기만큼만 두려면 `"width": { "type": "wrap_content" }`를 적는다.

자주 쓰는 요소는 `text`, `image`, `container`, `gallery`(스크롤 목록), `pager`(한 장씩 넘기기), `input`(입력칸), `switch`, `state`(모습 바꾸기)다. 전체 목록과 속성은 [공식 문서](https://divkit.tech/docs/en/concepts/layout)에서 찾는다.

## 5. 변수와 버튼으로 화면 바꾸기


지금까지는 그림처럼 멈춘 화면이었다. 버튼을 누르면 푼 문제 수가 올라가는 카드를 만들자. 필요한 것은 변수, 표현식, 액션이다.

### 변수 선언

`card` 바로 아래에 변수를 적는다.

```json
"variables": [
  { "name": "solved", "type": "integer", "value": 0 },
  { "name": "goal", "type": "integer", "value": 3 }
]
```

변수 종류에는 `string`, `integer`, `number`, `boolean`, `color`, `url`, `dict`, `array`가 있다.

### 표현식으로 읽기

`@{ }` 안에 적은 내용을 **표현식**이라고 한다. DivKit이 계산해서 결과로 바꾼다.

```json
{
  "type": "text",
  "text": "푼 문제 @{solved} / @{goal}",
  "text_color": "@{solved >= goal ? toColor('#15803D') : toColor('#1F2937')}"
}
```

`조건 ? 참일 때 : 거짓일 때`는 Swift의 삼항 연산자와 같다. 변수가 바뀌면 그 변수를 읽는 표현식이 다시 계산된다. 화면을 새로 그리라고 따로 부르지 않는다. SwiftUI의 `@State`와 같은 생각이다.

요소를 숨길 때도 표현식을 쓴다.

```json
"visibility": "@{solved >= goal ? 'visible' : 'gone'}"
```

`gone`은 자리까지 없애고, `invisible`은 자리를 남긴 채 보이지 않게 한다.

### 액션으로 바꾸기

눌렀을 때 할 일은 `actions`에 적는다. 이것을 **액션**이라고 한다.

```json
"actions": [
  {
    "log_id": "solve",
    "typed": {
      "type": "set_variable",
      "variable_name": "solved",
      "value": { "type": "integer", "value": "@{solved + 1}" }
    }
  }
]
```

같은 일을 주소 모양으로도 적을 수 있다.

```json
"actions": [
  { "log_id": "reset", "url": "div-action://set_variable?name=solved&value=0" }
]
```

`div-action://`으로 시작하는 주소는 인터넷 주소가 아니라 DivKit에 내리는 명령이다. `typed`는 값의 종류가 분명하고 긴 글자나 특수 문자를 주소에 맞게 바꾸지 않아도 된다. 새로 쓸 때는 `typed`를 고르고, `url` 방식은 이미 있는 JSON을 읽을 수 있을 만큼 알아 둔다.

## 6. 템플릿으로 되풀이 줄이기


버튼을 두 개 만들면 글자 크기, 배경, 여백을 두 번 적게 된다. **템플릿**은 이런 모양에 이름을 붙여 다시 쓰는 기능이다.

```json
"templates": {
  "action_button": {
    "type": "text",
    "font_size": 16,
    "text_color": "#FFFFFF",
    "background": [{ "type": "solid", "color": "#1D4ED8" }],
    "$text": "title",
    "$actions": "on_tap"
  }
}
```

`$`로 시작하는 줄이 빈칸이다. `"$text": "title"`은 "`text` 자리에 `title`로 받은 값을 넣는다"는 뜻이다. 쓰는 쪽은 템플릿 이름을 `type`에 적고 빈칸만 채운다.

```json
{
  "type": "action_button",
  "title": "처음부터",
  "on_tap": [
    { "log_id": "reset", "url": "div-action://set_variable?name=solved&value=0" }
  ]
}
```

템플릿에 있는 값도 쓰는 쪽에서 다시 적으면 바뀐다. 아래 전체 예제에서 "처음부터" 버튼은 배경색만 회색으로 바꾼다. `templates`는 `card` 안이 아니라 **옆**에 둔다.

변수, 버튼, 템플릿을 모두 넣은 JSON이다.

<details markdown="1">
<summary>버튼이 있는 카드 전체 JSON</summary>

```json
{
  "templates": {
    "action_button": {
      "type": "text",
      "width": { "type": "match_parent", "weight": 1 },
      "font_size": 16,
      "font_weight": "medium",
      "text_alignment_horizontal": "center",
      "text_color": "#FFFFFF",
      "paddings": { "left": 12, "right": 12, "top": 12, "bottom": 12 },
      "background": [{ "type": "solid", "color": "#1D4ED8" }],
      "border": { "corner_radius": 12 },
      "accessibility": { "type": "button" },
      "$text": "title",
      "$actions": "on_tap"
    }
  },
  "card": {
    "log_id": "study_card",
    "variables": [
      { "name": "solved", "type": "integer", "value": 0 },
      { "name": "goal", "type": "integer", "value": 3 }
    ],
    "states": [
      {
        "state_id": 0,
        "div": {
          "type": "container",
          "orientation": "vertical",
          "item_spacing": 12,
          "margins": { "left": 16, "right": 16, "top": 16, "bottom": 16 },
          "paddings": { "left": 20, "right": 20, "top": 20, "bottom": 20 },
          "background": [{ "type": "solid", "color": "#EAF2FF" }],
          "border": { "corner_radius": 16 },
          "items": [
            {
              "type": "text",
              "id": "progress",
              "text": "푼 문제 @{solved} / @{goal}",
              "font_size": 22,
              "font_weight": "bold",
              "text_color": "@{solved >= goal ? toColor('#15803D') : toColor('#1F2937')}"
            },
            {
              "type": "text",
              "text": "목표를 채웠다!",
              "font_size": 16,
              "text_color": "#15803D",
              "visibility": "@{solved >= goal ? 'visible' : 'gone'}"
            },
            {
              "type": "container",
              "orientation": "horizontal",
              "item_spacing": 8,
              "items": [
                {
                  "type": "action_button",
                  "title": "한 문제 풀었다",
                  "on_tap": [
                    {
                      "log_id": "solve",
                      "typed": {
                        "type": "set_variable",
                        "variable_name": "solved",
                        "value": { "type": "integer", "value": "@{solved + 1}" }
                      }
                    }
                  ]
                },
                {
                  "type": "action_button",
                  "title": "처음부터",
                  "background": [{ "type": "solid", "color": "#4B5563" }],
                  "on_tap": [
                    {
                      "log_id": "reset",
                      "url": "div-action://set_variable?name=solved&value=0"
                    }
                  ]
                }
              ]
            }
          ]
        }
      }
    ]
  }
}
```

</details>

플레이그라운드에 붙여 넣고 **한 문제 풀었다**를 세 번 누른다. 숫자가 `3 / 3`이 되면 글자가 초록색으로 바뀌고 숨어 있던 문장이 나타난다. Swift 코드는 한 줄도 쓰지 않았다.

![왼쪽 편집기에 카드 JSON, 오른쪽 결과에 푼 문제 3 / 3이 보이는 웹 플레이그라운드](/assets/images/divkit/playground-counter.png)

## 7. state로 모습 바꾸기


변수는 값 하나를 바꾼다. 카드의 한 부분을 통째로 다른 모습으로 바꿀 때는 `state` 요소를 쓴다. 안에 여러 모습을 적어 두면 그중 하나만 보여 준다.

```json
{
  "card": {
    "log_id": "study_card",
    "states": [
      {
        "state_id": 0,
        "div": {
          "type": "state",
          "id": "detail",
          "default_state_id": "closed",
          "margins": { "left": 16, "right": 16, "top": 16, "bottom": 16 },
          "paddings": { "left": 20, "right": 20, "top": 20, "bottom": 20 },
          "background": [{ "type": "solid", "color": "#EAF2FF" }],
          "border": { "corner_radius": 16 },
          "states": [
            {
              "state_id": "closed",
              "div": {
                "type": "text",
                "text": "자세히 보기",
                "font_size": 16,
                "text_color": "#1D4ED8",
                "actions": [
                  {
                    "log_id": "open_detail",
                    "typed": { "type": "set_state", "state_id": "0/detail/opened" }
                  }
                ]
              }
            },
            {
              "state_id": "opened",
              "div": {
                "type": "container",
                "orientation": "vertical",
                "item_spacing": 12,
                "items": [
                  {
                    "type": "text",
                    "id": "detail_text",
                    "text": "state는 여러 모습 가운데 하나만 보여 준다.",
                    "font_size": 16,
                    "text_color": "#1F2937",
                    "transition_in": { "type": "fade", "duration": 300 },
                    "transition_triggers": ["state_change"]
                  },
                  {
                    "type": "text",
                    "text": "접기",
                    "font_size": 16,
                    "text_color": "#1D4ED8",
                    "actions": [
                      {
                        "log_id": "close_detail",
                        "typed": { "type": "set_state", "state_id": "0/detail/closed" }
                      }
                    ]
                  }
                ]
              }
            }
          ]
        }
      }
    ]
  }
}
```

`set_state`의 `state_id`는 **찾아가는 길**이다.

`0/detail/opened` = 카드의 `state_id` / `state` 요소의 `id` / 보여 줄 모습의 `state_id`

`transition_in`은 나타날 때의 애니메이션이다. 여기서는 0.3초 동안 서서히 나타난다(`fade`). 애니메이션을 줄 요소에는 `id`가 있어야 한다. DivKit이 바뀌기 전과 뒤의 요소를 `id`로 짝짓기 때문이다.

<div style="display: flex; flex-wrap: wrap; gap: 1rem;">
  <figure style="flex: 1 1 15rem; margin: 0;">
    <img src="/assets/images/divkit/state-closed.png" alt="자세히 보기 한 줄만 있는 카드" style="display: block; width: 100%;">
    <figcaption>closed</figcaption>
  </figure>
  <figure style="flex: 1 1 15rem; margin: 0;">
    <img src="/assets/images/divkit/state-opened.png" alt="설명 문장과 접기 버튼이 나타난 카드" style="display: block; width: 100%;">
    <figcaption>opened</figcaption>
  </figure>
</div>

## 8. 입력칸과 스위치


`input`과 `switch`는 변수와 **양쪽으로** 이어진다. 사용자가 글자를 넣으면 변수가 바뀌고, 변수를 바꾸면 입력칸의 글자도 바뀐다. SwiftUI의 `$memo` 바인딩과 같은 관계다.

```json
{
  "type": "input",
  "id": "memo_input",
  "text_variable": "memo",
  "hint_text": "오늘 배운 것 한 줄",
  "accessibility": { "description": "오늘 배운 것" }
}
```

`text_variable`에는 `@{memo}`가 아니라 변수 **이름**만 적는다. 값을 읽어 오는 것이 아니라 어느 변수와 이을지 알려 주는 자리이기 때문이다. 스위치는 `is_on_variable`에 `boolean` 변수 이름을 적는다. `accessibility`의 `description`은 화면을 읽어 주는 VoiceOver가 쓸 입력칸 이름이다.

같은 `memo`를 다른 곳에서도 읽을 수 있다. `"@{len(memo)}글자"`는 입력하는 동안 글자 수를 보여 준다.

## 9. 카드의 이벤트를 앱으로 보내기


변수와 state는 카드 안에서 끝난다. 메모를 저장하거나 다른 화면으로 가는 일은 앱이 해야 한다. 카드가 앱을 부르는 길은 두 가지다.

| JSON | 앱이 받는 곳 | 알맞은 일 |
| --- | --- | --- |
| `"typed": { "type": "custom" }`과 `payload` | `DivCustomActionHandling` | 저장, 장바구니 담기처럼 이름을 붙인 동작 |
| `"url": "study://..."` | `DivUrlHandler` | 화면 이동, 링크 열기 |

### JSON 쪽

저장 버튼에는 `custom` 액션을, 아래 링크에는 주소를 단다.

```json
"actions": [
  {
    "log_id": "save_memo",
    "is_enabled": "@{memo != ''}",
    "typed": { "type": "custom" },
    "payload": { "name": "save_memo" }
  }
]
```

```json
"actions": [
  { "log_id": "open_memos", "url": "study://memos?sort=latest&share=@{share}" }
]
```

`is_enabled`가 거짓이면 눌러도 실행되지 않는다. 메모가 비었을 때 저장을 막는 데 썼다. `payload`는 앱에 함께 보낼 값이다. 안의 이름은 우리가 정한다.

<details markdown="1">
<summary>메모 카드 전체 JSON (memo.json)</summary>

```json
{
  "card": {
    "log_id": "study_card",
    "variables": [
      { "name": "memo", "type": "string", "value": "" },
      { "name": "share", "type": "boolean", "value": false }
    ],
    "states": [
      {
        "state_id": 0,
        "div": {
          "type": "container",
          "orientation": "vertical",
          "item_spacing": 12,
          "margins": { "left": 16, "right": 16, "top": 16, "bottom": 16 },
          "paddings": { "left": 20, "right": 20, "top": 20, "bottom": 20 },
          "background": [{ "type": "solid", "color": "#EAF2FF" }],
          "border": { "corner_radius": 16 },
          "items": [
            {
              "type": "input",
              "id": "memo_input",
              "text_variable": "memo",
              "hint_text": "오늘 배운 것 한 줄",
              "keyboard_type": "single_line_text",
              "accessibility": { "description": "오늘 배운 것" },
              "font_size": 16,
              "paddings": { "left": 12, "right": 12, "top": 12, "bottom": 12 },
              "background": [{ "type": "solid", "color": "#FFFFFF" }],
              "border": { "corner_radius": 10 }
            },
            {
              "type": "text",
              "id": "memo_length",
              "text": "@{len(memo)}글자",
              "font_size": 14,
              "text_color": "#4B5563"
            },
            {
              "type": "container",
              "orientation": "horizontal",
              "content_alignment_vertical": "center",
              "items": [
                { "type": "text", "text": "친구에게 공개", "font_size": 16, "text_color": "#1F2937" },
                {
                  "type": "switch",
                  "id": "share_switch",
                  "is_on_variable": "share",
                  "width": { "type": "wrap_content" },
                  "accessibility": { "description": "친구에게 공개" }
                }
              ]
            },
            {
              "type": "text",
              "id": "save_button",
              "text": "저장",
              "font_size": 16,
              "font_weight": "medium",
              "text_alignment_horizontal": "center",
              "text_color": "#FFFFFF",
              "alpha": "@{memo == '' ? 0.4 : 1.0}",
              "paddings": { "left": 12, "right": 12, "top": 12, "bottom": 12 },
              "background": [{ "type": "solid", "color": "#1D4ED8" }],
              "border": { "corner_radius": 12 },
              "accessibility": { "type": "button" },
              "actions": [
                {
                  "log_id": "save_memo",
                  "is_enabled": "@{memo != ''}",
                  "typed": { "type": "custom" },
                  "payload": { "name": "save_memo" }
                }
              ]
            },
            {
              "type": "text",
              "id": "open_link",
              "text": "지난 메모 보기",
              "font_size": 16,
              "text_alignment_horizontal": "center",
              "text_color": "#1D4ED8",
              "actions": [
                { "log_id": "open_memos", "url": "study://memos?sort=latest&share=@{share}" }
              ]
            }
          ]
        }
      }
    ]
  }
}
```

</details>

### Swift 쪽

두 길을 받는 `StudyHandlers.swift`를 만든다.

```swift
import DivKit
import Foundation

/// "study"로 시작하는 주소만 받는다.
final class StudyUrlHandler: DivUrlHandler {
	var onOpen: ((URL) -> Void)?

	func handle(_ url: URL, info: DivActionInfo, sender: AnyObject?) {
		guard url.scheme == "study" else { return }
		onOpen?(url)
	}
}

/// "typed": { "type": "custom" } 액션을 받는다.
final class StudyActionHandler: DivCustomActionHandling {
	var onAction: ((_ name: String, _ payload: DivDictionary, _ cardId: DivCardID) -> Void)?

	func handle(payload: DivDictionary, context: DivActionHandlingContext, sender: AnyObject?) {
		guard let name = payload["name"] as? String else { return }
		onAction?(name, payload, context.cardId)
	}
}
```

`StudyUrlHandler`는 `study`로 시작하는 주소만 받는다. 서버에서 온 주소를 검사 없이 여는 것은 위험하다. 앱이 아는 것만 골라 받는다.

이제 `StudyModel`을 별도 파일로 옮기면서 두 처리기를 `DivKitComponents`에 넣는다. 3절에서 만든 `StudyModel`은 지운다.

```swift
import DivKit
import SwiftUI

@MainActor
final class StudyModel: ObservableObject {
	@Published private(set) var log: [String] = []

	let components: DivKitComponents
	let source: DivViewSource

	init(cardName: String) {
		guard let file = Bundle.main.url(forResource: cardName, withExtension: "json"),
		      let data = try? Data(contentsOf: file) else {
			preconditionFailure("\(cardName).json의 Target Membership을 확인한다")
		}
		let urlHandler = StudyUrlHandler()
		let actionHandler = StudyActionHandler()
		components = DivKitComponents(customActionHandler: actionHandler, urlHandler: urlHandler)
		source = DivViewSource(kind: .data(data), cardId: DivCardID(rawValue: cardName))

		urlHandler.onOpen = { [weak self] url in
			self?.log.append("주소: \(url.absoluteString)")
		}
		actionHandler.onAction = { [weak self] name, payload, cardId in
			self?.handle(name: name, cardId: cardId)
		}
	}

	private func handle(name: String, cardId: DivCardID) {
		switch name {
		case "save_memo":
			let memo: String = components.variablesStorage.getVariableValue(cardId: cardId, name: "memo") ?? ""
			log.append("저장: \(memo)")
		default:
			break
		}
	}
}
```

마지막으로 `StudyScreen`을 바꿔 앱이 받은 이벤트를 카드 아래에 보여 준다.

```swift
import SwiftUI

struct StudyScreen: View {
	@StateObject private var model = StudyModel(cardName: "memo")

	var body: some View {
		VStack(alignment: .leading, spacing: 8) {
			StudyCard(components: model.components, source: model.source)
			ForEach(Array(model.log.enumerated()), id: \.offset) { _, line in
				Text(line)
					.font(.footnote.monospaced())
					.padding(.horizontal, 20)
			}
			Spacer(minLength: 0)
		}
	}
}
```

메모에 `state`를 넣고 **저장**과 **지난 메모 보기**를 차례로 누르면 화면에 이렇게 남는다.

```
저장: state
주소: study://memos?sort=latest&share=true
```

이벤트가 지나간 길을 그리면 이렇다.

```mermaid
flowchart LR
    U[사용자가 누름] --> A{액션}
    A -- "set_variable, set_state" --> D[DivKit이 카드를 바꿈]
    A -- "custom + payload" --> C[StudyActionHandler]
    A -- "study:// 주소" --> L[StudyUrlHandler]
    C --> M[StudyModel]
    L --> M
```

{: .warning }
메모 값을 `"payload": { "memo": "@{memo}" }`로 보내고 싶어진다. iOS 33.15.0에서 실행해 보니 값이 바뀌지 않고 `@{memo}`라는 글자가 그대로 왔다. 그래서 위 코드는 `payload`에서 동작 이름만 읽고, 메모 값은 `variablesStorage.getVariableValue(cardId:name:)`로 읽는다. 주소(`url`) 안의 표현식은 계산된 뒤에 온다.

## 10. 플레이그라운드를 더 잘 쓰기


### 오류 찾기

변수 이름 `solved`를 `sovled`로 잘못 적어 보았다. 결과 화면 아래의 **Errors**에 개수가 나타나고, 누르면 까닭과 자리가 나온다.

![Errors (1) 아래에 Variable 'sovled' is missing이라는 메시지가 보이는 플레이그라운드](/assets/images/divkit/playground-error.png)

`path=0/container/0/text`는 "0번 state의 container 안 0번째 요소인 text"라는 뜻이다.

직접 틀려 보며 확인한 결과는 이렇다.

| 잘못 | 플레이그라운드 | iOS 앱 |
| --- | --- | --- |
| 없는 변수를 읽음 | 글자가 비고 Errors에 나온다 | `@{sovled}`가 글자 그대로 보인다 |
| `"font_size": "크게"` | 기본 크기로 그리고, Errors에는 나오지 않는다. 편집기에 노란 밑줄이 생긴다 | 기본 크기로 그리고 오류를 보고한다 |
| 쉼표를 빠뜨림 | 화면이 비고 `Missing card`가 나온다 | 화면이 비고 `Invalid JSON`을 보고한다 |
{: .compare}

편집기의 노란 밑줄은 형식 검사가 보내는 경고다. 우리가 만든 템플릿 이름(`action_button`)에도 생기므로 밑줄이 있다고 모두 잘못은 아니다.

### 구조 보기와 화면 크기

- **Structure**를 누르면 요소가 나무 모양으로 나온다. 어느 `container`가 무엇을 감싸는지 볼 때 쓴다.
- 결과 위의 `360x640`을 누르면 다른 화면 크기를 고른다.
- `LTR`을 `RTL`로 바꾸면 아랍어처럼 오른쪽에서 시작하는 배치를 확인한다.
- **Samples**에는 공식 예제가 있고, **Visual editor**에서는 요소를 끌어다 놓아 JSON을 만든다.

웹 결과와 iOS 결과가 늘 같지는 않다. 요소마다 지원하는 플랫폼은 **Platforms support** 메뉴에서 확인하고, 마지막 확인은 앱에서 한다.

### 공유하기

**Share**를 누르면 "원본을 임시로 저장하며 영원히 남지 않는다"는 안내가 먼저 나온다. **Okay, I get it**을 누르면 JSON이 DivKit 쪽 서버에 올라가고 편집 주소, JSON 주소, QR 코드를 받는다. 공개되면 안 되는 내용이나 사용자 정보가 든 JSON은 올리지 않는다. 이 글에서는 안내가 나오는 데까지만 실행했고, 그 뒤의 내용은 [공개된 사이트 코드](https://github.com/divkit/divkit/tree/main/site)로 확인했다.

### iPhone에서 보기

iOS용 플레이그라운드 앱도 있다. App Store에서 받는 앱이 아니라 [공식 저장소](https://github.com/divkit/divkit)를 받아 `client/ios/DivKit.xcodeproj`의 `DivKitPlayground` 스킴을 직접 빌드한다. 앱에는 예제 목록, JSON 주소를 넣고 **load json**으로 여는 화면, 설정의 QR 스캐너가 있다. 웹의 Share에서 받은 JSON 주소나 QR을 여기서 연다.

이 글에서는 이 앱을 빌드하지 않았다. 화면과 버튼 이름은 33.15.0 소스에서 확인했다. 소스에는 웹 플레이그라운드와 이어지는 **web preview** 버튼도 있지만, 지금 사이트 코드에는 짝이 되는 화면이 꺼져 있다. JSON 주소나 QR로 여는 방법을 쓴다.

## 11. 처음에 자주 막히는 곳


### 카드 아래쪽이 잘린다

첫 번째는 `DivHostingView`, 두 번째는 3절의 `StudyCard`로 같은 JSON을 그린 화면이다. 버튼을 세 번 눌러 문장이 한 줄 늘어난 뒤다.

<div style="display: flex; flex-wrap: wrap; gap: 1rem;">
  <figure style="flex: 1 1 15rem; margin: 0;">
    <img src="/assets/images/divkit/counter-clipped.png" alt="문장이 늘어난 뒤 카드 아래의 버튼이 잘린 화면" style="display: block; width: 100%;">
    <figcaption>DivHostingView: 처음 높이가 남아 있다</figcaption>
  </figure>
  <figure style="flex: 1 1 15rem; margin: 0;">
    <img src="/assets/images/divkit/counter-done.png" alt="늘어난 높이에 맞춰 버튼까지 모두 보이는 화면" style="display: block; width: 100%;">
    <figcaption>StudyCard: 높이가 함께 늘어난다</figcaption>
  </figure>
</div>

SwiftUI에 놓은 카드가 커질 수 있다면 크기가 바뀐 사실을 SwiftUI에 알려야 한다. `StudyCardView`의 `addObserver`가 그 일을 한다.

### 앱이 멈춘 것처럼 느려진다

`DivHostingView`는 SwiftUI가 `body`를 다시 계산할 때마다 새로 만들어지고, 그때마다 JSON을 다시 넣는다. 카드가 보낸 이벤트를 앱이 `@Published`에 기록하면 `body`가 다시 계산된다. 이벤트가 카드를 다시 넣을 때마다 실행되는 종류(다음 글의 트리거)라면 서로를 끝없이 부른다. 예제를 만들다가 실제로 이 고리에 걸려 CPU를 모두 쓰는 것을 확인했다. `StudyCardView`처럼 JSON을 **한 번만** 넣으면 고리가 끊긴다.

### JSON을 바꿨는데 화면이 그대로다

`StudyCard`는 처음 받은 JSON만 쓴다. 새 JSON을 보여 주려면 SwiftUI에서 `.id()` 값을 바꿔 뷰를 새로 만든다. `DivHostingView`도 33.15.0에서는 `source`만 바꿨을 때 화면이 그대로였고 `.id()`를 바꾸면 새 카드가 나왔다.

```swift
StudyCard(components: components, source: source)
	.id(version)
```

이때 `cardId`가 같으면 **변수 값은 예전 값이 남는다**. 새 JSON의 `"value": 100`은 무시된다. 처음부터 다시 시작하려면 `cardId`를 바꾸거나 `components.reset(cardId:)`를 먼저 부른다.

### 눌러도 앱에 이벤트가 오지 않는다

- `custom` 액션에 `payload`가 없으면 iOS에서는 처리기가 불리지 않는다.
- `div-action://set_vairable`처럼 명령 이름을 잘못 쓰면 오류가 나지 않고 앱의 `DivUrlHandler`로 넘어온다. 예제의 처리기는 모르는 주소를 버리므로 아무 일도 없는 것처럼 보인다.
- `is_enabled`가 거짓인지 본다.

## 부록: UIKit에서 JSON 두 개를 바꿔 끼우기

이 부록의 예제는 DivKit iOS 33.14.0에서 실행했다. 33.15.0에서는 다시 실행하지 않았다. 예제가 쓰는 `DivView`의 `setSource`는 두 버전의 소스가 같다. [33.14.0과 33.15.0 비교](https://github.com/divkit/divkit-ios/compare/33.14.0...33.15.0)

### 카드 JSON 만들기


`card.json`을 프로젝트에 추가하고 앱 타깃의 **Target Membership**을 켠다. 아래 코드에서 `card.states[0].div`가 화면에 놓일 첫 요소다.

```json
{
  "card": {
    "log_id": "daily_note",
    "states": [{
      "state_id": 0,
      "div": {
        "type": "container",
        "orientation": "vertical",
        "paddings": { "left": 16, "right": 16, "top": 16, "bottom": 16 },
        "background": [{ "type": "solid", "color": "#EAF2FF" }],
        "items": [
          { "type": "text", "text": "오늘의 개발 노트", "font_size": 22 },
          { "type": "text", "text": "Swift로 DivKit 카드 그리기", "font_size": 16 }
        ]
      }
    }]
  }
}
```

- `log_id`는 카드의 로그에 쓰는 이름이다. `state_id`는 카드 안에서 상태를 구분하는 숫자다. 여기서는 상태 하나에 `0`을 쓴다.
- `container`는 여러 요소를 담는다. `orientation`을 `vertical`로 두면 `items`에 적은 순서대로 위에서 아래로 쌓인다.
- `text`는 화면에 글자를 표시한다. `background`와 `paddings`는 두 줄을 감싼 컨테이너에 적용된다.

`card.json`을 `card-next.json`으로 복제해 앱 타깃에 추가한다. 두 번째 파일에서 배경색을 `#EAF7ED`로, 두 문장을 차례로 `다음 개발 노트`와 `JSON을 바꿔 같은 뷰에 표시하기`로 바꾼다.

### UIKit에서 DivView 만들기


`DivCardViewController.swift`를 추가한다. 카드 아래의 버튼은 앱이 만든 `UIButton`이다. 버튼을 누르면 앱이 다른 파일을 읽고 같은 `DivView`에 넘긴다.

```swift
import DivKit
import UIKit

final class DivCardViewController: UIViewController {
	private let components = DivKitComponents()
	private lazy var divView = DivView(divKitComponents: components)
	private lazy var updateButton: UIButton = {
		let button = UIButton(type: .system)
		button.setTitle("다음 카드 불러오기", for: .normal)
		button.addTarget(self, action: #selector(showNextCard), for: .touchUpInside)
		return button
	}()

	override func viewDidLoad() {
		super.viewDidLoad()
		view.backgroundColor = .systemBackground

		let stack = UIStackView(arrangedSubviews: [divView, updateButton])
		stack.axis = .vertical
		stack.spacing = 16
		stack.translatesAutoresizingMaskIntoConstraints = false
		view.addSubview(stack)

		let safeArea = view.safeAreaLayoutGuide
		NSLayoutConstraint.activate([
			stack.topAnchor.constraint(equalTo: safeArea.topAnchor, constant: 24),
			stack.leadingAnchor.constraint(equalTo: safeArea.leadingAnchor, constant: 20),
			stack.trailingAnchor.constraint(equalTo: safeArea.trailingAnchor, constant: -20),
			divView.heightAnchor.constraint(equalToConstant: 132)
		])
		showCard(named: "card")
	}

	@objc private func showNextCard() {
		showCard(named: "card-next")
	}

	private func showCard(named name: String) {
		updateButton.isEnabled = false
		Task {
			defer { updateButton.isEnabled = true }
			await loadCard(named: name)
		}
	}

	private func loadCard(named name: String) async {
		do {
			guard let url = Bundle.main.url(forResource: name, withExtension: "json") else {
				throw CocoaError(.fileNoSuchFile)
			}
			let data = try Data(contentsOf: url)
			await divView.setSource(DivViewSource(kind: .data(data), cardId: "daily-note"))
		} catch {
			let alert = UIAlertController(
				title: "카드를 읽지 못했습니다",
				message: error.localizedDescription,
				preferredStyle: .alert
			)
			alert.addAction(UIAlertAction(title: "확인", style: .default))
			present(alert, animated: true)
		}
	}
}
```

`DivKitComponents`는 카드 상태 관리와 액션 처리처럼 `DivView`가 사용할 기능을 모아 둔다. 여기서는 기본 설정으로 하나를 만든다.

`DivViewSource(kind: .data(data), cardId: "daily-note")`는 JSON 바이트와 앱에서 쓰는 카드 ID를 묶는다. `cardId`는 JSON의 `log_id`와 별개다. 같은 카드가 새 내용을 받는 이 예제에서는 두 파일에 같은 `cardId`를 사용한다. 독립적인 카드에는 서로 다른 ID를 준다.

`setSource`가 JSON을 읽어 카드의 레이아웃을 갱신한다. `33.14.0`에서 공개된 Swift API는 `async`이므로 `await`를 붙인다. 예제는 갱신 중 버튼을 잠시 비활성화한다. [33.14.0의 DivView 소스](https://github.com/divkit/divkit-ios/blob/33.14.0/DivKit/Views/DivView.swift)

버튼을 누른 뒤 카드가 바뀌기까지의 순서는 이렇다.

1. **버튼 탭** `showNextCard`가 `showCard(named: "card-next")`를 부른다
2. **버튼 잠그기** 갱신 중에는 `updateButton.isEnabled = false`
3. **번들에 JSON 파일이 있나?** `Bundle.main.url(forResource:withExtension:)`
   - 아니오: `CocoaError(.fileNoSuchFile)`을 던지고 경고창을 띄운다
   - 예: `Data(contentsOf:)`로 읽는다
4. **카드 갱신** `await divView.setSource(DivViewSource(kind: .data(data), cardId: "daily-note"))`
5. **끝** `defer`가 버튼을 다시 활성화한다
{: .logic-flow data-title="다음 카드 불러오기 버튼의 흐름"}

{: .note }
예제의 카드 높이는 132포인트로 고정했다. 내용에 맞춰 높이를 정하려면 실제로 카드가 들어갈 너비를 기준으로 `cardSize?.sizeFor(parentViewSize:)`를 사용한다. [DivKit iOS 문서](https://divkit.tech/docs/en/quickstart/ios)

### iPhone 시뮬레이터에서 확인하기


새 SwiftUI 프로젝트라면 기존 앱 시작 파일 `DivKitDemoApp.swift`를 아래 코드로 바꾼다. `UIViewControllerRepresentable`은 UIKit의 화면을 SwiftUI 안에 배치한다. 기존 UIKit 앱에서는 `DivCardViewController`를 화면 전환 흐름에 넣으면 된다.

```swift
import SwiftUI
import UIKit

@main
struct DivKitDemoApp: App {
	var body: some Scene {
		WindowGroup {
			DivCardScreen()
		}
	}
}

struct DivCardScreen: UIViewControllerRepresentable {
	func makeUIViewController(context: Context) -> DivCardViewController {
		DivCardViewController()
	}

	func updateUIViewController(_ controller: DivCardViewController, context: Context) {}
}
```

시뮬레이터에서 앱을 실행한다. 시작할 때 파란 카드에 **오늘의 개발 노트**가 표시된다. **다음 카드 불러오기**를 누르면 카드가 연두색으로 바뀌고 **다음 개발 노트**가 표시된다.

Xcode 27.2의 iPhone 18 Pro 시뮬레이터(iOS 27.2)에서 실행했다. UI 테스트가 버튼을 직접 누른 뒤 새 카드의 문장 두 개가 나타나고 이전 제목이 사라지는 것을 확인했다. 위 그림은 테스트 중에 저장한 화면이다.

### 서버 응답을 연결할 때


`Data(contentsOf:)`는 예제에서 앱 번들의 JSON만 읽는다. 서버에 연결할 때는 `URLSession`으로 응답을 받고 HTTP 상태를 먼저 확인한다. 성공 응답의 본문이 위처럼 최상위에 `card`를 담은 JSON이라면, 응답의 `Data`를 같은 `DivViewSource`에 넘긴다. 서버가 별도 응답 형식 안에 DivKit JSON을 넣는다면 먼저 그 부분을 꺼낸다. [Swift에서 URLSession으로 네트워킹하기](/ios/urlsession/)

DivKit과 A2UI는 모두 앱이 화면 설명을 데이터로 받는다. 이 예제에서 DivKit은 `card.states`와 `container.items`를 읽는다. A2UI 예제는 `createSurface`와 `updateComponents` 같은 메시지를 읽는다. 두 프로젝트의 JSON을 처리하려면 각각 그 형식을 지원하는 렌더러가 필요하다. [A2UI와 SwiftUI](/ios/a2ui-swiftui/)

## 정리


- 플레이그라운드에서 JSON을 먼저 만들고, 같은 JSON을 `DivViewSource`에 담아 앱에 띄운다.
- `container`로 쌓고, 되풀이되는 모양은 `templates`로 뺀다.
- `variables`를 `@{ }`로 읽고 `actions`로 바꾼다. 한 부분을 통째로 바꿀 때는 `state`를 쓴다.
- 앱이 할 일은 `custom` 액션이나 앱 주소로 보낸다. 앱은 아는 이름과 주소만 받는다.
- Swift Package Manager에서 `DivKit` 제품을 추가한다.
- `DivKitComponents`를 만들고 `DivView`가 들어갈 자리를 Swift에서 정한다.
- DivKit JSON을 `DivViewSource`에 담아 `await divView.setSource(...)`에 넘긴다. 다른 JSON을 같은 뷰에 주면 카드가 갱신된다.
{: .summary}

트리거와 타이머, 화면 일부만 바꾸는 패치, 직접 만든 UIKit 뷰 넣기, 성능과 보안은 [DivKit 고급](/ios/divkit-advanced/)에서 이어진다.

## 참고


- [DivKit iOS 시작하기](https://divkit.tech/docs/en/quickstart/ios)
- [DivKit 액션](https://divkit.tech/docs/en/concepts/interaction)
- [DivKit 표현식](https://divkit.tech/docs/en/concepts/expressions)
- [DivKit 템플릿](https://divkit.tech/docs/en/concepts/templates)
- [DivKit 플레이그라운드](https://divkit.tech/docs/en/concepts/playground)
- [divkit-ios 33.15.0 소스](https://github.com/divkit/divkit-ios/tree/33.15.0)
- [DivKit 카드 데이터 스키마](https://divkit.tech/docs/en/concepts/divs/2/div-data)
- [DivKit 컨테이너 스키마](https://divkit.tech/docs/en/concepts/divs/2/div-container)
- [DivKit iOS 패키지 33.14.0](https://github.com/divkit/divkit-ios/tree/33.14.0)
