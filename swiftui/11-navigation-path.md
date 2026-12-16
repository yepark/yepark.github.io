---
title: "NavigationStack의 경로를 값으로 관리하기"
description: "타입이 있는 경로 배열로 상세·편집 화면을 쌓고 한 단계 뒤로 가기, 목록 복귀, 편집 화면 바로 열기를 구현하고 시험합니다."
parent: SwiftUI
study_group: interaction
nav_order: 5
permalink: /swiftui/navigation-path/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [SwiftUI, Swift, iOS]
---

# NavigationStack의 경로를 값으로 관리하기
{: .no_toc }

{% include article-toc.md %}


노트 목록에서 42번 노트를 열고 편집 화면까지 이동한다고 하자. 편집 화면에서 목록으로 돌아가기를 누르면 두 화면을 함께 닫아야 한다. 알림에서 편집 화면으로 바로 들어왔을 때도 뒤로 가면 해당 노트의 상세가 나와야 한다.

SwiftUI에서는 이 흐름을 경로 배열에 담을 수 있다. 배열이 비어 있으면 목록, `[.detail(42)]`면 상세, `[.detail(42), .edit(42)]`면 편집 화면이다. 화면 이동은 배열을 바꾸는 동작과 연결된다.

## 경로에 넣을 값부터 정하기

**경로(path)**는 루트 화면 위에 올라간 화면들의 순서다. 루트인 목록 자체는 배열 원소로 넣지 않는다. `NavigationStack(path:)`에 배열의 바인딩을 주면 앱과 SwiftUI가 같은 경로를 읽고 고친다.

예제는 `NoteRoute`라는 열거형으로 상세와 편집을 표현한다. 두 경우 모두 노트 번호만 저장한다. 제목과 본문은 그 번호로 저장소에서 읽을 수 있다. 경로에는 화면을 식별할 값을 둔다.

| 경로의 값 | 보이는 화면 | 뒤로 가면 |
| --- | --- | --- |
| `[]` | 목록 | 앱의 루트 |
| `[.detail(42)]` | 42번 상세 | 목록 |
| `[.detail(42), .edit(42)]` | 42번 편집 | 42번 상세 |
{: .compare}

`Hashable`은 SwiftUI가 경로의 값을 구분하는 데 필요한 조건이다. 열거형과 연관 값 `Int`가 모두 이 조건을 만족하므로 컴파일러가 구현을 합성한다.

## 목록과 상세, 편집 화면 만들기

Xcode에서 iOS SwiftUI 앱을 만든다. 배포 대상은 iOS 17로 두고 `NavigationDemo.swift`를 추가한다. 앱 시작 파일의 `WindowGroup` 안에는 `NavigationDemo()`를 표시한다. `NavigationStack` 자체는 iOS 16부터 제공된다.

아래 파일 하나에 경로 타입과 화면을 함께 넣는다.

```swift
import SwiftUI

enum NoteRoute: Hashable {
	case detail(Int)
	case edit(Int)
}

struct NavigationDemo: View {
	@State private var path: [NoteRoute] = []

	var body: some View {
		NavigationStack(path: $path) {
			VStack(spacing: 20) {
				NavigationLink("42번 노트 열기", value: NoteRoute.detail(42))
				Button("편집 화면 바로 열기") {
					path = [.detail(42), .edit(42)]
				}
			}
			.navigationTitle("노트 목록")
			.navigationDestination(for: NoteRoute.self) { route in
				switch route {
				case .detail(let id):
					VStack(spacing: 20) {
						Text("상세 번호 \(id)")
						Button("편집하기") { path.append(.edit(id)) }
						Button("목록으로 돌아가기") { path.removeAll() }
					}
					.navigationTitle("노트 상세")
				case .edit(let id):
					VStack(spacing: 20) {
						Text("편집 번호 \(id)")
						Button("한 단계 뒤로") {
							if !path.isEmpty { path.removeLast() }
						}
						Button("목록으로 돌아가기") { path.removeAll() }
					}
					.navigationTitle("노트 편집")
				}
			}
		}
		.safeAreaInset(edge: .bottom) {
			Text("경로 수 \(path.count)")
				.accessibilityIdentifier("path-count")
		}
	}
}
```

앱을 실행하면 목록에 링크와 버튼이 하나씩 보인다. **42번 노트 열기**를 누르고 상세에서 **편집하기**를 누른다. 편집 화면 하단에는 **경로 수 2**가 보인다.

하단 숫자는 배열과 화면이 어떻게 대응하는지 확인하는 표시다. `safeAreaInset`을 스택 전체에 적용했으므로 목적지가 바뀌어도 같은 경로 수를 보여 준다.

## 링크를 누르면 배열이 바뀌는 순서

`NavigationLink`에 `value: NoteRoute.detail(42)`를 넘긴다. 링크가 활성화되면 SwiftUI가 그 값을 스택의 경로에 추가한다.

그다음 `.navigationDestination(for: NoteRoute.self)`가 해당 값을 받아 화면을 만든다. 하나의 경로 타입에 두 경우가 있으므로 `switch`로 상세와 편집을 구분한다.

1. **링크 활성화** `NavigationLink`의 `value: NoteRoute.detail(42)`를 SwiftUI가 경로에 추가한다
2. **목적지 찾기** `.navigationDestination(for: NoteRoute.self)`가 추가된 값을 받는다
3. **어느 경우인가?**
   - `.detail`: 상세 화면을 만든다. 편집하기는 `path.append(.edit(id))`
   - `.edit`: 편집 화면을 만든다. 한 단계 뒤로는 `path.removeLast()`
4. **화면 표시** 경로 배열의 순서대로 화면이 쌓인다
{: .logic-flow data-title="링크를 누르면 경로와 화면이 바뀌는 순서"}

목적지 수정자는 스택 안의 상위 콘텐츠에 등록했다. 행마다 같은 목적지를 다시 등록할 필요가 없다. `List`나 `LazyVStack`처럼 필요할 때 자식을 만드는 컨테이너의 내부에는 목적지 수정을 두지 않는다. 스택이 목적지를 찾을 수 있는 위치에 선언한다.

{: .tip }
`$path`는 원본 상태를 읽고 바꿀 수 있는 바인딩이다. 시스템의 뒤로 가기와 앱 버튼의 배열 수정이 같은 상태에 모인다.

## 한 단계 돌아가기와 루트로 돌아가기

편집 화면에서 `path.removeLast()`를 실행하면 마지막 값 `.edit(42)`가 빠진다. 앞의 `.detail(42)`가 남으므로 상세가 다시 보인다.

배열이 빈 상태에서 `removeLast()`를 호출하면 실행 오류가 난다. 예제는 `!path.isEmpty`를 확인한 다음 마지막 원소를 제거한다.

`path.removeAll()`을 실행하면 루트 위에 쌓인 모든 목적지가 빠진다. 목록은 스택의 루트 콘텐츠이므로 계속 표시된다.

시스템의 뒤로 가기 버튼도 경로를 바꾼다. 시스템이 경로를 변경한 뒤 앱이 다른 콜백에서 마지막 원소를 또 지우면 두 단계를 돌아갈 수 있다. 이동 경로를 수정하는 책임을 중복시키지 않는다.

## 편집 화면을 바로 여는 경우

목록의 **편집 화면 바로 열기**는 경로 전체를 `[.detail(42), .edit(42)]`로 교체한다. 중간 화면을 사용자가 누르지 않아도 상세와 편집의 순서가 만들어진다.

이후 한 단계 뒤로 가면 상세가 나온다. 경로를 `[.edit(42)]`로 만들었다면 뒤로 갔을 때 목록이 나온다. 직접 이동할 때도 뒤로 가기의 의미를 먼저 정해야 한다.

실제 알림이나 Universal Link에서는 외부 주소를 검증한 다음 이 경로를 만든다. 주소에서 얻은 번호로 데이터를 읽을 때는 열람 권한도 확인한다. [Universal Links 예제](/ios/universal-links/)

{: .question }
알림에서 편집 화면을 열었다면 뒤로 가기 한 번으로 목록과 상세 중 어디로 가야 할까? 정책에 따라 배열의 원소를 골라 보자.

## NavigationPath와 타입이 있는 배열

예제의 경로에는 `NoteRoute` 한 타입만 들어간다. 상세와 편집이라는 종류가 달라도 Swift 타입은 하나다. 그래서 `[NoteRoute]`로 전체 경로를 표현할 수 있다.

`NavigationPath`는 서로 다른 `Hashable` 타입을 한 경로에 담을 때 쓸 수 있는 타입 소거 컬렉션이다. 타입 소거는 들어간 값의 구체적인 타입을 하나의 컬렉션 인터페이스 뒤에 감춘다는 뜻이다.

앱의 목적지가 열거형 하나에 모이면 배열에서 원소를 확인하고 특정 구간을 교체하기가 명시적이다. 독립된 기능이 각자의 경로 타입을 넣어야 한다면 `NavigationPath`와 타입별 목적지 등록을 검토한다. [Apple의 경로 설명](https://developer.apple.com/documentation/swiftui/understanding-the-navigation-stack)

## 경로의 소유자를 하나로 정하기

이 예제의 원본 경로는 가장 바깥의 `NavigationDemo`가 가진다. 상세와 편집은 그 뷰의 목적지 클로저에서 만들어지므로 같은 배열을 수정할 수 있다.

화면을 파일별로 나누면 필요한 이동 동작을 콜백으로 전달하거나 경로 바인딩을 전달할 수 있다. 이때도 실제 배열을 보관하는 곳은 하나로 유지한다.

각 상세 화면이 자기 `@State` 경로를 따로 만들면 외부의 목록 복귀 버튼과 현재 스택이 보는 값이 달라질 수 있다. 화면을 나누는 작업과 이동 상태의 소유자를 바꾸는 작업을 구분한다.

탭마다 독립된 이동 기록이 필요하다면 각 탭이 자기 스택과 경로를 소유할 수 있다. 여러 탭이 같은 배열을 공유해야 하는지는 앱의 이동 규칙으로 정한다.

현재 선택한 노트와 경로 배열을 별도 상태로 둘 때도 관계를 확인한다. 편집 버튼은 현재 상세의 `id`를 그대로 넘긴다. 그래서 상세 번호와 편집 번호가 다른 상태를 만들지 않는다.

이처럼 값의 소유자와 갱신 위치를 정해 두면 링크와 코드 이동, 시스템 뒤로 가기가 같은 경로를 함께 사용할 수 있다.

## 화면에서 검증하기

Xcode 27.2의 iPhone 17 시뮬레이터, iOS 27.2에서 UI 테스트로 화면을 눌렀다. 앱의 최소 배포 대상은 iOS 17이었다.

| 조작 | 확인한 결과 |
| --- | --- |
| 목록 링크 → 편집 버튼 | 편집 번호 42, 경로 수 2 |
| 한 단계 뒤로 | 상세 번호 42, 경로 수 1 |
| 목록으로 돌아가기 | 목록 버튼 표시, 경로 수 0 |
| 목록에서 편집 바로 열기 | 편집 번호 42, 경로 수 2 |
{: .compare}

UI 테스트 타깃의 `XCTestCase` 안에서 실행한 함수다. `path-count`는 예제 코드에 붙인 접근성 식별자다.

```swift
	@MainActor
	func testNavigationPathAndRoot() {
		let app = XCUIApplication()
		app.launch()
		app.buttons["42번 노트 열기"].tap()
		XCTAssertTrue(app.staticTexts["상세 번호 42"].waitForExistence(timeout: 5))
		app.buttons["편집하기"].tap()
		XCTAssertTrue(app.staticTexts["편집 번호 42"].waitForExistence(timeout: 5))
		XCTAssertEqual(app.staticTexts["path-count"].label, "경로 수 2")
		app.buttons["한 단계 뒤로"].tap()
		XCTAssertTrue(app.staticTexts["상세 번호 42"].waitForExistence(timeout: 5))
		XCTAssertEqual(app.staticTexts["path-count"].label, "경로 수 1")
		app.buttons["목록으로 돌아가기"].tap()
		XCTAssertTrue(app.buttons["편집 화면 바로 열기"].waitForExistence(timeout: 5))
		XCTAssertEqual(app.staticTexts["path-count"].label, "경로 수 0")
		app.buttons["편집 화면 바로 열기"].tap()
		XCTAssertTrue(app.staticTexts["편집 번호 42"].waitForExistence(timeout: 5))
		XCTAssertEqual(app.staticTexts["path-count"].label, "경로 수 2")
	}

```

앱 프로세스를 끝낸 뒤 경로를 복원하는 기능은 별도 작업이다. 복원하려면 경로 직렬화와 함께 삭제된 노트 번호를 처리하는 정책도 필요하다.

## 정리

화면 이동을 경로 배열로 표현하면 현재 화면뿐 아니라 뒤로 갈 화면도 값으로 확인할 수 있다. 링크는 원소를 추가하고 한 단계 복귀는 마지막 원소를 지운다. 루트로 돌아가려면 배열을 비운다.

다음 글에서는 편집 시트를 띄우고 저장과 취소가 원본에 다르게 반영되도록 만든다. [시트에서 초안을 편집하고 저장하기](/swiftui/sheet-draft/)

## 참고

- [Apple, Understanding the navigation stack](https://developer.apple.com/documentation/swiftui/understanding-the-navigation-stack)
- [Apple, NavigationStack](https://developer.apple.com/documentation/swiftui/navigationstack)
- [Apple, NavigationPath](https://developer.apple.com/documentation/swiftui/navigationpath)
- [Apple, Migrating to new navigation types](https://developer.apple.com/documentation/swiftui/migrating-to-new-navigation-types)
