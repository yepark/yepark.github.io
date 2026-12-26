---
title: "TWA로 PWA를 Android 앱으로 내기: Digital Asset Links 검증과 Bubblewrap"
description: "Trusted Web Activity가 PWA를 주소 표시줄 없이 여는 조건을 Digital Asset Links로 확인합니다. keytool로 서명 지문을 읽어 assetlinks.json을 만들고, Play 앱 서명·리디렉션·Content-Type 때문에 검증이 실패하는 경우를 실행해 봅니다. Bubblewrap으로 프로젝트를 만드는 순서도 정리합니다."
parent: iOS
study_group: web-apps
nav_order: 22
permalink: /ios/twa/
date: 2026-12-18
first_written: 2026-12-18
last_modified_at: 2026-12-18
last_modified_date: 2026-12-18
seo:
  type: BlogPosting
tags: [TWA, PWA, Android, Digital-Asset-Links, Bubblewrap]
related:
  - "/ios/universal-links/"
  - "/ios/app-attest/"
  - "/pki/x509/"
---

# TWA로 PWA를 Android 앱으로 내기: Digital Asset Links 검증과 Bubblewrap
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/7b5d052b-6f48-4e27-b8b2-65ceb3a40de0/artifact/d18956d7-d601-4402-95b8-add9ec7eeff5" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 24분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

[PWA 글](/ios/pwa/)에서 만든 웹 앱은 브라우저에서 설치할 수 있다. 그래도 사용자는 Play 스토어에서 검색해 설치하는 데 익숙하다. 웹 앱을 Android 앱 패키지로 감싸 Play에 올리는 방법이 **TWA**(Trusted Web Activity)다.

Android 앱 안에서 웹을 여는 방법은 TWA 말고도 있다. 셋을 먼저 구분한다.

| | WebView | Custom Tabs | Trusted Web Activity |
| --- | --- | --- | --- |
| 화면을 그리는 곳 | 앱에 들어간 웹 엔진 | 사용자의 브라우저 | 사용자의 브라우저 |
| 주소 표시줄 | 없다(앱이 정한다) | 있다 | 없다(전체 화면) |
| 앱이 페이지 저장소에 접근 | 앱이 JS를 넣고 쿠키를 다룰 수 있다 | 접근할 수 없다 | 접근할 수 없다. 데이터는 URL로만 넘긴다 |
| 조건 | 없다 | 없다 | 앱과 사이트가 같은 개발자라는 검증 |
{: .compare}

Chrome 문서는 TWA를 "Custom Tabs에 기반한 프로토콜로 앱에서 웹 앱 콘텐츠를 여는 새 방법"이라고 설명한다. 사용자의 브라우저가 전체 화면으로 그리므로 PWA의 서비스 워커, 푸시, 저장소가 브라우저에서와 똑같이 동작한다. 대신 주소 표시줄이 없으니 사용자가 지금 어느 사이트를 보는지 알 수 없다. 그래서 앱과 사이트가 같은 주인이라는 증명이 있을 때만 주소 표시줄을 숨긴다. 그 증명이 **Digital Asset Links**다.

## 검증이 이뤄지는 흐름

```mermaid
sequenceDiagram
    participant U as 사용자
    participant A as Android 앱<br/>(LauncherActivity)
    participant B as 브라우저(Chrome)
    participant S as 사이트
    U->>A: 앱 아이콘을 누른다
    A->>B: 시작 주소를 TWA로 열어 달라고 요청
    B->>S: GET /.well-known/assetlinks.json
    S-->>B: 패키지 이름과 서명 지문 목록
    B->>B: 설치된 앱의 패키지와 서명 인증서 지문 비교
    alt 일치하고 앱도 사이트를 가리킴
        B-->>U: 주소 표시줄 없이 전체 화면
    else 불일치 또는 파일 없음
        B-->>U: Custom Tab처럼 주소 표시줄을 보인다
    end
```

검증은 양쪽 방향이다.

- **사이트 → 앱** 사이트의 `/.well-known/assetlinks.json`이 앱의 패키지 이름과 서명 인증서의 SHA-256 지문을 적어 둔다
- **앱 → 사이트** 앱의 `AndroidManifest.xml`이 `asset_statements` 리소스로 사이트 주소를 가리킨다
{: .card-grid}

검증에 실패해도 앱이 꺼지지는 않는다. 주소 표시줄이 보이는 Custom Tab처럼 열린다. Chrome의 통합 가이드는 Digital Asset Links를 설정하기 전에 주소 표시줄이 보이는 것은 정상이라고 적어 둔다. 그래서 "앱은 잘 뜨는데 위에 주소가 보인다"가 TWA에서 가장 흔한 문의다.

브라우저가 TWA를 지원하지 않으면 어떻게 되는지도 정해져 있다. Chrome 문서에 따르면 TWA는 Android용 Chrome 72 이상에서 지원되고, 지원하지 않는 브라우저에서는 단순한 Custom Tab으로 연다. 어느 브라우저를 쓸지는 앱이 고르며, 문서는 필요한 기능을 갖췄다면 사용자의 기본 브라우저를 쓰라고 권한다.

## assetlinks.json을 만든다

Android 개발자 문서의 "Configure website associations"가 정한 형식이다.

```json
[{
  "relation": ["delegate_permission/common.handle_all_urls"],
  "target": {
    "namespace": "android_app",
    "package_name": "com.example.notes",
    "sha256_cert_fingerprints": ["CB:05:C3:2B:...:D5:89"]
  }
}]
```

같은 문서의 호스팅 조건도 그대로 옮긴다.

1. **위치** `https://도메인/.well-known/assetlinks.json`
2. **Content-Type** `application/json`
3. **HTTPS** 앱의 인텐트 필터가 HTTP를 쓰더라도 이 파일은 HTTPS로 받을 수 있어야 한다
4. **리디렉션 없음** 301, 302 없이 바로 응답해야 한다
5. **도메인마다** 여러 도메인을 연결한다면 각 도메인에 파일을 둔다
{: .steps}

[twa-assetlinks 예제 다운로드](/assets/examples/ios/twa-assetlinks.zip)는 이 조건을 미리 검사하는 스크립트다. JDK의 `keytool`과 Node 18 이상이 필요하다.

```bash
./demo.sh
```

`demo.sh`는 다음 순서로 진행한다.

1. **업로드 키** `keytool -genkeypair`로 키를 만들고 `keytool -list -v` 출력의 `SHA256:` 줄을 읽는다
2. **앱 서명 키 흉내** Play가 스토어 배포본에 쓰는 키를 대신할 두 번째 키를 만든다
3. **파일 생성** 업로드 키 지문만 넣은 파일과 두 지문을 모두 넣은 파일을 만든다
4. **호스팅 검사** 로컬 서버가 같은 파일을 여러 방식으로 내보내고, `assetlinks.mjs check`가 조건을 검사한다
{: .steps}

이 컨테이너에서 실행한 출력이다. 지문은 키를 새로 만들 때마다 달라진다.

```text
== 1. 업로드 키 만들기 (keytool)
업로드 키 SHA-256: CB:05:C3:2B:11:E4:98:90:EE:DE:7D:31:94:9B:BE:73:23:20:25:C6:65:A8:43:03:BA:D3:A5:BC:09:D1:D5:89
== 2. Play가 앱 서명에 쓰는 키를 흉내 내는 두 번째 키
앱 서명 키 SHA-256: E7:B4:65:D9:EE:47:DA:D9:2B:64:3D:58:70:F1:7B:04:7F:F2:73:0A:48:5E:8B:64:10:72:C0:44:F5:EC:06:85
== 3. 업로드 키 지문만 넣은 assetlinks.json
(위 JSON과 같은 형식, 지문 하나)
== 4. 호스팅 상태별 검사
- 정상 호스팅, 업로드 키로 서명한 테스트 APK
    PASS
- 정상 호스팅, Play가 다시 서명한 스토어 설치본
    FAIL  앱 서명 지문이 목록에 없다. 파일에 있는 지문: CB:05:C3:2B…
- 두 지문을 모두 넣은 파일, Play가 다시 서명한 스토어 설치본
    PASS
- apex 도메인이 www로 301 리디렉션
    FAIL  리디렉션 301 → https://www.example.com/.well-known/assetlinks.json (리디렉션 없이 200이어야 한다)
- 정적 호스팅이 text/plain으로 응답
    FAIL  Content-Type이 application/json이 아니다: text/plain
```

`check`는 Android의 검증 코드를 재현한 것이 아니다. 문서에 적힌 호스팅 조건과 패키지·지문 일치를 배포 전에 확인하는 도구다. 실제 검증 결과는 기기에서 확인한다(아래 "주소 표시줄이 보일 때").

### 가장 흔한 실패: Play 앱 서명

두 번째 줄이 실무에서 가장 자주 만나는 경우다. Play App Signing을 쓰면 개발자는 **업로드 키**로 서명해 올리고, Play는 그 서명을 확인한 뒤 **앱 서명 키**로 다시 서명해 사용자에게 배포한다. 내 컴퓨터의 키스토어에서 읽은 지문은 업로드 키의 것이다.

- **로컬 빌드** `bubblewrap build`나 `adb install`로 설치한 APK. 업로드 키로 서명돼 있다. 검증 통과
- **스토어 설치본** Play가 앱 서명 키로 다시 서명했다. 파일에 업로드 키 지문만 있으면 주소 표시줄이 보인다
- **해결** Android 문서대로 Play Console의 앱 서명 화면에서 앱 서명 키의 SHA-256 지문을 복사해 파일에 추가한다. 두 지문을 모두 두면 테스트 APK와 스토어 설치본이 함께 통과한다
{: .card-grid}

"테스트 기기에서는 전체 화면인데 스토어 버전만 주소 표시줄이 보인다"면 거의 이 경우다.

### 정적 호스팅에서 막히는 곳

리디렉션과 Content-Type 실패는 서버 설정 문제다. 흔한 경우를 정리한다.

| 상황 | 결과 | 고치는 방법 |
| --- | --- | --- |
| `example.com`이 `www.example.com`으로 301 | 리디렉션이라 실패 | TWA가 여는 호스트에 파일을 직접 둔다. 여러 호스트를 쓰면 호스트마다 둔다 |
| 확장자 없는 파일을 내보내는 서버 설정 | `application/octet-stream`이나 `text/plain` | `.json` 확장자를 지키고 MIME 설정을 확인한다 |
| Jekyll 같은 정적 사이트 생성기 | 점으로 시작하는 `.well-known` 폴더가 빌드에서 빠져 404 | Jekyll은 `_config.yml`의 `include: [".well-known"]`로 포함시킨다 |
| CDN이 파일을 오래 캐시 | 지문을 추가했는데 이전 파일이 나간다 | 배포 후 캐시를 비우고 실제 응답을 다시 받아 본다 |
{: .compare}

Jekyll은 점이나 밑줄로 시작하는 파일과 폴더를 기본으로 빌드에서 뺀다. GitHub Pages로 블로그를 운영하면서 TWA를 붙인다면 먼저 걸리는 곳이다.

## 앱 쪽 설정

TWA 앱은 대부분 Google의 `android-browser-helper` 라이브러리를 쓴다. Chrome의 통합 가이드가 보여 주는 핵심은 세 부분이다.

`build.gradle`의 의존성(가이드의 예시 버전은 2.2.0이다):

```groovy
implementation 'com.google.androidbrowserhelper:androidbrowserhelper:2.2.0'
```

`AndroidManifest.xml`의 시작 액티비티와 사이트 연결:

```xml
<application>
    <meta-data
        android:name="asset_statements"
        android:resource="@string/asset_statements" />

    <activity android:name="com.google.androidbrowserhelper.trusted.LauncherActivity"
        android:exported="true">
        <meta-data
            android:name="android.support.customtabs.trusted.DEFAULT_URL"
            android:value="https://notes.example.com/?source=twa" />
        <intent-filter>
            <action android:name="android.intent.action.MAIN" />
            <category android:name="android.intent.category.LAUNCHER" />
        </intent-filter>
    </activity>
</application>
```

`res/values/strings.xml`의 사이트 쪽 선언:

```xml
<string name="asset_statements">
    [{
        \"relation\": [\"delegate_permission/common.handle_all_urls\"],
        \"target\": {
            \"namespace\": \"web\",
            \"site\": \"https://notes.example.com\"}
    }]
</string>
```

`DEFAULT_URL`에 `?source=twa`를 붙이면 [PWA 글](/ios/pwa/)의 `?source=pwa`처럼 TWA로 들어온 방문을 분석에서 나눌 수 있다. `site`에는 TWA가 여는 도메인을 적는다.

## Bubblewrap으로 프로젝트를 만든다

위 설정을 손으로 쓰지 않아도 된다. **Bubblewrap**은 웹 앱 매니페스트를 읽어 TWA용 Android 프로젝트를 만들어 주는 Google의 Node CLI다. README 기준으로 Node 18 이상과 JDK 17이 필요하고, Android SDK도 있어야 한다.

```bash
npm i -g @bubblewrap/cli
bubblewrap init --manifest=https://notes.example.com/manifest.webmanifest
bubblewrap build
```

1. **init** 매니페스트에서 이름, 색, 아이콘, 시작 주소를 읽어 확인을 받고 Android 프로젝트와 `twa-manifest.json`을 만든다. 서명 키가 없으면 이때 만든다
2. **build** 테스트용 `app-release-signed.apk`와 Play 업로드용 `app-release-bundle.aab`를 만든다
3. **install** `bubblewrap install` 또는 `adb install app-release-signed.apk`로 기기에 설치한다
{: .steps}

`twa-manifest.json`은 Bubblewrap이 프로젝트를 다시 만들 때 쓰는 설정이다. 소스의 `TwaManifestJson` 타입에서 자주 손대는 항목을 고르면 다음과 같다.

| 항목 | 뜻 |
| --- | --- |
| `packageId` | Android 패키지 이름. Play에 한 번 올리면 바꿀 수 없다 |
| `host`, `startUrl` | TWA가 여는 호스트와 시작 경로 |
| `display` | `standalone`, `minimal-ui`, `fullscreen`, `fullscreen-sticky`, `browser` |
| `fallbackType` | TWA를 지원하는 브라우저가 없을 때 `customtabs` 또는 `webview` |
| `signingKey` | 키스토어 경로와 별칭 |
| `appVersionCode`, `appVersion` | Play에 올릴 버전 코드와 버전 이름 |
| `fingerprints` | assetlinks.json에 넣을 지문 목록 |
| `enableNotifications` | 웹 푸시 알림을 Android 알림으로 위임할지 |

지문 관리도 Bubblewrap이 한다. Play Console에서 복사한 앱 서명 키 지문을 추가하고 파일을 만든다.

```bash
bubblewrap fingerprint add AA:BB:...:FF --name=play
bubblewrap fingerprint generateAssetLinks
```

`bubblewrap validate --url=https://notes.example.com`은 사이트가 TWA 품질 기준을 만족하는지 검사한다. `bubblewrap doctor`는 JDK와 Android SDK 경로·버전을 확인한다.

### 웹을 고치면 앱을 다시 올려야 하나

화면은 사이트에서 오므로 웹을 배포하면 TWA 앱의 화면도 바로 바뀐다. 앱을 다시 올리는 경우는 Android 쪽 정보가 바뀔 때다. 앱 이름·아이콘·시작 주소·색처럼 `twa-manifest.json`에 들어간 값, 알림 위임 설정, 그리고 Play가 요구하는 대상 API 수준이 올라갈 때다.

## 주소 표시줄이 보일 때

1. **브라우저 확인** `adb logcat -v brief | grep -e TWAProviderPicker`로 어떤 브라우저가 TWA를 열었는지 본다. TWA를 지원하지 않는 브라우저면 Custom Tab으로 연다
2. **검증 로그** `adb logcat | grep -e OriginVerifier -e digital_asset_links`로 검증 오류를 본다
3. **파일 응답** `curl -sI https://도메인/.well-known/assetlinks.json`으로 상태 코드 200, 리디렉션 없음, `application/json`을 확인한다. 예제의 `assetlinks.mjs check`로 한 번에 볼 수 있다
4. **지문** 설치된 앱이 어느 키로 서명됐는지 확인한다. 스토어 설치본이면 Play 앱 서명 키 지문이 파일에 있어야 한다
5. **앱 쪽 선언** `asset_statements`의 `site`가 TWA가 여는 출처와 같은지 본다. `https`와 호스트까지 같아야 한다
{: .steps}

명령 1, 2는 Chrome 문서가 안내하는 로그 필터다.

## iOS에는 TWA가 없다

이 블로그는 iOS 글이 중심이라 같은 질문을 iOS 쪽에서도 받는다. iOS에는 사용자의 브라우저가 앱 화면을 대신 그리는 TWA 같은 구조가 없다. 선택지는 이렇게 갈린다.

| 하고 싶은 일 | Android | iOS |
| --- | --- | --- |
| 웹 앱을 홈 화면에 | 브라우저에서 설치 | 공유 → 홈 화면에 추가 ([PWA 글](/ios/pwa/)) |
| 웹 앱을 스토어에 | TWA로 Play에 | WKWebView로 앱을 만들되, 웹사이트를 다시 포장한 수준을 넘는 기능이 필요하다(App Store 심사 지침 4.2) |
| 사이트와 앱 연결 증명 | `assetlinks.json` | `apple-app-site-association` ([Universal Links 글](/ios/universal-links/)) |
{: .compare}

`assetlinks.json`과 `apple-app-site-association`은 하는 일이 닮았다. 둘 다 사이트의 `/.well-known/`에 "이 앱은 내 것"이라는 파일을 두고, 앱 쪽에도 사이트를 적는다. Android는 서명 인증서 지문으로, Apple은 팀 ID와 번들 ID로 앱을 가리킨다.

## 정리

- TWA는 사용자의 브라우저가 PWA를 주소 표시줄 없이 그리게 하는 Android 앱이다. 서비스 워커와 푸시가 브라우저에서와 같이 동작한다.
- 주소 표시줄을 숨기려면 사이트의 `assetlinks.json`과 앱의 `asset_statements`가 서로를 가리켜야 한다. 실패하면 Custom Tab처럼 주소 표시줄이 보인다.
- 파일은 `/.well-known/assetlinks.json`에 HTTPS, 리디렉션 없이, `application/json`으로 둔다.
- Play App Signing을 쓰면 스토어 설치본은 Play의 앱 서명 키로 서명된다. 업로드 키와 앱 서명 키 지문을 모두 넣는다.
- Bubblewrap은 `init`으로 매니페스트에서 프로젝트를 만들고, `build`로 APK와 AAB를, `fingerprint`로 지문과 assetlinks.json을 관리한다.
{: .summary}

## 참고

- [Chrome for Developers: Trusted Web Activity overview](https://developer.chrome.com/docs/android/trusted-web-activity)
- [Chrome for Developers: Trusted Web Activity quick start](https://developer.chrome.com/docs/android/trusted-web-activity/quick-start)
- [Chrome for Developers: Trusted Web Activity integration guide](https://developer.chrome.com/docs/android/trusted-web-activity/integration-guide)
- [Android Developers: Configure website associations](https://developer.android.com/training/app-links/configure-assetlinks)
- [GitHub: Bubblewrap CLI README](https://github.com/GoogleChromeLabs/bubblewrap/blob/main/packages/cli/README.md)
- [GitHub: android-browser-helper](https://github.com/GoogleChrome/android-browser-helper)
- [Apple: App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/)
