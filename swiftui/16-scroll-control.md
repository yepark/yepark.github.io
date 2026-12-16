---
title: "ScrollViewReader로 원하는 노트로 이동하기"
description: "LazyVStack의 안정적인 ID를 ScrollViewReader와 연결하고, 특정 행 이동과 추가 후 마지막 행 이동을 iPhone 시뮬레이터에서 확인합니다."
parent: SwiftUI
study_group: presentation
nav_order: 14
permalink: /swiftui/scroll-control/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-15
last_modified_date: 2026-12-15
seo:
  type: BlogPosting
tags: [SwiftUI, ScrollViewReader, LazyVStack]
---

# ScrollViewReader로 원하는 노트로 이동하기
{: .no_toc }

{% include article-toc.md %}

노트가 100개 있는 화면에서 80번 노트를 열고 싶다. 사용자가 수십 번 화면을 밀게 하는 대신 **80번 보기** 버튼으로 그 행을 화면 가운데에 놓아 보자. 새 노트를 추가하면 새 행이 맨 아래에 보이고, **처음으로**를 누르면 첫 행으로 돌아온다.

`ScrollViewReader`는 안쪽 스크롤 뷰를 움직일 수 있는 `ScrollViewProxy`를 제공한다. `proxy.scrollTo`에 이동할 뷰의 ID를 전달한다. 이 예제는 iOS 16 이상을 대상으로 실행했다.

## 100개 노트와 이동 버튼 만들기

새 SwiftUI App 프로젝트에 `NotesScrollView.swift`를 만들고 다음 코드를 넣는다. 앱 진입점의 `WindowGroup`에는 `NotesScrollView()`를 넣는다.

```swift
import SwiftUI

struct Note: Identifiable {
	let id: Int
	let title: String
}

struct NotesScrollView: View {
	@State private var notes = (1...100).map {
		Note(id: $0, title: "노트 \($0)")
	}

	var body: some View {
		ScrollViewReader { proxy in
			VStack {
				HStack {
					Button("처음으로") {
						guard let firstID = notes.first?.id else { return }
						proxy.scrollTo(firstID, anchor: .top)
					}
					Button("80번 보기") {
						proxy.scrollTo(80, anchor: .center)
					}
					Button("추가") {
						let next = (notes.last?.id ?? 0) + 1
						notes.append(Note(id: next, title: "노트 \(next)"))
					}
				}
				ScrollView {
					LazyVStack(spacing: 12) {
						ForEach(notes) { note in
							Text(note.title)
								.frame(maxWidth: .infinity, alignment: .leading)
								.padding()
								.background(.gray.opacity(0.12), in: RoundedRectangle(cornerRadius: 12))
								.id(note.id)
								.accessibilityIdentifier("note-\(note.id)")
						}
					}
					.padding()
				}
				.onChange(of: notes.count) { _ in
					guard let lastID = notes.last?.id else { return }
					proxy.scrollTo(lastID, anchor: .bottom)
				}
			}
		}
	}
}
```

앱을 실행하면 첫 노트부터 보인다. **80번 보기**를 누르면 80번 노트가 화면 가운데로 온다. **추가**를 누르면 노트 101이 목록 끝에 생기고 화면도 그 행으로 이동한다. 세 버튼은 스크롤 뷰 바깥에 있으므로 어느 행을 보는 중에도 누를 수 있다.

{: .note }
`.onChange(of:) { _ in }`처럼 인자를 하나 받는 형태는 iOS 14부터 쓸 수 있지만 iOS 17에서 사용 중단(deprecated)으로 표시됐다. 앱의 최소 버전이 iOS 17 이상이면 인자가 없는 `.onChange(of: notes.count) { … }`로 쓴다. ([Apple 문서](https://developer.apple.com/documentation/swiftui/view/onchange(of:perform:)))

## ScrollView와 LazyVStack이 맡는 일

`ScrollView`는 내용이 표시 영역보다 길 때 이동할 수 있는 공간을 제공한다. `LazyVStack`은 화면에 표시할 자식들을 필요에 따라 만든다. `ForEach`는 `notes`의 각 값을 행으로 바꾼다.

이 조합은 내용이 늘어나는 세로 화면을 직접 구성할 때 쓸 수 있다. 행 선택, 기본 삭제 동작, 섹션처럼 `List`가 제공하는 동작이 필요하다면 그 기능도 함께 비교한다.

{: .note }
`LazyVStack`의 "lazy"는 지금 보이는 행만 정확히 그 개수대로 만든다는 보장이 아니다. 생성 시점과 미리 준비할 범위는 SwiftUI가 정한다. 이 글에서는 생성 개수나 성능 향상을 측정하지 않았다.

## 두 곳에서 사용하는 ID를 맞추기

`Note`는 `Identifiable`을 따른다. `ForEach(notes)`가 원소를 구분하는 데 `id`를 사용한다. 행 끝의 `.id(note.id)`는 스크롤 대상 뷰에 같은 ID를 붙인다.

그래서 `proxy.scrollTo(80, anchor: .center)`의 `80`은 행의 순번을 세라는 뜻이 아니다. ID가 정수 80인 뷰를 찾으라는 요청이다.

예제의 제목은 바뀔 수 있고, ID는 그 노트가 유지되는 동안 같은 값이어야 한다. 제목을 ID로 쓰면 두 노트가 같은 제목일 때 구분하기 어렵다. 뷰의 `body`가 계산될 때마다 새 `UUID()`를 ID로 만들면 SwiftUI는 같은 노트의 정체성을 유지할 수 없다.

| 값 | 예제에서의 역할 |
| --- | --- |
| `Note.id` | 데이터의 노트를 구분한다 |
| `.id(note.id)` | 프록시가 이동할 행을 찾는다 |
| `accessibilityIdentifier` | UI 테스트가 화면 요소를 찾는다 |
| `title` | 사용자에게 표시하는 내용이다 |
{: .compare}

UI 테스트용 문자열 `note-80`은 `scrollTo`의 정수 80과 별개다. 스크롤 API에 전달할 ID의 타입과 값은 `.id`에 붙인 값과 일치시킨다.

## anchor가 정렬하는 지점

`anchor`는 대상 뷰의 어느 지점을 스크롤 표시 영역의 같은 지점에 맞출지 정한다.

| anchor | 요청하는 배치 |
| --- | --- |
| `.top` | 대상 행의 위쪽을 표시 영역 위쪽으로 맞춘다 |
| `.center` | 대상 행의 가운데를 표시 영역 가운데로 맞춘다 |
| `.bottom` | 대상 행의 아래쪽을 표시 영역 아래쪽으로 맞춘다 |
{: .compare}

스크롤 끝 근처에서는 이동할 수 있는 범위 때문에 요청한 정렬이 완전히 만들어지지 않을 수 있다. 첫 행을 가운데에 놓으려 해도 위쪽 여백이 충분하지 않으면 스크롤 위치가 경계에서 멈춘다.

예제는 첫 행에 `.top`, 중간의 80번에 `.center`, 끝 행에 `.bottom`을 사용한다.

## 추가한 다음 이동하는 순서

**추가** 버튼은 새 데이터를 `notes`에 넣는다. 이동 요청은 `.onChange(of: notes.count)`에서 한다.

버튼 안에서 배열에 추가한 직후 `scrollTo`까지 호출하면, 화면에 새 ID를 반영하는 시점과 이동 요청 시점을 함께 다뤄야 한다. 예제는 목록 개수의 변경에 반응하도록 이동 요청을 연결한다. 이 흐름은 아래 시뮬레이터에서 노트 101로 이동하는 것으로 확인했다.

1. **추가 버튼** `마지막 ID + 1`로 새 노트를 만들어 `notes`에 넣는다
2. **개수 변경 감지** `.onChange(of: notes.count)`가 반응한다
3. **마지막 ID가 있나?**
   - 아니오: guard에서 이동 요청을 끝낸다
   - 있다: 다음 단계로
4. **이동 요청** `proxy.scrollTo(lastID, anchor: .bottom)`이 `.id(note.id)`가 같은 행을 찾는다
5. **결과** 노트 101이 표시 영역에 들어온다
{: .logic-flow data-title="노트를 추가한 뒤 마지막 행으로 이동하는 흐름"}

새 행 하나를 서버에서 받아 추가하는 기능이라면 서버에서 받은 안정적인 ID를 사용한다. 예제의 `마지막 ID + 1`은 메모리 안에서 연습하기 위한 규칙이다.

{: .warning }
모든 데이터 변경이 자동 스크롤을 뜻하지는 않는다. 채팅에서 사용자가 오래된 메시지를 읽고 있을 때 새 메시지마다 맨 아래로 이동시키면 읽던 위치를 잃는다. 실제 앱에서는 사용자가 맨 아래를 보고 있는지, 직접 보낸 메시지인지 같은 정책을 정한다.

현재 예제는 사용자가 **추가**를 눌렀을 때만 항목 수가 늘어난다. 그래서 수가 바뀌면 끝으로 이동하는 규칙을 사용한다.

## 사용자의 스크롤과 프로그램의 이동

사용자가 손가락으로 목록을 밀면 이동은 `ScrollView`가 처리한다. **80번 보기** 버튼은 그 뒤에도 같은 ID를 대상으로 삼는다. 목록 앞에 행을 삽입해도 80번 노트의 ID가 유지되면 목표 노트는 같다.

배열의 인덱스를 ID로 썼다면 삽입 후 각 노트의 ID가 밀릴 수 있다. 이 경우 "80번"이 이전과 다른 노트를 가리킨다. 스크롤 제어에서 데이터 정체성이 필요한 이유다.

`ScrollViewReader`는 명령을 보내는 도구다. 사용자가 지금 어느 행을 보고 있는지 바인딩으로 받고 싶다면 iOS 17의 ID 기반 `scrollPosition(id:anchor:)`와 `scrollTargetLayout()`을 검토할 수 있다. 이 글의 실행 코드는 `ScrollViewReader` 경로를 사용한다.

## 실제로 확인한 결과

Xcode 27.2, iOS 27.2의 iPhone 17e 시뮬레이터에서 UI 테스트를 실행했다. 화면에 요소가 존재하는 것에 더해, 사용자가 누를 수 있는 표시 영역 안에 있는지도 `isHittable`로 확인했다.

| 조작 | 관찰한 결과 |
| --- | --- |
| 앱 실행 | 노트 1이 보인다 |
| **80번 보기** | 노트 80이 표시 영역에 들어온다 |
| **추가** | 노트 101이 표시 영역에 들어온다 |
| **처음으로** | 노트 1이 다시 표시 영역에 들어온다 |

대상 행이 생겼다는 검사만으로 이동 성공을 판단하면, 접근성 트리에 남은 화면 밖 요소를 잘못 셀 수 있다. 이 예제는 화면 안에서 접근 가능한지도 함께 확인했다. 스크롤의 중간 프레임이나 이동 성능은 측정하지 않았다.

## 실습에서 바꿔 볼 부분

1. `80`을 `30`으로 바꾸고 목표 행이 바뀌는지 확인한다.
2. `anchor`를 바꾸고 가운데 행의 위아래 위치를 비교한다.
3. 행 제목을 바꾼 뒤에도 ID가 같으면 같은 노트로 이동하는지 확인한다.
4. 빈 배열을 넣고 **처음으로**를 눌러 본다. 예제는 첫 ID를 꺼내는 guard에서 이동 요청을 종료한다.
{: .steps}

사용자에게 이동을 애니메이션으로 보여 주려면 호출을 `withAnimation`으로 감쌀 수 있다. 동작 줄을 바꾼 뒤에는 Reduce Motion 설정과 실제 기기에서 속도와 읽기 편의성을 확인한다.

## 정리

스크롤 이동은 행의 안정적인 ID에서 시작한다. `ScrollViewReader`가 제공하는 프록시에 그 ID와 정렬 지점을 넘긴다. 데이터를 추가해 이동할 때는 새 항목이 목록에 반영되는 시점과 사용자가 읽던 위치를 함께 고려한다.

이어서 폼처럼 입력이 많은 화면에서는 키보드와 포커스도 제어해야 한다. [폼 검증과 포커스 이동]({{ '/swiftui/form-focus/' | relative_url }})

## 참고

- [Apple, ScrollViewReader](https://developer.apple.com/documentation/swiftui/scrollviewreader)
- [Apple, ScrollViewProxy.scrollTo](https://developer.apple.com/documentation/swiftui/scrollviewproxy/scrollto(_:anchor:))
- [Apple, LazyVStack](https://developer.apple.com/documentation/swiftui/lazyvstack)
- [Apple, ScrollPosition](https://developer.apple.com/documentation/swiftui/scrollposition)
- [Apple, View.scrollTargetLayout](https://developer.apple.com/documentation/swiftui/view/scrolltargetlayout(isenabled:))
