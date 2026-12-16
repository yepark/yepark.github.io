---
title: "Swift에서 DivKit으로 JSON 카드 그리기"
description: "Swift Package Manager로 DivKit을 설치하고, DivKitComponents와 DivView를 써서 UIKit 카드의 내용을 JSON으로 교체하는 방법을 설명합니다."
parent: iOS
study_group: screens
nav_order: 4
permalink: /ios/divkit/
date: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [Swift, UIKit, DivKit, SDUI]
---

# Swift에서 DivKit으로 JSON 카드 그리기
{: .no_toc }

{% include article-toc.md %}

앱 화면에 개발 노트 카드를 하나 넣어 보자. 카드의 제목, 글자 크기, 배경색을 JSON으로 적고, Swift에서 `DivView`에 넘긴다. 아래 버튼을 누르면 같은 뷰가 두 번째 JSON을 받아 제목과 배경색을 바꾼다.

DivKit은 **서버 주도 UI**를 구현하는 오픈소스 프레임워크다. 앱은 카드가 들어갈 위치를 정한다. 서버는 카드 안에 어떤 요소가 어떤 순서로 놓이는지 DivKit 형식의 JSON으로 설명한다. 이번 예제에서는 앱에 넣어 둔 파일 두 개로 그 응답을 재현한다.

<div style="display: flex; flex-wrap: wrap; gap: 1rem;">
  <figure style="flex: 1 1 15rem; margin: 0;">
    <img src="/assets/images/divkit/first-card.png" alt="파란 카드의 제목은 오늘의 개발 노트" style="display: block; width: 100%; aspect-ratio: 4/3; object-fit: cover; object-position: top;">
    <figcaption>처음 실행한 화면</figcaption>
  </figure>
  <figure style="flex: 1 1 15rem; margin: 0;">
    <img src="/assets/images/divkit/next-card.png" alt="연두색 카드의 제목은 다음 개발 노트" style="display: block; width: 100%; aspect-ratio: 4/3; object-fit: cover; object-position: top;">
    <figcaption>다음 카드를 불러온 화면</figcaption>
  </figure>
</div>

## 1. Xcode에 DivKit 추가하기

1. Xcode에서 iOS **App** 프로젝트를 만든다. 제품 이름은 `DivKitDemo`, 인터페이스는 **SwiftUI**, 언어는 **Swift**로 정한다.
2. 앱 타깃의 최소 배포 버전을 **iOS 15.0**으로 설정한다. 이 값은 아래 예제를 실행할 때 사용한 설정이다.
3. **File → Add Package Dependencies**에서 주소로 `https://github.com/divkit/divkit-ios.git`을 넣는다.
4. 버전 규칙을 **Exact Version**으로 바꾸고 `33.14.0`을 지정한다. 패키지 제품 목록에서 `DivKit`을 앱 타깃에 추가한다.
{: .steps}

{: .note }
DivKit 패키지 버전과 최소 iOS 버전은 따로 확인한다. `27.2.0`의 패키지 설정에는 iOS 10.0, 다음 릴리스인 `27.3.0`에는 iOS 11.0이 적혀 있다. 이 글에 쓰는 `33.14.0`의 최소 버전은 iOS 13.0이다. iOS 10.0에서의 실행은 확인하지 않았다. [27.2.0 설정](https://github.com/divkit/divkit-ios/blob/27.2.0/Package.swift) · [27.3.0 설정](https://github.com/divkit/divkit-ios/blob/27.3.0/Package.swift) · [33.14.0 설정](https://github.com/divkit/divkit-ios/blob/33.14.0/Package.swift)

## 2. 카드 JSON 만들기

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

## 3. UIKit에서 DivView 만들기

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

## 4. iPhone 시뮬레이터에서 확인하기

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

## 서버 응답을 연결할 때

`Data(contentsOf:)`는 예제에서 앱 번들의 JSON만 읽는다. 서버에 연결할 때는 `URLSession`으로 응답을 받고 HTTP 상태를 먼저 확인한다. 성공 응답의 본문이 위처럼 최상위에 `card`를 담은 JSON이라면, 응답의 `Data`를 같은 `DivViewSource`에 넘긴다. 서버가 별도 응답 형식 안에 DivKit JSON을 넣는다면 먼저 그 부분을 꺼낸다. [Swift에서 URLSession으로 네트워킹하기](/ios/urlsession/)

DivKit과 A2UI는 모두 앱이 화면 설명을 데이터로 받는다. 이 예제에서 DivKit은 `card.states`와 `container.items`를 읽는다. A2UI 예제는 `createSurface`와 `updateComponents` 같은 메시지를 읽는다. 두 프로젝트의 JSON을 처리하려면 각각 그 형식을 지원하는 렌더러가 필요하다. [A2UI와 SwiftUI](/ios/a2ui-swiftui/)

## 정리

- Swift Package Manager에서 `DivKit` 제품을 추가한다.
- `DivKitComponents`를 만들고 `DivView`가 들어갈 자리를 Swift에서 정한다.
- DivKit JSON을 `DivViewSource`에 담아 `await divView.setSource(...)`에 넘긴다. 다른 JSON을 같은 뷰에 주면 카드가 갱신된다.
{: .summary}

다음 단계는 카드의 JSON에 `actions`를 넣어 카드 안의 텍스트나 이미지를 눌렀을 때 동작하게 만드는 것이다. [DivKit 액션 문서](https://divkit.tech/docs/en/concepts/interaction)

SwiftUI 앱에 카드를 놓고 버튼과 입력칸의 이벤트를 앱에서 받는 과정은 [DivKit 처음 시작하기](/ios/divkit-playground-events/)에서, 패치와 커스텀 뷰는 [DivKit 고급](/ios/divkit-advanced/)에서 이어진다.

## 참고

- [DivKit iOS 시작하기](https://divkit.tech/docs/en/quickstart/ios)
- [DivKit 카드 데이터 스키마](https://divkit.tech/docs/en/concepts/divs/2/div-data)
- [DivKit 컨테이너 스키마](https://divkit.tech/docs/en/concepts/divs/2/div-container)
- [DivKit iOS 패키지 33.14.0](https://github.com/divkit/divkit-ios/tree/33.14.0)
