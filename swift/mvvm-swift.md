---
title: "MVVM의 역할과 데이터 흐름"
parent: "Swift"
study_group: design
nav_order: 10
permalink: /swift/mvvm-swift/
last_modified_at: 2026-11-17
seo:
  type: BlogPosting
date: 2021-04-09
description: "MVVM의 책임 분리, 화면 상태 모델링, 의존성 주입과 테스트 가능한 데이터 흐름을 설명합니다."
first_written: 2021-04-09
last_modified_date: 2026-11-17
tags: [Swift, iOS, MVVM, Architecture]
---

# MVVM의 역할과 데이터 흐름
{: .no_toc }

{% include article-toc.md %}

MVVM(Model–View–ViewModel)은 화면 표시와 비즈니스 로직을 분리하는 설계 방식이다. 중요한 점은 세 글자의 순서가 호출 순서를 뜻하지 않는다는 것이다. `Model → View → ViewModel`처럼 한 방향으로만 흐르는 구조가 아니라, 각 구성 요소의 책임과 의존 관계를 정리하는 패턴에 가깝다.

## 화면 하나를 나눠 보는 예

프로필 화면에서 이름을 받아 인사말로 보여 준다고 하자. 사용자 데이터는 Model, ‘안녕하세요, 옙님’이라는 표시 규칙은 ViewModel, 실제 레이블 배치와 터치는 View의 책임으로 나눌 수 있다.

예제는 화면을 완성하는 앱 전체가 아니라 각 역할의 경계를 보여 준다. 먼저 입력이 무엇이고 어떤 상태로 바뀌는지 따라가자. 서비스 프로토콜은 실제 네트워크 대신 테스트용 응답을 넣을 수 있게 하는 약속이다.

## 각 구성 요소의 역할

- **Model**: 앱의 데이터와 비즈니스 규칙을 표현한다. 네트워크·데이터베이스 같은 서비스 계층을 포함하거나 별도로 둘 수 있다.
- **View**: 사용자에게 상태를 보여 주고 입력을 받는다. UIKit에서는 주로 `UIView`와 `UIViewController`, SwiftUI에서는 `View`가 이 역할을 맡는다.
- **ViewModel**: Model의 데이터를 화면에 맞는 형태로 가공하고, 사용자의 동작을 처리할 명령이나 메서드를 제공한다.

ViewModel은 구체적인 버튼이나 레이블을 직접 조작하지 않는 편이 좋다. 대신 View가 표시할 상태를 노출하고, View는 그 상태를 관찰해 UI를 갱신한다. 이렇게 하면 ViewModel을 UI 없이 테스트하기 쉬워진다.

## 간단한 예제

```swift
struct User {
    let name: String
    let isPremium: Bool
}

final class ProfileViewModel {
    private let user: User

    init(user: User) {
        self.user = user
    }

    var displayName: String {
        user.isPremium ? "⭐️ \(user.name)" : user.name
    }
}
```

`User`는 화면 표현을 알지 못하고, `ProfileViewModel`이 이름을 표시할 형태로 변환한다. View는 `displayName`만 사용하므로 표시 규칙이 화면 코드 곳곳에 흩어지지 않는다.

## 데이터는 어떻게 연결할까

MVVM 자체는 바인딩 기술을 정하지 않는다. UIKit에서는 클로저, delegate, KVO, Combine 등을 선택할 수 있고, SwiftUI에서는 Observation이나 상태 프로퍼티를 사용할 수 있다. 즉 MVVM과 데이터 바인딩은 같은 개념이 아니다. MVVM은 책임을 나누는 구조이고, 바인딩은 상태 변화를 전달하는 구현 방법이다.

## 화면 상태를 하나의 타입으로 모델링하기

`isLoading`, `errorMessage`, `items`를 서로 독립된 프로퍼티로 두면 모순된 상태가 만들어질 수 있다. 예를 들어 로딩 중인데 오류 메시지와 목록이 동시에 표시될 수 있다. 가능한 화면 상태를 `enum`으로 제한하면 View가 처리해야 할 경우가 명확해진다.

```swift
enum ProfileState {
    case idle
    case loading
    case loaded(name: String)
    case failed(message: String)
}

protocol UserService {
    func fetchUser() async throws -> User
}

@MainActor
final class ProfileViewModel {
    private let service: UserService
    private(set) var state: ProfileState = .idle

    init(service: UserService) {
        self.service = service
    }

    func load() async {
        state = .loading

        do {
            let user = try await service.fetchUser()
            state = .loaded(name: user.name)
        } catch {
            state = .failed(message: "프로필을 불러오지 못했습니다.")
        }
    }
}
```

앞 예제와 같은 이름이지만 별개의 예제다. 사용자 정보를 가져오는 일은 `UserService`에 맡기고, ViewModel은 화면 상태만 관리한다. (Swift 6 모드로 타입 검사를 통과하는 것을 확인했다.)

View는 상태에 따라 로딩 표시, 콘텐츠, 오류 화면 중 하나를 렌더링한다. `@MainActor`는 UI가 관찰하는 상태 변경이 메인 액터에서 일어나도록 경계를 명시한다.

## ViewModel 테스트하기

ViewModel의 장점은 화면 없이 입력과 출력을 검증할 수 있다는 점이다. 네트워크 서비스를 프로토콜로 추상화하고, ViewModel이 직접 만들지 않고 초기화할 때 밖에서 넘겨받게(의존성 주입) 하면 테스트에서는 가짜 구현을 넘겨 성공과 실패를 빠르게 재현할 수 있다.

```swift
func testPremiumUserHasStarPrefix() {
    let user = User(name: "yep", isPremium: true)
    let viewModel = ProfileViewModel(user: user)

    XCTAssertEqual(viewModel.displayName, "⭐️ yep")
}
```

테스트가 어렵다면 ViewModel이 현재 시간, 전역 싱글턴, 네트워크 같은 외부 환경에 직접 의존하고 있지 않은지 먼저 확인한다.

## 주의할 점

화면의 모든 코드를 ViewModel로 옮기면 오히려 거대한 ViewModel이 생긴다. 다음 기준이 실용적이다.

- 색상·오토 레이아웃처럼 순수한 화면 표현은 View에 둔다.
- 검증, 형식 변환, 화면 상태 결정은 ViewModel이 담당한다.
- 저장·통신은 별도 서비스나 저장소에 위임한다.
- 화면 이동은 작은 앱에서는 View Controller가, 복잡한 앱에서는 Coordinator가 맡을 수 있다.

MVVM은 Apple이 강제하는 단일 정답이 아니다. 앱의 규모와 테스트 요구에 맞춰 경계를 정하고, 의존 방향을 단순하게 유지하는 것이 핵심이다.

## 참고

- [Apple Observation](https://developer.apple.com/documentation/observation)
