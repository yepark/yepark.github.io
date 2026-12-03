# FrameworkLab

동적 Greeter.framework와 이를 호출하는 UIKit 앱을 빌드한다.
기기용과 Simulator용 Archive를 XCFramework로 묶는다.

Xcode 27.2, Swift 6.4.2, XcodeGen 2.49.0, Python 3에서 실행했다. 최소 iOS 대상은 18이다.

```bash
bash build.sh
```

`build.sh`는 `build/` 안에 Archive·XCFramework·앱을 생성한다.
다시 실행할 때 이 예제의 `build/Greeter.xcframework`는 지우고 새로 만든다.
빌드 로그의 파일 경로에는 현재 폴더의 절대 경로가 나타날 수 있다.

실행 중인 테스트 Simulator의 UDID를 확인한 뒤 다음 명령에 넣는다.

```bash
xcrun simctl list devices available
python3 verify_runtime.py 11EF5219-1FAD-4C8E-B082-E02D78618E08
```

이 값은 작성 환경의 iPhone 18 Pro Max다. 다른 컴퓨터에서는 그 환경의 UDID로 바꿔야 한다.
스크립트는 `example.yep.FrameworkConsumer` 앱을 정상/프레임워크 누락 상태로 설치해 실행하고, 두 검사가 모두 성공하면 정상 앱을 다시 설치한다.
앱 복사본에서만 Greeter를 제거한다. 시뮬레이터의 다른 앱이나 실제 프로젝트를 수정하지 않는다.

실제 실행에서 `Hello from Greeter`와 누락된 프레임워크의 `Library not loaded`를 확인했다.
`file`, `vtool`, `Info.plist`로 Archive 플랫폼도 검사했다.
물리 기기 실행, 배포 서명과 App Store 제출은 검증하지 않았다.
`CODE_SIGNING_ALLOWED=NO`는 이 Simulator 실습 설정이며 기기 배포 설정이 아니다.

소스만 포함한다. Xcode 프로젝트는 `project.yml`로 재생성하며 `build/`와 Archive는 ZIP에 넣지 않았다.
