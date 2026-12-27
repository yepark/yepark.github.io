---
title: "iOS 프레임워크 오류 해결: No such module, Library not loaded와 XCFramework 임베드"
parent: "iOS"
study_group: testing-build
nav_order: 14
permalink: /ios/fix-framework/
last_modified_at: 2026-12-24
seo:
  type: BlogPosting
date: 2026-11-01
description: "No such module, 링크 실패, dyld Library not loaded 오류를 모듈 탐색·링크·임베드 단계로 나눠 원인을 찾습니다. 실제 Archive와 XCFramework로 임베드 누락을 재현해 확인합니다."
first_written: 2026-11-01
last_modified_date: 2026-12-24
tags: [iOS, Xcode, Framework, XCFramework]
redirect_from:
  - /ios/bitcode/
---

# iOS 프레임워크 오류 해결: No such module, Library not loaded와 XCFramework 임베드
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/afb89c72-6a89-4bac-9088-1c038c363783/artifact/81acd628-feb3-44e7-baed-abfab32bff97" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 25분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

{: .note }
2020년 8월에 처음 쓴 글을 2026년 11월에 새로 썼다. 지금 본문은 2026년에 다시 쓴 내용이다.

앱은 빌드됐는데 실행하자마자 `Library not loaded: @rpath/Greeter.framework/Greeter`로 종료된다. 컴파일러가 모듈을 찾았다는 사실과, 실행할 때 로더가 프레임워크 파일을 찾는다는 사실은 다른 조건이다.

이 글은 동적 `Greeter.framework`와 이를 사용하는 UIKit 앱을 만든다. 기기·시뮬레이터용 프레임워크를 XCFramework로 묶고 바이너리의 플랫폼을 확인한다. 마지막에는 정상 앱의 복사본에서 프레임워크를 제거해 실제 로더 오류를 재현한다. Archive와 파일 검사는 기기용 코드에 대해서도 실행했지만, 물리 기기 실행·배포 서명·App Store 제출은 검증 범위에 포함하지 않는다.

## 전체 소스로 빌드한다

[FrameworkLab 전체 소스 다운로드](/assets/examples/ios/framework-lab.zip)를 풀고 `framework-lab` 폴더에서 실행한다. Xcode 27.2, Swift 6.4.2, XcodeGen 2.49.0에서 확인했고 최소 배포 대상은 iOS 18이다. Python 3는 아래의 실행 검증 스크립트에서 사용한다.

```bash
bash build.sh
```

구성은 작다. `Sources/Greeter/Greeter.swift`는 `Hello from Greeter`를 반환하는 공개 함수를 제공한다. `Sources/Consumer/AppDelegate.swift`의 SceneDelegate가 그 함수를 호출해 레이블에 표시한다. `project.yml`은 프레임워크와 소비 앱, 임베드 의존성을 선언한다.

이 예제는 서명 없이 Simulator에서 실행한다. `CODE_SIGNING_ALLOWED=NO`를 기기 배포 설정으로 복사하지 않는다. 실제 배포는 공급자 서명, 앱의 Team과 provisioning, 배포 방식의 요구사항을 별도로 맞춰야 한다.

## 모듈 찾기, 링크하기, 임베드하기는 다른 단계다

| 단계 | 필요한 것 | 문제가 드러나는 지점 |
| --- | --- | --- |
| 모듈 가져오기 | Swift module 또는 module map과 헤더 | `No such module` 같은 컴파일 오류 |
| 링크 | 참조한 심볼의 구현과 호환되는 바이너리 | undefined symbol, 플랫폼 불일치 등 |
| 임베드 | 런타임에 필요한 동적 바이너리와 리소스의 배치 | 앱 시작 후 `dyld` 오류 등 |
{: .compare}

**정적 라이브러리**의 필요한 코드는 링크 과정에서 앱 쪽 바이너리에 포함된다. **동적 라이브러리**는 다른 파일에 남으며, 앱에는 해당 파일의 의존 경로가 기록된다. 실행 시 `dyld`가 그 의존성을 찾아 로드한다.

`.framework`는 번들 형태다. 확장자만 보고 정적·동적이라고 단정할 수 없다. XCFramework 역시 플랫폼별 정적 또는 동적 바이너리를 담을 수 있는 바깥 패키지다.

정적 코드가 앱에 링크됐다고 그 라이브러리가 사용하는 이미지·문자열·별도 리소스 번들까지 사라지는 것은 아니다. 리소스 복사와 조회 방식은 공급자의 배포 규칙을 따라야 한다. ‘정적이면 무조건 모든 것을 Do Not Embed’라는 규칙으로 리소스 요구를 생략하지 않는다.

## 두 플랫폼의 Archive를 만든다

실행한 `build.sh`의 전체 내용이다. `build/`는 이 예제가 생성한 산출물 전용 폴더다.

```bash
#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build
xcodegen generate
xcodebuild archive -project FrameworkLab.xcodeproj -scheme Greeter \
  -destination 'generic/platform=iOS' -archivePath "$PWD/build/device" \
  CODE_SIGNING_ALLOWED=NO
xcodebuild archive -project FrameworkLab.xcodeproj -scheme Greeter \
  -destination 'generic/platform=iOS Simulator' -archivePath "$PWD/build/simulator" \
  CODE_SIGNING_ALLOWED=NO
rm -rf "$PWD/build/Greeter.xcframework"
xcodebuild -create-xcframework \
  -framework "$PWD/build/device.xcarchive/Products/Library/Frameworks/Greeter.framework" \
  -framework "$PWD/build/simulator.xcarchive/Products/Library/Frameworks/Greeter.framework" \
  -output "$PWD/build/Greeter.xcframework"
xcodebuild build -project FrameworkLab.xcodeproj -scheme FrameworkConsumer \
  -destination 'generic/platform=iOS Simulator' -derivedDataPath "$PWD/build/DerivedData" \
  CODE_SIGNING_ALLOWED=NO

```

`SKIP_INSTALL=NO`는 프레임워크를 Archive의 Products 아래에 넣게 한다. `BUILD_LIBRARY_FOR_DISTRIBUTION=YES`는 Swift 모듈 인터페이스와 library evolution 지원을 켠다. 이 설정만으로 모든 미래 컴파일러와 모든 API 변경의 호환성이 보장되는 것은 아니다.

`build.sh`가 산출물을 만드는 순서는 이렇다.

1. **기기 Archive** `generic/platform=iOS`로 `build/device`를 만든다
2. **시뮬레이터 Archive** `generic/platform=iOS Simulator`로 `build/simulator`를 만든다
3. **XCFramework** 두 Archive의 `Greeter.framework`를 `-create-xcframework`로 묶는다
4. **소비 앱 빌드** `FrameworkConsumer`를 시뮬레이터용으로 빌드한다
{: .flow}

이 두 값은 `project.yml`의 Greeter 타깃에 있다. 앱을 빌드하는 scheme과, 배포할 프레임워크만 Archive하는 scheme도 나눴다. 앱 전체를 Archive한 결과에서 임의의 중간 산출물을 골라 XCFramework를 만들지 않는다.

기기에는 `generic/platform=iOS`, 시뮬레이터에는 `generic/platform=iOS Simulator`를 사용한다. CPU 이름만 `arm64`로 지정하는 것보다 플랫폼 의도가 명확하다. 실행 결과 두 Archive와 앱 빌드가 성공했고 `build/Greeter.xcframework`가 생성됐다.

## arm64가 같아도 같은 플랫폼이 아니다

다음 명령을 `framework-lab`에서 실행했다.

```bash
file build/device.xcarchive/Products/Library/Frameworks/Greeter.framework/Greeter
file build/simulator.xcarchive/Products/Library/Frameworks/Greeter.framework/Greeter
xcrun vtool -show-build build/device.xcarchive/Products/Library/Frameworks/Greeter.framework/Greeter
xcrun vtool -show-build build/simulator.xcarchive/Products/Library/Frameworks/Greeter.framework/Greeter
```

이 실행에서 `file`은 기기용을 `Mach-O 64-bit dynamically linked shared library arm64`로, 시뮬레이터용을 `arm64`와 `x86_64`를 담은 universal binary로 표시했다. 그다음 `vtool`로 읽은 핵심 값이다.

| 바이너리 | CPU | `LC_BUILD_VERSION`의 `platform` | `minos` | `sdk` |
| --- | --- | --- | --- | --- |
| 기기 | arm64 | IOS | 18.0 | 27.2 |
| 시뮬레이터 | arm64, x86_64 | IOSSIMULATOR | 18.0 | 27.2 |
{: .compare}

Apple silicon 시뮬레이터와 iPhone 모두 arm64 코드를 사용해도 빌드 플랫폼이 다르다. 아키텍처가 맞는다는 검사만으로 시뮬레이터 호환을 증명할 수 없다. 기기용과 시뮬레이터용 arm64 파일을 `lipo`로 하나로 합치는 대신 서로 다른 플랫폼 변형으로 XCFramework에 넣는다.

XCFramework의 `Info.plist`도 실제로 읽었다.

```bash
plutil -p build/Greeter.xcframework/Info.plist
```

`AvailableLibraries`에는 `ios-arm64`와 `ios-arm64_x86_64-simulator`가 있었다. 둘 다 `SupportedPlatform`은 `ios`이고, 시뮬레이터 항목에는 `SupportedPlatformVariant=simulator`가 추가되어 있었다. 하나의 Mach-O에서 CPU를 고르는 일과, XCFramework에서 플랫폼 변형을 고르는 일을 구분한다.

### 같은 framework 번들 안에 정적 코드를 만들면

비교를 위해 같은 타깃을 정적 바이너리로도 Archive했다. 기본 `build.sh`가 만드는 Greeter는 동적이고, 아래 명령은 별도의 비교 산출물을 만든다.

```bash
xcodebuild archive -project FrameworkLab.xcodeproj -scheme Greeter \
  -destination 'generic/platform=iOS Simulator' \
  -archivePath "$PWD/build/static-simulator" MACH_O_TYPE=staticlib CODE_SIGNING_ALLOWED=NO
file build/static-simulator.xcarchive/Products/Library/Frameworks/Greeter.framework/Greeter
```

`file` 출력에는 각 아키텍처의 `current ar archive`가 나왔다. 디렉터리 이름은 계속 `Greeter.framework`였지만 안쪽 코드의 형태는 달랐다. 정적·동적 여부를 확장자만으로 판정하지 않는 이유다. 이 비교에서는 정적 Archive의 형식을 확인했고, 정적 프레임워크를 넣은 별도 소비 앱의 실행까지 검증하지는 않았다.

## 소비 앱에 기록된 의존성과 포함된 파일을 따로 본다

이 실행의 Debug 빌드에서는 앱의 구현이 `FrameworkConsumer.debug.dylib`로 분리됐다. 따라서 앱 실행 파일 하나의 `otool -L` 출력만 읽으면 Greeter를 놓칠 수 있다. 다음 명령으로 두 파일을 확인했다.

```bash
app=build/DerivedData/Build/Products/Debug-iphonesimulator/FrameworkConsumer.app
otool -L "$app/FrameworkConsumer"
otool -L "$app/FrameworkConsumer.debug.dylib"
ls "$app/Frameworks"
```

앱 실행 파일에는 `@rpath/FrameworkConsumer.debug.dylib`가, debug dylib에는 `@rpath/Greeter.framework/Greeter`가 기록되어 있었다. `Frameworks` 디렉터리에는 실제 `Greeter.framework`가 있었다.

`@rpath`는 바이너리의 런타임 검색 경로를 바탕으로 해석되는 의존 경로다. 링크에 성공했다는 것은 이 이름이 기록됐다는 증거이지, 배포할 `.app` 안에 해당 파일이 있다는 증거는 아니다.

Xcode의 앱 타깃에서 동적 프레임워크를 직접 추가한다면 **Frameworks, Libraries, and Embedded Content**의 임베드 설정과 **Embed Frameworks** 복사 단계를 확인한다. 패키지 관리 도구가 이미 처리하는 복사 단계를 중복으로 만들지 않는다. 이 실습에서는 XcodeGen의 `embed: true`로 복사 의도를 선언했다.

## 프레임워크가 없을 때의 실제 실행 실패를 재현한다

실행 중인 시뮬레이터를 하나 선택해 UDID를 넘긴다. 다음 값은 이 글에서 사용한 시뮬레이터다. 로컬 환경에서는 `xcrun simctl list devices available`로 확인한 값을 넣는다.

```bash
python3 verify_runtime.py 11EF5219-1FAD-4C8E-B082-E02D78618E08
```

스크립트는 정상 앱을 설치하고 실행 로그를 읽는다. 그다음 앱을 임시 폴더에 복사하고, 복사본의 `Frameworks/Greeter.framework`만 제거해 다시 설치한다. 정상 실행과 누락 검사를 모두 마치면 정상 앱을 다시 설치한다. 다른 앱이나 개인 프로젝트의 프레임워크를 삭제하지 않는다.

프로세스 ID를 생략한 실제 결과다.

```text
Hello from Greeter
PASS: embedded Greeter executed
Library not loaded: @rpath/Greeter.framework/Greeter
PASS: removing embedded framework reproduced dyld failure
```

첫 결과는 단순히 `.app` 폴더가 있다는 확인이 아니다. 실행한 앱이 Greeter의 함수를 호출했다. 두 번째 결과에서는 같은 링크 구성을 둔 채 필요한 번들만 제거했고, 실행 시 로더가 해당 경로를 찾지 못했다.

이렇게 재현하면 `Framework Search Paths`를 바꾸는 것과 앱에 파일을 포함하는 것을 섞어 진단하지 않게 된다. 검색 경로를 추가해 컴파일러가 모듈을 찾게 만들었어도, 런타임 파일 누락은 별도로 해결해야 한다.

## 레거시 Bitcode 설정과 현재 바이너리 진단을 나눈다 {#legacy-bitcode}

Bitcode는 과거 앱과 프레임워크에 포함하던 컴파일 중간 표현이다. 오래된 빌드 문서의 `ENABLE_BITCODE`나 `-fembed-bitcode`를 현재 프로젝트에 그대로 추가하지 않는다.

Apple은 Xcode 14에서 Bitcode를 deprecated 처리하고 기본 빌드에서 제외했다. Xcode 15 릴리스 노트는 지원 제거와 `ENABLE_BITCODE`가 더 이상 효과가 없음을 명시한다. 따라서 현재의 플랫폼 불일치나 누락된 동적 프레임워크를 Bitcode 활성화로 고치려 해서는 안 된다.

레거시 프로젝트를 옮긴다면 사용자 정의 Bitcode 설정, `-fembed-bitcode` 플래그와 그 전용 검사 스크립트를 확인한다. 공급받은 오래된 바이너리는 현재 지원하는 플랫폼·아키텍처·XCFramework 변형을 기준으로 판단한다. 과거의 `__LLVM` 표시만으로 현재 기기·Simulator 호환성을 결론 내리지 않는다.

`SKIP_INSTALL`은 Bitcode 옵션이 아니다. 이 글의 프레임워크 Archive가 XCFramework 재료를 남기는 설정이며, 앱의 동적 프레임워크 임베드와도 다른 단계다. 문제를 해결하기 위해 이유 없이 YES/NO를 바꾸기보다 실제 Archive와 최종 앱 번들을 검사한다.

<details>
<summary>과거 Xcode의 Enable Bitcode 화면</summary>
<p>아래는 지원 종료 전의 설정 화면이다. 현재 Xcode에서 이 옵션을 활성화하라는 안내가 아니다.</p>
<img src="/assets/images/bitcode.png" alt="지원 종료 전 Xcode의 Enable Bitcode 설정 화면">
</details>

이 절은 Xcode 14·15의 공식 릴리스 노트로 지원 종료 이력을 확인한 내용이다. 이 글의 최신 바이너리 실행 실험을 과거 Xcode의 Bitcode 생성 재현으로 설명하지 않는다.

## 오류가 발생한 단계에 맞춰 조사한다

- **`No such module`**: 타깃 의존성, 모듈 파일·module map, 프레임워크 검색 경로와 해당 플랫폼 변형부터 확인한다.
- **링크 실패**: 심볼, 정적·동적 바이너리, 플랫폼과 아키텍처, 공급자가 요구하는 추가 라이브러리를 확인한다.
- **`Library not loaded`**: 배포할 앱 내부의 프레임워크 파일과 런타임 의존 경로를 확인한다.
- **서명 오류**: 실제 기기·배포 방식의 서명 요구와 공급자의 바이너리 서명을 별도로 확인한다. 이 글의 서명 없는 Simulator 실험으로 그 조건을 검증했다고 보지 않는다.

단계별로 따라가면 이렇게 좁힐 수 있다.

1. **모듈 가져오기에 성공하나?**
   - 아니오: `No such module`이다. 타깃 의존성, 모듈 파일·module map, 검색 경로와 플랫폼 변형을 본다
   - 예: 다음 단계로
2. **링크에 성공하나?**
   - 아니오: 심볼, 정적·동적 바이너리, 플랫폼과 아키텍처, 추가 라이브러리를 본다
   - 예: 다음 단계로
3. **실행할 때 `dyld`가 프레임워크를 찾나?**
   - 아니오: `Library not loaded`다. 앱 내부의 프레임워크 파일과 런타임 의존 경로를 본다
   - 예: 다음 단계로
4. **실행** 앱이 Greeter의 함수를 호출해 `Hello from Greeter`를 표시한다
{: .logic-flow data-title="프레임워크 오류를 단계별로 좁히는 흐름"}

검증 대상은 Debug 중간 산출물과 최종 배포 앱을 구분한다. Archive 후 내보낸 앱에서도 필요한 번들과 리소스가 있는지 확인해야 한다. Swift module interface의 호환성 문제와 바이너리 로더의 파일 누락 문제도 별도다.

## 정리

프레임워크 연동은 모듈 탐색, 링크, 임베드, 실행을 나눠 확인한다. 이번 실습에서는 실제 Archive의 플랫폼과 XCFramework 항목을 읽고, 소비 앱의 동적 의존성과 포함 파일을 대조했다. 정상 실행 뒤 프레임워크를 제거해 로더 오류도 재현했다.

다음에는 [비동기 단위 테스트와 UI 테스트](/ios/unit-test/)에서 실행 결과를 반복 검증하는 방법을 확인한다.

## 참고

- [Apple, Creating a multiplatform binary framework bundle](https://developer.apple.com/documentation/xcode/creating-a-multi-platform-binary-framework-bundle)
- [Apple, Addressing missing framework crashes](https://developer.apple.com/documentation/xcode/addressing-missing-framework-crashes)
- [Apple, Building your app to include debugging information](https://developer.apple.com/documentation/xcode/building-your-app-to-include-debugging-information)
- [Apple, Placing content in a bundle](https://developer.apple.com/documentation/bundleresources/placing-content-in-a-bundle)

- [Apple, Xcode 14 Release Notes의 Bitcode deprecation](https://developer.apple.com/documentation/xcode-release-notes/xcode-14-release-notes)
- [Apple, Xcode 15 Release Notes의 Bitcode 지원 제거](https://developer.apple.com/documentation/xcode-release-notes/xcode-15-release-notes)
