---
title: "SwiftUI 폼에서 입력 검증과 키보드 포커스 연결하기"
description: "Form에서 이름과 이메일을 입력받고 저장 시 오류가 있는 필드로 이동합니다. FocusState와 onSubmit으로 다음 입력과 키보드 종료를 연결한 전체 예제를 실행합니다."
parent: SwiftUI
study_group: interaction
nav_order: 7
permalink: /swiftui/form-focus/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [SwiftUI, Form, FocusState]
---

# SwiftUI 폼에서 입력 검증과 키보드 포커스 연결하기
{: .no_toc }

{% include article-toc.md %}

저장 버튼을 눌렀는데 아무 일도 일어나지 않으면 사용자는 어느 입력이 잘못됐는지 알기 어렵다. 프로필 편집 화면에서 이름이 비어 있으면 이름 입력칸으로, 이메일이 불완전하면 이메일 입력칸으로 이동하게 만들어 보자. 저장에 성공하면 결과를 표시하고 키보드를 닫는다.

이 화면에는 서로 다른 상태가 있다. 입력 문자열은 사용자가 작성 중인 내용이고, 포커스는 지금 입력을 받는 필드다. 오류 메시지와 저장 결과도 별도로 관리한다. 키보드가 나타난 사실을 저장 성공으로 해석하거나, 입력칸에서 나갔다는 이유로 저장하지 않도록 각 상태의 역할을 정한다.

## 전체 화면을 먼저 실행하기

Xcode에서 SwiftUI iOS 앱을 만든다. 아래 코드를 `ProfileForm.swift`에 넣고 앱 시작 파일의 `WindowGroup` 안에 `ProfileForm()`을 표시한다. 이 예제는 iOS 17 배포 대상으로 빌드했다.

```swift
import SwiftUI

struct ProfileForm: View {
	private enum Field: Hashable {
		case name, email
	}

	@State private var name = ""
	@State private var email = ""
	@State private var error = ""
	@State private var saved = ""
	@FocusState private var focusedField: Field?

	private var cleanName: String {
		name.trimmingCharacters(in: .whitespacesAndNewlines)
	}

	private var cleanEmail: String {
		email.trimmingCharacters(in: .whitespacesAndNewlines)
	}

	var body: some View {
		NavigationStack {
			Form {
				Section("프로필") {
					TextField("이름", text: $name)
						.textContentType(.name)
						.focused($focusedField, equals: .name)
						.submitLabel(.next)
						.onSubmit { focusedField = .email }
					TextField("이메일", text: $email)
						.textContentType(.emailAddress)
						.keyboardType(.emailAddress)
						.textInputAutocapitalization(.never)
						.autocorrectionDisabled()
						.focused($focusedField, equals: .email)
						.submitLabel(.done)
						.onSubmit(save)
				}
				if !error.isEmpty {
					Section {
						Text(error).foregroundStyle(.red)
					}
				}
				Section {
					Button("저장", action: save)
					if !saved.isEmpty {
						Text(saved).accessibilityIdentifier("saved-profile")
					}
				}
			}
			.navigationTitle("프로필 편집")
			.toolbar {
				ToolbarItemGroup(placement: .keyboard) {
					Spacer()
					Button("키보드 닫기") { focusedField = nil }
				}
			}
		}
	}

	private func save() {
		saved = ""
		guard !cleanName.isEmpty else {
			error = "이름을 입력하세요"
			focusedField = .name
			return
		}
		let parts = cleanEmail.split(separator: "@", omittingEmptySubsequences: false)
		guard parts.count == 2,
			  !parts[0].isEmpty,
			  !parts[1].isEmpty,
			  !cleanEmail.contains(where: { $0.isWhitespace }) else {
			error = "이메일에 사용자 이름과 도메인을 입력하세요"
			focusedField = .email
			return
		}
		error = ""
		saved = "저장됨: \(cleanName), \(cleanEmail)"
		focusedField = nil
	}
}
```

처음 저장을 누르면 이름 오류가 보인다. 이름을 입력한 뒤 키보드의 **다음**을 누르면 이메일 입력칸으로 이동한다. 이메일 입력칸의 **완료**는 저장을 시도한다. 실제 서버 요청 없이 화면에서 검증한 값을 표시하는 예제다.

## 값의 저장 위치와 포커스 나누기

`@State`에 있는 `name`과 `email`은 편집 중인 원본 문자열이다. `TextField`가 받은 `$name`과 `$email`은 그 값을 읽고 쓸 바인딩이다. 두 문자열을 다른 화면에서도 유지해야 한다면 소유한 모델이나 부모 화면으로 옮긴다.

`@FocusState`는 문자열을 담지 않는다. `Field?`의 값이 `name`이면 이름 필드에, `email`이면 이메일 필드에 포커스를 요청한다. `nil`은 이 바인딩에 연결된 필드의 포커스를 해제한다.

| 저장 프로퍼티 | 바뀌는 때 | 화면에서 쓰는 곳 |
| --- | --- | --- |
| `name`, `email` | 사용자가 입력할 때 | 각 TextField |
| `focusedField` | 입력칸을 누르거나 코드가 포커스를 옮길 때 | focused 수정자 |
| `error` | 저장 검증이 실패하거나 성공할 때 | 오류 Section |
| `saved` | 검증한 결과를 기록할 때 | 저장 결과 Text |
{: .compare}

열거형의 각 값을 필드 하나에 연결한다. 같은 `Field.email`을 입력칸 두 개에 연결하면 코드가 그 값을 지정했을 때 어느 입력칸을 선택해야 하는지 모호해진다. Apple의 `FocusState` 문서도 동일한 값을 여러 뷰에 묶는 경우를 주의하도록 설명한다.

## 다음과 완료는 역할이 다르다

`submitLabel(.next)`는 키보드의 제출 버튼에 표시할 의미를 정한다. 이름 필드에서 다음 필드로 옮기는 실제 동작은 `onSubmit` 안의 `focusedField = .email`이다. 라벨을 바꾼 것만으로 입력 순서가 정해지지는 않는다.

이메일 필드에서는 `submitLabel(.done)`과 `onSubmit(save)`를 함께 쓴다. 화면의 **저장** 버튼도 같은 `save` 함수를 호출한다. 그래서 키보드로 제출하든 화면 버튼으로 제출하든 같은 검증을 통과해야 한다.

`keyboardType(.emailAddress)`는 이메일 입력에 맞는 키보드를 요청한다. 사용자가 잘못된 문자열을 붙여 넣는 것은 여전히 가능하다. 키보드 종류와 문자열 검증은 각자 수행할 일이 있다.

## 검증 순서가 다음 행동을 정한다

`save`는 먼저 이전 성공 결과를 지운다. 직전 입력으로 저장한 결과가 남아 있으면 새 입력의 검증 실패와 성공 문구가 함께 보일 수 있기 때문이다.

첫 검사는 앞뒤 공백을 제거한 이름이 비었는지 확인한다. 실패하면 오류를 기록하고 이름 필드로 포커스를 요청한 뒤 반환한다. 그러면 이메일 검증과 성공 처리는 실행하지 않는다.

이메일에는 이 예제의 규칙을 적용한다.

- `@` 기준으로 나눈 부분이 둘이다.
- `@` 앞과 뒤가 모두 비어 있지 않다.
- 문자열 내부에 공백이 없다.

이 규칙은 입력 실수를 안내하는 제한된 검사다. 전체 이메일 주소 표준을 구현한 파서로 쓰거나 해당 주소의 소유권을 증명하는 데 사용할 수 없다. 서비스에서 메일을 보내야 한다면 서버의 정책과 주소 확인 절차를 연결한다.

{: .note }
입력 중인 문자열에서 공백을 매번 삭제하면 사용자가 작성하는 위치와 내용이 갑자기 달라질 수 있다. 예제는 입력값을 유지하면서 저장 시 사용할 `cleanName`과 `cleanEmail`을 계산한다.

## 검증을 통과한 다음 포커스 해제하기

모든 검사를 통과하면 오류를 지우고 `saved`에 결과를 넣는다. 마지막의 `focusedField = nil`은 입력을 마쳤음을 나타낸다. 키보드 툴바의 **키보드 닫기**도 같은 값을 쓴다. 닫기 버튼은 저장 함수를 호출하지 않으므로 편집 중인 값은 그대로 남는다.

화면의 저장 버튼과 이메일 필드의 완료가 함께 호출하는 `save`의 순서는 이렇다.

1. **이전 결과 지우기** `saved`를 비운다
2. **공백을 제거한 이름이 비었나?**
   - 예: `이름을 입력하세요`를 기록하고 이름 필드로 포커스를 옮긴 뒤 반환한다
   - 아니오: 다음 단계로
3. **이메일이 예제 규칙을 통과하나?** `@`로 나눈 부분이 둘, 앞뒤가 비어 있지 않음, 공백 없음
   - 실패: 이메일 오류를 기록하고 이메일 필드로 포커스를 옮긴 뒤 반환한다
   - 통과: 다음 단계로
4. **저장 결과** 오류를 지우고 `saved`에 결과를 넣는다
5. **포커스 해제** `focusedField = nil`로 키보드를 닫는다
{: .logic-flow data-title="save가 검증하고 포커스를 옮기는 흐름"}

서버 요청을 붙일 때는 검증을 통과한 이름과 이메일을 요청 시작 시점의 값으로 고정한다. 요청 중 사용자가 필드를 수정할 수 있다면 응답을 어느 입력에 대한 결과로 보여 줄지도 정해야 한다. 저장 중 버튼 중복 실행을 막는 상태와 네트워크 오류를 표시하는 상태도 추가한다.

## 실패 메시지를 언제 보여 줄까

예제는 제출할 때 첫 오류를 보여 준다. 사용자가 입력칸을 한 글자 수정할 때마다 새 오류를 계산하는 방식과 다르다. 입력을 마치기 전에도 오류를 계속 보여 주려면, 아직 작성 중인지 제출을 시도했는지를 상태로 표현해야 한다.

실패한 뒤 입력을 고치는 동안에는 이전 오류가 남는다. 저장을 다시 시도하면 현재 값을 검증해 갱신한다. 실시간 안내가 필요한 제품이라면 필드별 오류와 마지막 검증 시점을 분리할 수 있다. 규칙을 바꿨다면 키보드 제출과 화면 저장에서 같은 결과가 나오는지 다시 확인한다.

오류 색상만으로 상태를 전달하지 않도록 문장도 표시한다. 이 예제의 오류는 `Text`여서 접근성 요소로 읽을 수 있다. 오류가 나타날 때 자동으로 읽히는지와 탐색 순서까지는 VoiceOver를 켠 상태에서 확인한다.

## 실제로 확인한 입력 흐름

Xcode 27.2, iOS 27.2의 iPhone 18 Pro 시뮬레이터에서 UI 테스트를 실행했다. 테스트는 화면 버튼과 키보드 제출을 사용했다.

| 조작 | 확인한 화면 결과 |
| --- | --- |
| 빈 화면에서 저장 | `이름을 입력하세요` 표시 |
| 이름에 Jane을 쓰고 다음 | 이메일 필드에 이어서 입력 가능 |
| 이메일 jane으로 저장 | `이메일에 사용자 이름과 도메인을 입력하세요` 표시 |
| @example.com을 이어 쓰고 완료 | `저장됨: Jane, jane@example.com` 표시 |
| 정상 제출 직후 | 화면 키보드가 사라짐 |
{: .compare}

검사는 서버 저장을 포함하지 않는다. 외부 키보드, 자동 완성 후보 선택, 이메일 국제화 정책은 별도 확인 대상이다.

{: .question }
이름에 공백만 넣고 저장하면 어느 필드가 선택될까? `cleanName`이 계산되는 위치와 검증에서 반환하는 위치를 따라가 보자.

## 정리

폼의 값, 포커스, 오류, 성공 결과를 각자의 상태로 둔다. 제출 라벨과 제출 동작을 함께 연결하고, 저장 버튼도 같은 검증 함수를 사용한다. 실패하면 첫 오류 필드로 이동하고, 성공하면 결과를 기록한 뒤 포커스를 해제한다.

다음에는 상태가 바뀔 때 상세 영역을 펼치고 접는 과정을 애니메이션으로 연결한다. [상태 변경과 애니메이션](/swiftui/animation-transition/)

## 참고

- [Apple FocusState](https://developer.apple.com/documentation/swiftui/focusstate/)
- [Apple Form](https://developer.apple.com/documentation/swiftui/form)
- [Apple 입력 이벤트](https://developer.apple.com/documentation/swiftui/input-events/)
- [Apple SubmitLabel](https://developer.apple.com/documentation/swiftui/submitlabel)
