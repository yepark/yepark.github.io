---
title: "시트에서 초안을 편집하고 저장하기"
description: "sheet(item:)로 편집 대상을 넘기고 시트가 초안을 보관하게 만듭니다. 저장·취소·닫힘 콜백과 빈 제목 검증을 UI 테스트로 확인합니다."
parent: SwiftUI
study_group: interaction
nav_order: 6
permalink: /swiftui/sheet-draft/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [SwiftUI, Swift, iOS]
---

# 시트에서 초안을 편집하고 저장하기
{: .no_toc }

{% include article-toc.md %}


노트 제목을 편집하다가 **취소**를 누르면 원래 제목이 남아 있어야 한다. **저장**을 눌렀을 때만 새 제목이 보여야 한다. 시트를 닫았다 다시 열면 마지막으로 저장한 제목에서 편집을 시작해야 한다.

입력칸을 원본 제목에 바로 연결하면 타이핑할 때 원본이 바뀐다. 취소를 구현하려면 그 변경을 되돌리는 절차가 생긴다. 여기서는 시트가 별도 초안을 보관하고 저장할 때 부모에게 넘긴다.

## 원본과 편집 초안 나누기

예제에는 세 값이 있다.

| 값 | 보관하는 곳 | 의미 |
| --- | --- | --- |
| `note` | 부모 `SheetDemo` | 마지막으로 저장한 원본 |
| `editing` | 부모 `SheetDemo` | 지금 시트에 전달할 편집 대상 |
| `draft` | 시트 `NoteEditor` | 입력할 때마다 바뀌는 초안 |
{: .compare}

`Note`는 `struct`이며 `title`은 `String`이다. 이 예제에서는 값을 복사해 제목을 별도로 편집할 수 있다.

참조 타입 모델을 넘기고 내부 프로퍼티를 바꾸면 원본도 바뀔 수 있다. SwiftData 모델이나 클래스 기반 편집기를 만들 때는 편집할 필드만 담은 별도 구조체를 두거나 명시적인 초안 저장소를 만든다.

## 부모가 선택한 노트를 시트로 전달하기

새 iOS SwiftUI 앱에 `SheetDemo.swift`를 추가한다. 앱 시작 파일의 `WindowGroup`에는 `SheetDemo()`를 표시한다. 아래 파일에 원본, 시트 표시 상태, 편집기를 함께 넣는다.

```swift
import SwiftUI

struct Note: Identifiable {
	let id: Int
	var title: String
}

struct SheetDemo: View {
	@State private var note = Note(id: 42, title: "Original")
	@State private var editing: Note?
	@State private var dismissCount = 0

	var body: some View {
		VStack(spacing: 20) {
			Text("저장된 제목: \(note.title)")
				.accessibilityIdentifier("saved-title")
			Button("제목 편집") { editing = note }
			Text("닫힌 횟수: \(dismissCount)")
				.accessibilityIdentifier("dismiss-count")
		}
		.sheet(item: $editing, onDismiss: {
			dismissCount += 1
		}) { selected in
			NoteEditor(note: selected) { changed in
				note = changed
			}
		}
	}
}

struct NoteEditor: View {
	@Environment(\.dismiss) private var dismiss
	@State private var draft: Note
	let onSave: (Note) -> Void

	init(note: Note, onSave: @escaping (Note) -> Void) {
		_draft = State(initialValue: note)
		self.onSave = onSave
	}

	private var trimmedTitle: String {
		draft.title.trimmingCharacters(in: .whitespacesAndNewlines)
	}

	var body: some View {
		NavigationStack {
			Form {
				TextField("제목", text: $draft.title)
					.accessibilityIdentifier("draft-title")
				Text("저장은 아래 버튼을 눌러 확정합니다.")
			}
			.navigationTitle("제목 편집")
			.toolbar {
				ToolbarItem(placement: .cancellationAction) {
					Button("취소") { dismiss() }
				}
				ToolbarItem(placement: .confirmationAction) {
					Button("저장") {
						draft.title = trimmedTitle
						onSave(draft)
						dismiss()
					}
					.disabled(trimmedTitle.isEmpty)
				}
			}
		}
	}
}
```

예제 앱의 배포 대상은 iOS 17로 설정했다. 앱을 열면 저장된 제목은 `Original`이다. **제목 편집**을 누르면 같은 제목이 들어 있는 입력칸과 **취소**, **저장** 버튼이 보인다.

## sheet(item:)의 옵셔널이 하는 일

`editing`은 `Note?`다. 처음에는 `nil`이므로 시트를 띄우지 않는다. 버튼이 `editing = note`를 실행하면 값이 생기고 SwiftUI가 콘텐츠 클로저에 그 노트를 전달한다.

`sheet(item:)`의 항목은 `Identifiable`을 따라야 한다. `id`는 SwiftUI가 표시하는 대상을 구분하는 식별자다. 제목을 고쳤다고 같은 노트의 `id`를 새로 만들 필요는 없다.

예제는 노트의 `id`를 42로 고정했다. 목록에 여러 노트가 있다면 누른 노트를 `editing`에 대입한다. 시트 표시 여부와 편집 대상을 하나의 옵셔널로 표현한다.

{: .note }
시트 표시 중에 원본이 외부에서 바뀌어도 초안에 자동 병합하는 정책은 이 코드에 없다. 서버 동기화가 필요하면 원본의 수정 버전을 기록하고 저장 시 충돌을 확인한다.

## State 초기값과 편집기의 수명

`NoteEditor`는 이니셜라이저에서 `_draft = State(initialValue: note)`를 사용한다. `_draft`는 `@State`가 감싸는 저장소에 초기값을 지정할 때 쓰는 형태다.

이 초기값은 편집기의 상태가 만들어질 때 사용된다. SwiftUI가 `body`를 다시 계산할 때마다 입력칸을 원래 제목으로 돌리는 명령이 아니다. 그래서 사용자가 쓴 초안이 화면 갱신 사이에도 유지된다.

한 번의 시트 표시가 한 번의 편집 세션이다. 닫았다 다시 열면 부모가 현재 원본을 새 세션의 초기값으로 보낸다. 취소했다면 `Original`, 저장했다면 `Saved`가 된다.

편집 도중 다른 노트로 전환하는 UI를 추가한다면 상태의 수명을 다시 설계한다. 선택만 바뀌고 편집기의 정체성이 유지되는 경우, 초기값 선언만으로 초안도 교체된다고 가정하지 않는다.

## 저장과 취소가 원본에 미치는 영향

입력칸은 `$draft.title`에 연결된다. 글자를 바꾸면 시트의 초안이 바뀐다. **취소**는 `dismiss()`를 호출해 시트를 닫는다.

부모의 `note`는 `onSave`가 호출될 때 교체된다. 취소 경로에는 이 호출이 없어서 원본이 유지된다. 시트를 아래로 내려 닫는 동작도 저장 함수와 연결하지 않았다.

**저장**은 앞뒤 공백을 제거하고 `onSave(draft)`를 호출한다. 그다음 시트를 닫는다. 부모는 받은 값을 원본에 대입한다.

시트 한 번의 편집 세션을 순서대로 놓으면 이렇다.

1. **시트 열기** `editing = note`로 값이 생기면 편집기가 그 노트를 초안의 초기값으로 받는다
2. **입력** 입력칸은 `$draft.title`에 연결되어 시트의 초안만 바뀐다
3. **공백을 제거한 제목이 비었나?**
   - 예: 저장 버튼이 비활성이다
   - 아니오: 저장할 수 있다
4. **어느 버튼을 눌렀나?**
   - 취소: `dismiss()`만 호출한다. `onSave`가 없어 원본이 유지된다
   - 저장: 공백을 제거하고 `onSave(draft)`로 부모가 원본을 교체한 뒤 시트를 닫는다
5. **onDismiss** 닫힌 횟수만 늘린다. 저장 여부는 여기서 판단하지 않는다
{: .logic-flow data-title="초안 편집과 저장·취소의 흐름"}

예제는 메모리에 저장한다. 앱 재실행 뒤에도 유지하려면 이 위치를 데이터베이스나 파일 저장 코드와 연결한다. 서버 저장이라면 성공 전에 시트를 닫을지, 실패를 시트에 표시할지도 정한다.

## 빈 제목으로 저장하지 못하게 만들기

`trimmedTitle`은 제목 앞뒤의 공백과 줄바꿈을 제거한다. `.disabled(trimmedTitle.isEmpty)`가 그 결과를 검사한다.

공백만 있어도 저장할 수 없다. 버튼 활성 상태와 실제 저장값에 같은 계산을 사용한다. 화면에서는 유효한데 저장 시 빈 제목이 되는 차이를 줄일 수 있다.

제목 길이나 중복 제한이 서버에도 있다면 저장 요청을 받은 쪽에서 해당 조건을 확인한다. 로컬 버튼 상태는 서버의 최종 검증을 대체하지 않는다.

{: .question }
제목을 전부 지운 뒤 취소하고 다시 열면 무엇이 보여야 할까? 원본과 초안의 값을 각각 적고 저장 버튼 상태도 예상해 보자.

## dismiss를 읽을 위치

`@Environment(\.dismiss)`는 그 뷰가 속한 표시 환경의 닫기 동작을 읽는다. 코드에서는 `NoteEditor` 안에서 읽으므로 편집 시트를 닫는다.

부모 화면에서 읽은 값을 시트 닫기에 그대로 쓰면 부모의 표시 환경을 대상으로 동작한다. Apple 문서도 닫으려는 콘텐츠 안에서 환경값을 읽는 예를 설명한다. [Apple의 DismissAction 설명](https://developer.apple.com/documentation/swiftui/dismissaction)

`dismiss()`는 데이터를 저장하는 API가 아니다. 저장 콜백과 닫기 동작의 순서는 앱 코드가 정한다.

## onDismiss에서 저장하면 생기는 문제

`onDismiss`는 시트가 닫힐 때 실행된다. 저장과 취소가 모두 이 콜백을 거칠 수 있다.

여기에 무조건 저장을 넣으면 사용자가 취소한 초안도 반영될 수 있다. 예제는 닫힌 횟수만 증가시킨다. 편집 종료 후 목록을 다시 읽거나 사용하지 않는 자원을 정리할 때도 쓸 수 있다.

저장 여부는 **저장** 버튼을 통해 `onSave`에 도달했는지로 결정한다. 시트가 사라졌다는 사실만으로 저장 의도를 판단하지 않는다.

## 입력과 저장 결과 확인하기

Xcode 27.2의 iPhone 17 시뮬레이터, iOS 27.2에서 UI 테스트로 입력칸과 버튼을 조작했다.

| 순서 | 확인한 결과 |
| --- | --- |
| `Cancelled`로 변경하고 취소 | 원본 `Original`, 닫힌 횟수 1 |
| 시트 다시 열기 | 입력칸 `Original` |
| 입력칸 비우기 | 저장 버튼 비활성 |
| `Saved`를 입력하고 저장 | 원본 `Saved`, 닫힌 횟수 2 |
| 시트 다시 열기 | 입력칸 `Saved` |
{: .compare}

UI 테스트 타깃의 `XCTestCase`에 넣어 실행한 함수다.

```swift
	@MainActor
	func testSheetCancelSaveAndReopen() {
		let app = XCUIApplication()
		app.launchArguments = ["sheet"]
		app.launch()
		app.buttons["제목 편집"].tap()
		let field = app.textFields["draft-title"]
		XCTAssertTrue(field.waitForExistence(timeout: 5))
		field.tap()
		field.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 8) + "Cancelled")
		app.buttons["취소"].tap()
		XCTAssertTrue(app.staticTexts["saved-title"].waitForExistence(timeout: 5))
		XCTAssertEqual(app.staticTexts["saved-title"].label, "저장된 제목: Original")
		XCTAssertEqual(app.staticTexts["dismiss-count"].label, "닫힌 횟수: 1")
		app.buttons["제목 편집"].tap()
		XCTAssertTrue(field.waitForExistence(timeout: 5))
		XCTAssertEqual(field.value as? String, "Original")
		field.tap()
		field.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 8))
		XCTAssertFalse(app.buttons["저장"].isEnabled)
		field.typeText("Saved")
		app.buttons["저장"].tap()
		XCTAssertTrue(app.staticTexts["saved-title"].waitForExistence(timeout: 5))
		XCTAssertEqual(app.staticTexts["saved-title"].label, "저장된 제목: Saved")
		XCTAssertEqual(app.staticTexts["dismiss-count"].label, "닫힌 횟수: 2")
		app.buttons["제목 편집"].tap()
		XCTAssertTrue(field.waitForExistence(timeout: 5))
		XCTAssertEqual(field.value as? String, "Saved")
	}
```

아래로 스와이프해 닫기와 서버 동시 수정 충돌은 이 테스트 범위에 포함하지 않았다. 입력, 취소, 저장, 재표시 경로를 확인한 결과다.

## 정리

부모는 저장된 원본과 편집 대상을 보관한다. 편집기는 초안을 `@State`에 보관하고 입력칸을 연결한다. 저장 콜백에서 원본을 바꾸고 취소는 시트를 닫는다.

다음에는 여러 입력칸에서 첫 오류를 표시하고 키보드 포커스를 옮기는 흐름을 살펴본다. 바인딩과 원본 소유권의 기초는 [상태와 데이터 흐름](/swiftui/state/)에서 볼 수 있다.

## 참고

- [Apple, sheet(item:onDismiss:content:)](https://developer.apple.com/documentation/swiftui/view/sheet(item:ondismiss:content:))
- [Apple, DismissAction](https://developer.apple.com/documentation/swiftui/dismissaction)
- [Apple, State](https://developer.apple.com/documentation/swiftui/state)
- [Apple, Managing model data in your app](https://developer.apple.com/documentation/swiftui/managing-model-data-in-your-app)
