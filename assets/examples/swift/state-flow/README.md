# StateFlowStudy

Swift MVVM, 직접 만든 Box 구독, SwiftUI–UIKit 입력 연결을 함께 실행하는 학습 예제입니다. 외부 패키지 의존성이나 서버 연결은 없습니다.

## 실행 환경

2026-12-03 검증 환경: Xcode 27.2 (27B52), Swift 6.4.2, macOS 27.2.1, XcodeGen 2.49.0, iPhone 18 Pro / iOS 27.2 시뮬레이터. 패키지는 Swift tools 6.4를 요구합니다. iOS 배포 대상은 17.0, macOS는 14.0입니다. 이 최소 OS에서 직접 실행한 결과를 뜻하지 않습니다.

`ObservationToken`의 `isolated deinit` 때문에 Swift 6.2 이상 기능이 필요하며, 이 예제는 위 컴파일러에서 검증했습니다. Xcode 프로젝트의 Swift 언어 모드는 6.0이고 strict concurrency는 complete입니다.

## 코어 모델과 구독 실행

압축 해제한 `state-flow` 폴더에서 실행합니다.

```sh
swift test
swift run StateFlowProbe
```

코어 테스트 11개는 프로필 성공·실패·재시도, 취소에 협력하지 않는 서비스, 응답 순서 역전, 구독 해제·재진입·수명을 검사합니다. Probe의 표준 출력은 다음과 같습니다. 빌드 메시지는 별도로 표시될 수 있습니다.

```text
A: initial
B: initial
A: one
B: one
B: two
```

## iOS 앱과 테스트

XcodeGen 2.49.0을 설치하고 다음 명령으로 프로젝트를 생성합니다. 생성된 프로젝트와 빌드 결과는 배포 압축에 포함하지 않습니다.

```sh
xcodegen generate --spec project.yml
xcodebuild -list -project StateFlowStudy.xcodeproj
```

`StateFlowStudy.xcodeproj`를 열어 `StateFlowDemo` scheme과 사용 가능한 iOS 시뮬레이터를 선택합니다. 앱의 Profile 탭에서 실패와 재시도를, Bridge 탭에서 입력과 외부 변경·Binding 교체·필드 제거를 실행할 수 있습니다. CLI에서는 먼저 설치된 시뮬레이터 UUID를 확인합니다.

```sh
xcrun simctl list devices available
```

선택한 UUID로 아래 `SIMULATOR_UUID`를 교체합니다.

```sh
xcodebuild -project StateFlowStudy.xcodeproj -scheme StateFlowDemo \
  -destination 'platform=iOS Simulator,id=SIMULATOR_UUID' \
  -derivedDataPath /tmp/state-flow-derived-data \
  -parallel-testing-enabled NO test
```

실제 검증 결과는 코어 11개, hosted iOS 테스트 4개, UI 테스트 2개 성공입니다. UI 테스트는 영문 입력을 사용합니다. 실제 한국어 IME 조합, 음성 입력, 선택 범위 복원, 실제 서버, 실기기, Xcode Canvas 조작은 검증하지 않았습니다. `#Preview` 선언은 앱 소스의 일부로 컴파일했습니다.

## 파일 배치와 동작 범위

- `Sources/StateFlowCore`: MainActor 관찰 모델, 서비스 계약, FIFO 구독 전달과 취소 토큰.
- `Sources/StateFlowProbe`: 초기 전달과 구독별 취소의 실행 출력.
- `Tests/StateFlowCoreTests`: 수동 continuation으로 응답 순서를 통제하는 테스트.
- `iOSDemo/Sources`: SwiftUI 화면, UITextField bridge, UIHostingController 컨테이너.
- `iOSDemo/Tests`: 활성 UIWindowScene에 붙인 실제 UIKit·SwiftUI 연결 테스트.
- `iOSDemo/UITests`: 화면 상태와 키 입력의 UI 자동화.

서비스는 고정된 학습 데이터를 반환합니다. Box는 MainActor UI 용도이며 중복 제거·압력 제어·무한 피드백 차단을 제공하지 않습니다. 조합 입력 중 외부 변경을 보류하는 bridge 정책은 충돌 해결 큐가 아닙니다. 세부 선택 기준과 한계는 연결된 블로그 본문을 참고하세요.
