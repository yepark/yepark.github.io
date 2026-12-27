---
title: "UIKit Coordinator의 화면 흐름과 자식 수명 관리"
parent: "iOS"
study_group: screens
nav_order: 2
permalink: /ios/coordinator/
last_modified_at: 2026-12-04
seo:
  type: BlogPosting
date: 2026-11-01
description: "완성된 UIKit 예제로 Coordinator의 소유권과 화면 이동 흐름을 분석하고, 완료·뒤로 가기 시 자식 해제와 중복 진입 방지를 시뮬레이터에서 검증합니다."
first_written: 2026-11-01
last_modified_date: 2026-12-04
tags: [iOS, Swift, UIKit, Coordinator, Architecture]
---

# UIKit Coordinator의 화면 흐름과 자식 수명 관리
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/afb89c72-6a89-4bac-9088-1c038c363783/artifact/aafc7f9c-7e40-4ab9-99d4-cbd95b76d325" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 27분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

{: .note }
2021년 4월에 쓰다 만 초안을 2026년 11월에 새로 써서 처음 공개했다.

로그인 화면은 닫혔는데 로그인 흐름을 담당하던 객체는 남아 있다. 완료 버튼에서는 정리했지만 내비게이션의 뒤로 가기는 다른 경로였기 때문이다. Coordinator를 도입할 때 화면 생성 코드를 옮기는 것만으로는 이 문제가 해결되지 않는다. 흐름을 누가 소유하고, 어떤 사건을 종료로 볼지 정해야 한다.

이 글은 홈에서 로그인 화면으로 이동하는 작은 UIKit 앱을 만든다. 완료 버튼과 내비게이션 스택에서 제거되는 경로를 모두 처리하고, 자식 Coordinator와 화면이 실제로 해제되는지 검사한다. 예제의 ‘로그인’은 화면 흐름을 뜻한다. 계정 인증이나 서버 통신은 구현하지 않는다.

## 실행 가능한 앱부터 확인한다

[UIKitMechanics 전체 소스 다운로드](/assets/examples/ios/uikit-mechanics.zip)를 풀고 `uikit-mechanics` 폴더에서 실행한다. Xcode 27.2, Swift 6.4.2, XcodeGen 2.49.0과 iOS 27.2 iPhone 18 Pro Max 시뮬레이터에서 확인했다. 프로젝트의 최소 배포 대상은 iOS 18이다.

```bash
xcodegen generate
xcodebuild test -project UIKitMechanics.xcodeproj -scheme UIKitMechanics \
  -destination 'platform=iOS Simulator,name=iPhone 18 Pro Max' \
  -derivedDataPath build -parallel-testing-enabled NO
```

XcodeGen은 `project.yml`을 읽어 Xcode 프로젝트를 만든다. 설치한 시뮬레이터 이름이 다르면 `xcrun simctl list devices available`에서 이름을 확인해 바꾼다. 앱을 직접 실행하면 홈의 ‘로그인 흐름 열기’에서 이동하고 완료 버튼이나 뒤로 가기로 돌아올 수 있다. 같은 프로젝트의 레이아웃 테스트는 [Auto Layout 글](/ios/auto-layout/)에서 설명한다.

## 이동 규칙과 화면 스택의 책임을 나눈다

`UINavigationController`는 View Controller의 스택과 전환을 관리한다. Coordinator는 사용자 의도를 어떤 화면 흐름으로 연결할지 결정하는 앱의 객체다. Coordinator는 UIKit에 미리 정의된 타입이 아니며, 이 예제에는 공통 프로토콜이나 범용 라우터가 필요하지 않다.

| 소유자 | 강하게 보관하는 대상 | 이유 |
| --- | --- | --- |
| `SceneDelegate` | `AppCoordinator` | 해당 Scene의 수명 동안 이동 규칙을 유지한다 |
| `AppCoordinator` | 내비게이션 컨트롤러, 홈, 진행 중인 자식 | 루트 화면과 현재 흐름을 유지한다 |
| `LoginCoordinator` | 로그인 화면과 내비게이션 컨트롤러 | 흐름이 끝날 때까지 필요한 객체를 유지한다 |
| 내비게이션 컨트롤러 | 스택에 있는 화면 | 표시 중인 화면을 유지한다 |
{: .compare}

반대 방향의 알림에는 약한 캡처를 사용한다. 화면의 `onFinish`가 자식을 강하게 캡처하면 `자식 → 화면 → 클로저 → 자식`이라는 순환이 생긴다. 부모가 종료한 자식을 배열에서 지우지 않는 문제는 순환이 없어도 생기는 **불필요한 소유권 유지**다. 둘을 구분해야 어떤 참조를 바꿀지 판단할 수 있다.

## 루트 소유자를 앱의 시작 지점에 둔다

앱 시작 함수에서 지역 변수로 Coordinator를 만들고 끝내면, 메서드가 반환한 뒤 이동 규칙 객체가 사라질 수 있다. 실행 소스의 `SceneDelegate`는 프로퍼티로 보관한다. 앱 시작 설정은 함께 제공한 `AppDelegate`가 담당한다.

```swift
import UIKit

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {
	func application(
		_ application: UIApplication,
		configurationForConnecting session: UISceneSession,
		options: UIScene.ConnectionOptions
	) -> UISceneConfiguration {
		let configuration = UISceneConfiguration(name: nil, sessionRole: session.role)
		configuration.delegateClass = SceneDelegate.self
		return configuration
	}
}

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
	var window: UIWindow?
	private var coordinator: AppCoordinator?

	func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options: UIScene.ConnectionOptions) {
		guard let windowScene = scene as? UIWindowScene else { return }
		let window = UIWindow(windowScene: windowScene)
		let coordinator = AppCoordinator()
		self.window = window
		self.coordinator = coordinator
		window.rootViewController = coordinator.navigationController
		window.makeKeyAndVisible()
		coordinator.start()
	}
}

```

이 예제는 `SceneDelegate`가 자기 창과 Coordinator를 소유한다. Xcode 27.2로 만든 앱을 AppDelegate-only 방식으로 실행했을 때 시스템이 Scene 생명주기가 필요하다는 오류로 시작을 거부했다. 따라서 실행 소스에는 Scene 설정까지 포함했다. 여러 창에 같은 내비게이션 컨트롤러를 공유하지 않는다.

## 완료와 스택 변경을 서로 다른 종료 경로로 다룬다

다음은 실행 소스 `CoordinatorFlow.swift`의 Coordinator 두 개다. `HomeViewController`와 `LoginViewController`의 전체 구현은 다운로드에 포함되어 있다. 두 화면은 버튼 입력을 클로저로 전달하고 다음 화면의 생성 방법은 알지 못한다.

```swift
import UIKit

@MainActor
final class AppCoordinator: NSObject, UINavigationControllerDelegate {
	let navigationController = UINavigationController()
	private(set) var children: [LoginCoordinator] = []
	private let home = HomeViewController()

	func start() {
		navigationController.delegate = self
		home.onLogin = { [weak self] in self?.showLogin() }
		home.onLayout = { [weak self] in
			self?.navigationController.pushViewController(LayoutViewController(), animated: true)
		}
		navigationController.setViewControllers([home], animated: false)
	}

	func showLogin(animated: Bool = true) {
		guard children.isEmpty else { return }
		let child = LoginCoordinator(navigationController: navigationController)
		child.onFinish = { [weak self, weak child] in
			guard let self, let child else { return }
			self.navigationController.popToViewController(self.home, animated: animated)
			self.remove(child)
		}
		children.append(child)
		child.start(animated: animated)
	}

	func navigationController(
		_ navigationController: UINavigationController,
		didShow viewController: UIViewController,
		animated: Bool
	) {
		children.removeAll { child in
			!navigationController.viewControllers.contains { $0 === child.root }
		}
	}

	private func remove(_ child: LoginCoordinator) {
		children.removeAll { $0 === child }
	}
}

@MainActor
final class LoginCoordinator {
	let root = LoginViewController()
	var onFinish: (() -> Void)?
	private let navigationController: UINavigationController

	init(navigationController: UINavigationController) {
		self.navigationController = navigationController
		root.onFinish = { [weak self] in self?.onFinish?() }
	}

	func start(animated: Bool) {
		navigationController.pushViewController(root, animated: animated)
	}
}

```

`showLogin`은 다음 순서로 실행된다.

1. 이미 로그인 자식이 있으면 중복 진입을 멈춘다.
2. 자식을 만들고 완료 클로저를 연결한다.
3. `children`에 자식을 먼저 넣어 흐름의 소유권을 확보한다.
4. 자식이 자기 시작 화면을 스택에 넣는다.
{: .steps}

완료 버튼은 `화면.onFinish → 자식.onFinish → 부모의 완료 처리`를 따른다. 부모는 홈으로 돌아가고 같은 자식을 제거한다. `weak child`는 완료 클로저가 자식을 불필요하게 붙잡지 않게 한다.

내비게이션의 뒤로 가기는 완료 버튼을 누르지 않는다. 그래서 `didShow`에서 **전환 후의 실제 스택**을 읽는다. 시작 화면이 스택에서 사라진 자식만 제거한다. 화면이 사라질 예정이라는 신호만으로 제거하지 않는 이유는 인터랙티브 전환이 취소될 수 있기 때문이다.

두 종료 경로를 한 흐름으로 보면 이렇다.

1. **로그인 흐름 진행 중** `children`이 `LoginCoordinator`를 강하게 보관한다
2. **어떤 경로로 끝났나?**
   - 완료 버튼: `화면.onFinish → 자식.onFinish → 부모의 완료 처리`를 따라 홈으로 돌아가고 `remove(child)`로 자식을 제거한다. 4단계로
   - 뒤로 가기: 완료 버튼을 누르지 않으므로 `didShow`가 전환 후의 실제 스택을 읽는다. 3단계로
3. **자식의 시작 화면이 스택에 남아 있나?**
   - 있다: 전환이 취소될 수 있으므로 자식을 유지한다
   - 아니오: 그 자식을 `children`에서 제거한다
4. **해제** 자식과 로그인 화면이 해제되는지 약한 참조로 검증한다
{: .logic-flow data-title="로그인 흐름이 끝나는 두 경로"}

이 방식은 예제처럼 자식 흐름의 시작 화면이 제거되면 전체 자식 흐름도 끝나는 구조에 맞는다. 자식이 여러 내비게이션 컨트롤러를 사용하거나 루트 화면을 교체한다면 종료 조건을 다시 정의해야 한다.

## 해제는 약한 참조로 검증한다

테스트는 실제 `UIWindow`에 내비게이션 컨트롤러를 연결한다. 자식과 로그인 화면을 약한 참조로 기록하고 완료 후 `nil`인지 검사한다. 배열 개수만 0인 것과 객체가 해제된 것은 같은 증거가 아니다.

```swift
let app = AppCoordinator()
let window = try await host(app)
app.showLogin(animated: false)
try await waitUntil {
	app.navigationController.topViewController?.isViewLoaded == true
		&& app.navigationController.topViewController?.view.window != nil
}
weak var child = app.children.first
weak var screen = child?.root
autoreleasepool { app.children.first?.root.onFinish?() }
try await waitUntil { screen == nil }
XCTAssertTrue(app.children.isEmpty)
XCTAssertEqual(app.navigationController.viewControllers.count, 1)
XCTAssertNil(child)
XCTAssertNil(screen)
```

`host`와 `waitUntil`은 테스트 파일에 들어 있다. 테스트는 `async throws` 함수다. `Task.sleep`으로 메인 액터를 양보하면서 표시와 해제 조건을 기다린다. push·pop 호출 직후의 같은 호출 스택 안에서 해제를 검사하면 UIKit이 전환을 마치기 전일 수 있다. 실제 실행에서는 다음 조건을 확인했다.

```text
FLOW finish: stack=1 children=0 childNil=true screenNil=true
FLOW pop: children=0 childNil=true screenNil=true
FLOW retained stack: children=1 duplicate start ignored
Executed 5 tests, with 0 failures
```

완료 없이 `popViewController(animated: false)`만 호출한 테스트도 자식과 화면이 해제되는지 확인한다. 다른 테스트는 시작 화면이 스택에 남아 있을 때 `didShow`를 호출해 자식을 유지하고, 두 번째 로그인 시작을 무시하는지 확인한다.

{: .note }
여기서 실행한 것은 UIKit의 비애니메이션 push·pop과 전환 후 스택의 수명 조건이다. 손가락으로 뒤로 스와이프하거나 도중에 취소하는 제스처를 자동 재생하지는 않았다. ‘시작 화면이 스택에 남아 있으면 유지한다’는 테스트와 실제 제스처 재현을 같은 검증으로 표현하지 않는다.

## 도입할 때 늘어나는 책임도 계산한다

화면 생성과 진입 조건이 여러 곳에 흩어져 있다면 Coordinator가 이동 경로를 읽고 검사할 지점을 만든다. 반대로 한 화면에서 상세 화면 하나만 여는 앱은 별도 객체 없이도 흐름을 분명하게 유지할 수 있다. 배열, 완료 콜백, delegate를 관리하는 코드도 유지보수 비용이다.

이 예제는 내비게이션 delegate를 부모가 독점한다. 다른 객체가 delegate를 교체하면 뒤로 가기 정리가 끊어진다. 커스텀 전환 등으로 delegate가 이미 있다면 그 객체에서 생명주기 알림을 전달하도록 책임을 정한다. 서로 delegate를 덮어쓰는 방식으로 해결하지 않는다.

모달 `present`·`dismiss`에는 내비게이션 스택이 없다. 따라서 이 코드를 그대로 적용하지 않는다. 명시적인 dismiss 완료와 `UIAdaptivePresentationControllerDelegate`의 사용자 dismiss 알림을 같은 정리 함수로 모으는 별도 설계가 필요하다. 이 글의 실행 예제는 push 흐름으로 범위를 제한한다.

Coordinator에는 화면 생성과 흐름 선택을 남긴다. 네트워크 응답 가공, 입력 검증, 목록 상태까지 모으면 객체가 다시 커진다. 그런 데이터 흐름은 [MVVM](/swift/mvvm-swift/)의 경계와 함께 판단한다.

## 정리

Coordinator의 핵심은 이동 호출을 모으는 것에 더해 **흐름의 소유자와 종료 조건을 명시하는 것**이다. 부모는 진행 중인 자식을 유지하고, 화면의 의도는 약한 클로저로 받는다. 완료와 스택 변경을 각각 처리한 뒤, 테스트에서는 자식과 화면의 해제까지 확인한다.

다음에는 같은 실습 앱의 [Auto Layout](/ios/auto-layout/)에서 제약 우선순위가 실제 프레임을 어떻게 바꾸는지 확인한다.

## 참고

- [Apple, Scene 기반 생명주기로 전환하기](https://developer.apple.com/documentation/uikit/transitioning-to-the-uikit-scene-based-life-cycle)
- [Apple UINavigationController](https://developer.apple.com/documentation/uikit/uinavigationcontroller)
- [Apple UINavigationControllerDelegate](https://developer.apple.com/documentation/uikit/uinavigationcontrollerdelegate)
- [Apple UIAdaptivePresentationControllerDelegate](https://developer.apple.com/documentation/uikit/uiadaptivepresentationcontrollerdelegate)
- [Soroush Khanlou, Coordinators Redux](https://khanlou.com/2015/10/coordinators-redux/)
