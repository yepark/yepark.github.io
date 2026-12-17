# Mac에서 실행하고 글에 붙일 것

글 파일: `ios/bg-task-scheduler.md` — `<!-- RUN-ON-MAC: ... -->` 표시 4곳.

## 1. 버전과 시뮬레이터 테스트

```bash
cd assets/examples/ios/bg-refresh
xcodebuild -version
xcodegen --version
xcrun simctl list devices available | grep iPhone
xcodegen generate
xcodebuild test -project BGRefreshLab.xcodeproj -scheme BGRefreshLab \
  -destination 'platform=iOS Simulator,name=iPhone 17' \
  -derivedDataPath build CODE_SIGNING_ALLOWED=NO 2>&1 | tee test.txt
grep -E "Test (run|case|Suite)|✔|✘|passed|failed" test.txt
```

| 글의 위치 | 붙일 것 |
| --- | --- |
| "예제 앱을 만든다" | "Xcode xx.x, XcodeGen x.y.z, iOS xx.x 시뮬레이터와 iOS xx.x iPhone에서 확인했다." 한 문장 |
| "시뮬레이터는 예약을 거절한다" | 테스트 결과 요약(테스트 이름별 통과/실패와 전체 개수). 시뮬레이터 이름을 바꿨다면 글의 명령도 고친다 |

`simulatorRejectsSubmit`이 실패하면(시뮬레이터가 예약을 받아 주면) 그 결과를 그대로 알려 준다. 글의 해당 절을 고쳐야 한다.

## 2. 실기기 (디버거 명령)

`BGRefreshLab.xcodeproj`를 열고 Signing & Capabilities에서 팀을 지정한 뒤 iPhone에 실행한다.
설정 → 일반 → 백그라운드 앱 새로 고침이 켜져 있어야 한다.

### 실행 시뮬레이션

1. `RefreshScheduler.swift`의 `LogStore.shared.append("예약: ...")` 줄에 중단점
2. 앱에서 "15분 뒤로 예약" → 중단점에서 멈춤
3. LLDB 콘솔(식별자는 앱 기록의 "등록:" 줄 값):
   ```
   e -l objc -- (void)[[BGTaskScheduler sharedScheduler] _simulateLaunchForTaskWithIdentifier:@"example.yep.BGRefreshLab.refresh"]
   ```
4. 계속 실행 → 앱의 "기록" 섹션을 캡처하거나 글자로 옮긴다

글의 "실기기에서 디버거로 바로 실행한다" 표시 자리에 "시스템이 작업을 시작함"부터 "setTaskCompleted(success: …)"까지의 기록 줄을 붙인다.

### 만료 시뮬레이션

1. 스킴 → Run → Arguments Passed On Launch에 `-extraDelay` 와 `25`를 한 줄로(`-extraDelay 25`) 넣고 다시 실행
2. 위와 같이 실행 시뮬레이션
3. 기록에 "25초 더 기다린다"가 보이면 Xcode 일시 정지
4. LLDB 콘솔:
   ```
   e -l objc -- (void)[[BGTaskScheduler sharedScheduler] _simulateExpirationForTaskWithIdentifier:@"example.yep.BGRefreshLab.refresh"]
   ```
5. 계속 실행 → 기록 줄을 글의 "만료를 일으켜 본다" 표시 자리에 붙인다
6. 끝나면 `-extraDelay` 인자를 지운다

## 확인해 둘 점

- 빌드 경고·오류가 나면 그대로 알려 준다. 특히 `RefreshScheduler.handle`에서 `refreshTask`를 `Task { }`에 캡처하는 부분,
  `expirationHandler = { @Sendable in ... }`, `register(using: .main)` 클로저가 Swift 6 언어 모드에서 문제없이 컴파일되는지 본다.
- 만료 시뮬레이션에서 "만료 처리기 호출" → "백그라운드: 취소됨" → "setTaskCompleted(success: false)" 순서가 나오는지 본다.
  기록은 최신이 위에 오므로 화면에서는 거꾸로 보인다.
- 실행 결과가 글의 설명과 다르면 결과를 기준으로 글을 고친다.

소스를 고쳤다면 ZIP을 다시 만든다(RUN_ON_MAC.md는 넣지 않는다).

```bash
cd assets/examples/ios
zip -qr bg-refresh.zip bg-refresh -x "bg-refresh/RUN_ON_MAC.md"
```
