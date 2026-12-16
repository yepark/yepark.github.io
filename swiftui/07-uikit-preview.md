---
title: "UIViewRepresentable로 UIKit 입력을 SwiftUI 상태에 연결하기"
description: "UITextField의 입력을 Coordinator와 Binding으로 왕복 전달하고, 최신 Binding 교체와 해제 처리를 확인합니다. UIHostingController의 컨테이너 수명과 Preview 범위도 구분합니다."
parent: SwiftUI
study_group: presentation
nav_order: 16
permalink: /swiftui/uikit-preview/
date: 2026-11-26
first_written: 2026-11-26
last_modified_at: 2026-12-15
last_modified_date: 2026-12-15
seo:
  type: BlogPosting
tags: [SwiftUI, iOS]
---

# UIViewRepresentable로 UIKit 입력을 SwiftUI 상태에 연결하기
{: .no_toc }

{% include article-toc.md %}

SwiftUI 모델의 문자열을 UIKit 텍스트 필드에 넣었다. 화면에는 보이지만 사용자가 고친 값은 모델로 돌아오지 않는다. `updateUIView`는 SwiftUI의 상태를 UIKit에 반영하는 방향이다. UIKit에서 일어난 입력은 별도의 이벤트 경로로 전달해야 한다.

여기서는 `UITextField`를 `UIViewRepresentable`로 감싸고 `Coordinator`를 통해 입력을 `Binding`에 쓴다. 부모가 바인딩 대상을 교체하는 경우와 뷰 제거 시 정리까지 포함한다.

## 전체 앱을 실행한다

[StateFlowStudy 전체 소스](/assets/examples/swift/state-flow.zip)를 풀고 `state-flow` 폴더에서 실행한다. Swift 6.4 이상, Xcode와 XcodeGen이 필요하다. 이 실행은 Xcode 27.2, Swift 6.4.2, XcodeGen 2.49.0을 사용했고 앱의 최소 배포 대상은 iOS 17이다.

```bash
xcodegen generate
open StateFlowStudy.xcodeproj
```

Xcode에서 `StateFlowDemo` 스킴과 iPhone 시뮬레이터를 선택해 실행한다. **Bridge** 탭에는 입력칸과 두 문자열, 외부 변경과 바인딩 교체 버튼이 있다. `README.md`에는 테스트 명령도 있다. 같은 앱의 **Profile** 탭은 [MVVM 예제](/swift/mvvm-swift/)다.

## 값 타입인 래퍼와 UIKit 객체의 수명을 나눈다 {#uikit과-함께-쓰기}

`BoundTextField`는 화면의 현재 입력을 표현하는 SwiftUI 뷰 값이다. `UITextField`는 생성 이후 내용과 선택 상태를 가지는 UIKit 객체다. SwiftUI는 representable의 생성·업데이트·제거 API를 호출해 이 객체를 관리한다.

| 단계 | 메서드 | 예제에서 하는 일 |
| --- | --- | --- |
| UIKit 뷰 생성 | `makeUIView` | 필드 생성, target와 delegate 연결 |
| SwiftUI 상태 반영 | `updateUIView` | 현재 래퍼를 Coordinator에 전달, 필요한 텍스트만 변경 |
| 이벤트 전달 객체 생성 | `makeCoordinator` | UIKit 콜백을 받을 참조 타입 생성 |
| UIKit 뷰 제거 | `dismantleUIView` | target와 delegate 연결 해제 |
{: .compare}

`makeUIView`가 `body` 평가마다 반드시 실행되는 것은 아니다. SwiftUI 뷰 값이 다시 만들어지는 것과 UIKit 객체를 교체하는 것을 구분한다. 정확한 호출 횟수를 앱의 업무 규칙으로 사용하지 않는다.

## UITextField를 양방향으로 연결한다

아래는 실행한 `BoundTextField.swift`의 전체 내용이다.

```swift
import SwiftUI
import UIKit

@MainActor
struct BoundTextField: UIViewRepresentable {
    @Binding var text: String

    func makeUIView(context: Context) -> UITextField {
        let field = UITextField()
        field.borderStyle = .roundedRect
        field.autocorrectionType = .no
        field.autocapitalizationType = .none
        field.accessibilityIdentifier = "bridgedField"
        field.delegate = context.coordinator
        field.addTarget(
            context.coordinator,
            action: #selector(Coordinator.changed(_:)),
            for: .editingChanged
        )
        return field
    }

    func updateUIView(_ field: UITextField, context: Context) {
        context.coordinator.parent = self
        guard field.markedTextRange == nil, field.text != text else { return }
        field.text = text
    }

    func makeCoordinator() -> Coordinator {
        Coordinator(parent: self)
    }

    static func dismantleUIView(_ field: UITextField, coordinator: Coordinator) {
        field.removeTarget(
            coordinator,
            action: #selector(Coordinator.changed(_:)),
            for: .editingChanged
        )
        field.delegate = nil
    }

    final class Coordinator: NSObject, UITextFieldDelegate {
        var parent: BoundTextField

        init(parent: BoundTextField) {
            self.parent = parent
        }

        @objc func changed(_ field: UITextField) {
            guard field.markedTextRange == nil else { return }
            let value = field.text ?? ""
            guard parent.text != value else { return }
            parent.text = value
        }

        func textFieldShouldReturn(_ textField: UITextField) -> Bool {
            textField.resignFirstResponder()
            return true
        }
    }
}
```

`@Binding var text`는 문자열의 별도 저장 공간을 만들지 않는다. 부모가 소유한 상태를 읽고 쓰는 통로다. UIKit 필드를 만들 때는 `.editingChanged` 이벤트와 Return 키 처리를 각각 target-action과 delegate에 연결했다.

`Coordinator.changed`는 사용자가 입력한 `field.text`를 바인딩에 기록한다. 빈 값은 빈 문자열로 바꾼다. delegate의 Return 처리는 키보드를 닫으며 저장 요청이나 검증 성공을 뜻하지 않는다.

## 두 방향을 같은 이벤트로 오해하지 않는다

입력 한 번은 다음 경로를 따른다.

```text
사용자 입력
  → UITextField의 editingChanged
  → Coordinator.changed
  → 부모 Binding에 대입
  → SwiftUI가 상태 변경을 반영
  → updateUIView에서 현재 UIKit 값과 비교
```

반대 방향은 외부에서 부모 문자열을 바꾸는 경우다. `updateUIView`가 새 문자열을 필드에 쓴다. 이 코드의 `field.text = text`는 `.editingChanged`를 직접 전송하지 않는다. 모델에 다시 쓰려고 `sendActions`를 호출할 필요가 없다.

양쪽 비교는 불필요한 재대입을 줄인다. 같을 때도 매번 텍스트를 다시 쓰면 현재 선택 범위나 입력 상태에 영향을 줄 수 있으므로, 원하는 값과 다를 때만 적용한다. 선택 범위 보존과 형식 변환까지 필요한 편집기는 추가 정책이 필요하다.

예제 코드의 두 방향을 판단 순서로 정리하면 이렇다.

1. **입력 이벤트** `.editingChanged`가 `Coordinator.changed`를 호출한다
2. **조합 중인 입력인가?** `markedTextRange`를 확인한다
   - 예: 미확정 문자를 원본에 쓰지 않는다
   - 아니오: 다음 단계로
3. **바인딩 값과 같은가?**
   - 같음: 대입하지 않는다
   - 다름: `parent.text`에 필드 값을 쓴다
4. **SwiftUI 반영** 상태 변경이 반영되면 `updateUIView`가 먼저 `context.coordinator.parent = self`로 최신 래퍼를 넘긴다
5. **조합 중이거나 필드 값이 이미 같은가?**
   - 예: 필드를 그대로 둔다
   - 아니오: `field.text = text`로 새 문자열을 쓴다
{: .logic-flow data-title="UITextField와 Binding이 값을 주고받는 흐름"}

SwiftUI가 관리하는 필드의 `frame`, `bounds`, `center`, `transform`은 래퍼 안에서 직접 바꾸지 않는다. 바깥 SwiftUI 뷰가 `.frame(height: 44)`처럼 배치 의도를 제공한다. Apple의 representable 문서도 이 레이아웃 경계를 명시한다.

## Coordinator에는 최신 Binding을 전달한다

`Coordinator`는 참조 타입이고, `BoundTextField`는 값 타입이다. Coordinator를 만들 때 받은 `parent`가 항상 최신 래퍼라는 보장은 없다. 부모가 다음처럼 바인딩 대상을 교체할 수 있다.

```swift
BoundTextField(text: editingSecond ? $second : $first)
```

이 한 줄은 실행 앱 `BridgeScreen`의 코드다. `@State`의 `first`, `second`, `editingSecond`가 같은 뷰에 있다. 버튼으로 `editingSecond`를 바꾸면 같은 필드가 다른 문자열을 편집해야 한다.

그래서 `updateUIView`의 첫 줄에서 `context.coordinator.parent = self`를 실행한다. 초기 래퍼만 계속 보관하면 화면에는 두 번째 값이 보여도 입력은 첫 번째 원본에 쓰는 오류를 만들 수 있다. 아래 테스트는 이 교체 후 첫 번째 값이 유지되는지까지 검사한다.

## 조합 중인 입력을 덮어쓰지 않는 정책

`markedTextRange`가 있으면 아직 확정하지 않은 조합 문자열이 있다. 한글이나 여러 단계 입력을 고려해 예제는 조합 중에 외부 텍스트를 덮어쓰지 않고, 미확정 문자를 원본에도 쓰지 않는다.

이 정책은 외부 변경을 나중에 적용할 큐를 구현한 것이 아니다. 조합 중 외부 변경이 오면 그 `updateUIView`는 건너뛴다. 이후 확정 입력 이벤트가 현재 필드 값을 원본에 기록할 수 있다. 동시 편집을 지원하는 제품이라면 사용자 입력 우선, 서버 변경 우선, 충돌 표시 중 어떤 정책이 필요한지 정해야 한다.

{: .note }
실제 한국어 키보드의 조합 후보 선택, 음성 입력, 붙여넣기와 선택 범위 복원은 별도 확인 대상이다. 영문 UI 테스트가 통과한 결과를 모든 입력기의 동작 보장으로 확대하지 않는다.

## 뷰가 없어질 때 연결을 해제한다

`dismantleUIView`는 target를 제거하고 delegate를 `nil`로 만든다. 이 예제는 알림 등록이나 타이머를 추가하지 않았지만, 그런 자원을 붙인 래퍼라면 시작한 구독과 종료할 구독이 어디에 있는지도 함께 정해야 한다.

화면이 새로 그려졌다는 이유로 매번 UIKit 객체를 만들거나, 제거되지 않은 Coordinator가 예전 모델을 계속 참조하게 두지 않는다. 수명 종료 시점은 SwiftUI가 representable을 제거하는 시점이며, 값이 한 번 바뀌는 시점과 다르다.

2026년 12월 3일 iPhone 18 Pro / iOS 27.2 시뮬레이터에서 hosted 테스트 4개가 성공했다. UIKit 입력과 SwiftUI의 외부 변경, 기존 Coordinator의 Binding 교체, 제거 시 target·delegate 정리, UIKit 컨테이너의 자식 소유 관계를 검사했다. 별도의 UI 테스트에서는 실제 키 입력, 외부 값 쓰기, Binding 대상 전환 후 입력, 필드 제거까지 성공했다. 프로필 화면 테스트를 포함한 UI 테스트 전체 결과는 2개 성공, 실패 0개다.

## UIKit에서 SwiftUI를 포함할 때는 컨테이너 규칙을 따른다

반대 방향은 `UIHostingController`를 사용한다. 다음은 `ProfileScreen`을 UIKit 컨트롤러의 자식으로 포함하는 실행 소스다.

```swift
import UIKit
import SwiftUI

@MainActor
final class ProfileHostController: UIViewController {
    override func viewDidLoad() {
        super.viewDidLoad()
        let child = UIHostingController(rootView: ProfileScreen())
        addChild(child)
        child.view.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(child.view)
        NSLayoutConstraint.activate([
            child.view.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            child.view.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            child.view.topAnchor.constraint(equalTo: view.topAnchor),
            child.view.bottomAnchor.constraint(equalTo: view.bottomAnchor)
        ])
        child.didMove(toParent: self)
    }
}
```

1. **addChild** 컨트롤러의 부모·자식 관계를 만든다
2. **addSubview** 자식의 뷰를 추가한다
3. **제약** 네 방향 제약을 붙인다
4. **didMove(toParent:)** 포함이 끝났음을 알린다
{: .steps}

`addChild`로 컨트롤러 관계를 만들고, 자식의 뷰를 추가한 뒤 제약을 붙이고 `didMove(toParent:)`를 호출한다. 뷰만 추가하면 컨트롤러의 부모·자식 관계까지 생기지는 않는다. 이미 내비게이션 컨트롤러가 있다면 hosting controller 자체를 push하는 방식도 선택할 수 있다.

이 컨테이너는 화면 생성과 포함을 담당한다. 프로필 요청과 로딩 상태는 앞의 SwiftUI 화면과 모델에 남아 있다.

## Preview와 실행 검증을 구분한다 {#미리보기-preview}

다운로드한 화면 파일에는 다음 미리보기 선언이 있다.

```swift
#Preview("Bridge") {
    BridgeScreen()
}
```

미리보기는 개발 중 화면을 확인하는 진입점이다. 테스트를 대신하는 인증 표시가 아니다. 이 작업에서는 Xcode 캔버스를 직접 조작하지 않았다. `#Preview`가 포함된 앱 소스의 빌드와 아래에 기록한 시뮬레이터 경로를 구분한다.

현재 예제는 iOS 17을 최소 대상으로 사용한다. `UIViewRepresentable`과 `UIHostingController` 자체는 iOS 13부터 있지만, 파일 전체의 최소 버전은 내부에서 사용하는 NavigationStack과 Observation 등 모든 API의 조건을 함께 따라야 한다.

## 정리

SwiftUI에서 UIKit으로 가는 값은 `updateUIView`가, UIKit에서 돌아오는 이벤트는 Coordinator가 전달했다. Coordinator에는 최신 Binding을 반영하고, 조합 입력과 외부 변경의 충돌 정책을 명시했다. 제거 시에는 연결한 target와 delegate를 해제한다.

상태의 원본과 바인딩을 어디에 둘지 [상태와 데이터 흐름](/swiftui/state/)에서, 입력 검증과 포커스는 [SwiftUI 폼](/swiftui/form-focus/)에서 이어서 확인할 수 있다.

## 참고

- [Apple, UIViewRepresentable](https://developer.apple.com/documentation/swiftui/uiviewrepresentable)
- [Apple, UITextInput.markedTextRange](https://developer.apple.com/documentation/uikit/uitextinput/markedtextrange)
- [Apple, UIHostingController](https://developer.apple.com/documentation/swiftui/uihostingcontroller)
- [Apple, Creating a custom container view controller](https://developer.apple.com/documentation/uikit/creating-a-custom-container-view-controller)
- [Apple, Previews in Xcode](https://developer.apple.com/documentation/swiftui/previews-in-xcode)
