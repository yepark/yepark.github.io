# UIKitMechanics

Coordinator의 수명과 Auto Layout의 계산 결과를 확인하는 UIKit 앱이다.
실제 계정 인증·서버 통신은 구현하지 않는다.

Xcode 27.2, Swift 6.4.2, XcodeGen 2.49.0, iOS 27.2 iPhone 18 Pro Max Simulator에서 실행했다.
최소 배포 대상은 iOS 18이다. Xcode와 XcodeGen이 필요하다.

```bash
xcodegen generate
xcodebuild test -project UIKitMechanics.xcodeproj -scheme UIKitMechanics \
  -destination 'platform=iOS Simulator,name=iPhone 18 Pro Max' \
  -derivedDataPath build -parallel-testing-enabled NO
```

설치된 시뮬레이터 이름이 다르면 `xcrun simctl list devices available`에서 이름을 확인해 바꾼다.
생성된 Xcode 프로젝트를 열고 앱을 실행하면 로그인 흐름과 우선순위 실습 화면을 볼 수 있다.

- `SceneDelegate`가 창과 루트 Coordinator를 소유한다.
- `CoordinatorFlow.swift`는 중복 진입, 완료와 실제 pop 후 정리를 담당한다.
- `PriorityRow.swift`는 251/250 Hugging과 751/750 압축 저항의 행을 만든다.
- 테스트 5개는 완료·pop 후 해제, retained-stack 불변식, 세 가지 행 크기, 모호함과 필수 제약 충돌을 검사한다.

충돌 테스트는 의도적으로 같은 뷰에 서로 다른 너비의 필수 제약 두 개를 활성화한다.
그 경고를 정상 앱 화면에 넣은 것은 아니다.
물리 기기, 실제 뒤로 스와이프·취소 제스처, 시스템 Dynamic Type 설정 변화는 재현하지 않았다.
큰 글꼴 사례는 폰트 크기를 34로 명시해 검사한다.

프로젝트와 `build/` 산출물은 재생성할 수 있어 ZIP에 포함하지 않았다. 외부 패키지 의존성은 없다.
