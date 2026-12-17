# BGRefreshLab

글: [BGTaskScheduler로 백그라운드 새로 고침 예약하고 디버거로 실행하기](https://yepark.github.io/ios/bg-task-scheduler/)

블로그 RSS 피드(`https://yepark.github.io/feed.xml`)를 백그라운드에서 받아 `<item>` 개수를 기록하는 SwiftUI 앱이다.
최소 배포 대상 iOS 17, Swift 6 언어 모드. Xcode와 XcodeGen이 필요하다. 외부 패키지 의존성은 없다.

```bash
xcodegen generate
xcodebuild test -project BGRefreshLab.xcodeproj -scheme BGRefreshLab \
  -destination 'platform=iOS Simulator,name=iPhone 17' \
  -derivedDataPath build CODE_SIGNING_ALLOWED=NO
```

시뮬레이터 이름은 `xcrun simctl list devices available`에서 확인해 바꾼다.
시뮬레이터는 백그라운드 작업을 지원하지 않으므로 예약이 `unavailable`로 실패한다. 테스트 하나가 이 동작을 확인한다.

실제 실행과 만료는 실기기에서 디버거 명령으로 확인한다. 순서는 글의 "실기기에서 디버거로 바로 실행한다"를 따른다.
실기기에 설치하려면 Xcode의 Signing & Capabilities에서 팀을 지정한다.

- `Support/Info.plist`: `UIBackgroundModes`(fetch)와 `BGTaskSchedulerPermittedIdentifiers`(번들 식별자 + `.refresh`)
- `Sources/RefreshScheduler.swift`: 등록·예약·실행·만료
- `Sources/FeedRefresher.swift`: 피드 받기와 취소 확인. 실행 인자 `-extraDelay 25`로 작업을 늘려 만료를 시험한다
- `Sources/LogStore.swift`: 백그라운드에서 일어난 일을 `UserDefaults`에 남긴다
- `Tests/BGRefreshLabTests.swift`: Swift Testing 테스트 여섯 개(시뮬레이터 기준)

프로젝트와 `build/` 산출물은 다시 만들 수 있어 ZIP에 넣지 않았다.
