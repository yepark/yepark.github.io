---
title: "PWA 만들기: 매니페스트와 서비스 워커로 설치·오프라인 지원하고 iOS와 비교하기"
description: "웹 앱 매니페스트로 설치 조건을 채우고, 서비스 워커의 설치·대기·활성화 단계와 캐시 전략을 오프라인 메모 예제로 구현합니다. Chrome의 설치 조건과 iOS 26의 홈 화면 웹 앱이 어떻게 다른지도 정리합니다."
parent: iOS
study_group: web-apps
nav_order: 21
permalink: /ios/pwa/
date: 2026-12-18
first_written: 2026-12-18
last_modified_at: 2026-12-18
last_modified_date: 2026-12-18
seo:
  type: BlogPosting
tags: [PWA, Service-Worker, Web-App-Manifest, Safari, Chrome]
related:
  - "/ios/universal-links/"
  - "/ios/bg-task-scheduler/"
  - "/ios/urlsession/"
---

# PWA 만들기: 매니페스트와 서비스 워커로 설치·오프라인 지원하고 iOS와 비교하기
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/7b5d052b-6f48-4e27-b8b2-65ceb3a40de0/artifact/deb23ea8-53c7-4454-bd5a-d29f111b9d5e" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 21분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

간단한 사내 도구나 이벤트 페이지를 앱으로 만들자는 이야기가 나오면, 네이티브 앱 두 벌과 스토어 심사부터 떠오른다. 그런데 요구 사항이 "홈 화면 아이콘으로 열리고, 지하철에서 연결이 끊겨도 화면이 뜨면 된다" 정도라면 웹 페이지 하나로 해결할 수 있다. 이렇게 설치하고 오프라인에서도 열리도록 만든 웹 앱을 **PWA**(Progressive Web App)라고 부른다.

PWA는 규격 하나의 이름이 아니다. 두 가지 웹 기술을 묶어 부르는 말이다.

- **웹 앱 매니페스트** 앱 이름, 아이콘, 시작 주소, 브라우저 UI를 숨길지 같은 "설치된 모습"을 적은 JSON 파일
- **서비스 워커** 페이지와 네트워크 사이에서 요청을 가로채는 스크립트. 저장해 둔 파일로 응답하면 오프라인에서도 화면이 뜬다
{: .card-grid}

이 글은 메모를 저장하는 작은 화면을 PWA로 만든다. 매니페스트를 Chrome의 설치 조건에 맞추고, 서비스 워커의 수명 주기와 캐시 전략을 구현한 뒤, iOS의 홈 화면 웹 앱과 무엇이 다른지 정리한다. Android 앱 안에 PWA를 넣어 Play 스토어에 올리는 방법은 [TWA 글](/ios/twa/)에서 이어서 다룬다.

## 예제를 받는다

[pwa-offline 전체 소스 다운로드](/assets/examples/ios/pwa-offline.zip)를 풀면 정적 파일과 Node 스크립트 세 개가 들어 있다. Node 18 이상이면 따로 설치할 패키지가 없다.

```bash
node check-manifest.mjs   # 매니페스트와 아이콘 검사
node test-sw.mjs          # 브라우저 없이 서비스 워커 분기 검사
node server.mjs           # http://localhost:8080/
```

| 파일 | 역할 |
| --- | --- |
| `manifest.webmanifest` | 이름, 시작 주소, 표시 방식, 아이콘 |
| `sw.js` | 화면 파일을 버전별 캐시에 저장하고 요청 종류별로 응답한다 |
| `app.js` | 메모를 `localStorage`에 저장하고 서비스 워커를 등록한다 |
| `server.mjs` | 매니페스트를 `application/manifest+json`으로, `sw.js`를 `no-cache`로 내보내는 로컬 서버 |

서비스 워커는 HTTPS 같은 보안 출처(secure context)에서만 등록된다. `localhost`는 HTTP여도 보안 출처로 취급되므로 로컬에서는 인증서 없이 확인할 수 있다. 실제 배포에는 HTTPS가 필요하다.

## 매니페스트: 설치된 모습을 적는다

```json
{
  "id": "/",
  "name": "오프라인 메모",
  "short_name": "메모",
  "start_url": "/?source=pwa",
  "scope": "/",
  "display": "standalone",
  "background_color": "#ffffff",
  "theme_color": "#2563eb",
  "lang": "ko",
  "icons": [
    { "src": "/icons/icon-192.png", "sizes": "192x192", "type": "image/png" },
    { "src": "/icons/icon-512.png", "sizes": "512x512", "type": "image/png" },
    { "src": "/icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable" }
  ]
}
```

HTML에는 `<link rel="manifest" href="/manifest.webmanifest">` 한 줄로 연결한다.

- **name, short_name** 설치 화면과 홈 화면 아이콘 아래에 쓰인다. 아이콘 아래 공간이 좁으면 `short_name`이 쓰인다
- **start_url** 홈 화면 아이콘으로 열 때의 주소. 예제는 `?source=pwa`를 붙여 설치본에서 연 방문을 분석에서 구분한다
- **display** `standalone`이면 주소 표시줄 없이 별도 창으로 열린다. `browser`면 일반 탭과 같다
- **id** 앱을 구분하는 값. 나중에 `start_url`을 바꿔도 같은 앱으로 취급되게 하려면 처음부터 고정해 둔다
- **purpose: maskable** Android가 아이콘을 원·둥근 사각형으로 잘라 쓸 때를 위한 아이콘. 잘려도 되는 여백을 둔 그림을 따로 지정한다
{: .card-grid}

### Chrome이 설치를 권하는 조건

web.dev의 "What does it take to be installable?" 문서는 Chrome이 설치를 권하기(`beforeinstallprompt` 이벤트를 보내기) 전에 확인하는 조건을 이렇게 적는다.

1. **아직 설치되지 않았다**
2. **사용자 참여** 페이지를 한 번 이상 클릭하거나 탭했고, 30초 이상 보았다(이전 방문 포함)
3. **HTTPS로 제공된다**
4. **매니페스트** `name` 또는 `short_name`, 192px과 512px 아이콘, `start_url`, `display`가 `fullscreen`·`standalone`·`minimal-ui`·`window-controls-overlay` 중 하나, `prefer_related_applications`가 없거나 `false`
{: .steps}

예전에는 오프라인 응답을 내는 서비스 워커도 조건이었다. Chrome 블로그의 "Revisiting Chrome's installability criteria"에 따르면 메뉴에서 직접 설치하는 경로에서는 Android Chrome 108, 데스크톱 Chrome 112부터 서비스 워커의 `fetch` 처리기를 요구하지 않는다. 다만 설치는 겉모습일 뿐이다. 연결이 끊겼을 때 화면을 띄우는 일은 여전히 서비스 워커가 한다.

`check-manifest.mjs`는 이 중 파일로 확인할 수 있는 4번 항목을 검사한다. 아이콘은 매니페스트에 적힌 크기를 믿지 않고 PNG 헤더에서 실제 픽셀 크기를 읽는다. 이 컨테이너에서 실행한 결과다.

```text
PASS  name 또는 short_name
PASS  start_url
PASS  display가 설치형 값 (standalone)
PASS  prefer_related_applications가 true가 아님
PASS  192px 아이콘 /icons/icon-192.png 실제 크기 192x192
PASS  512px 아이콘 /icons/icon-512.png 실제 크기 512x512
HTTPS와 사용자 참여 조건은 배포한 페이지에서 브라우저가 판단한다.
```

`sizes`에 "512x512"라고 써 두고 실제로는 256px 그림을 넣는 실수가 흔하다. 브라우저는 실제 크기를 보므로 설치 조건을 통과하지 못한다.

## 서비스 워커의 수명 주기

서비스 워커는 페이지와 따로 산다. 페이지가 `register()`로 스크립트 주소를 알려 주면 브라우저가 내려받아 설치하고, 준비가 끝난 버전이 페이지를 **제어**(control)한다. 제어받는 페이지의 요청만 `fetch` 이벤트로 들어온다.

```mermaid
stateDiagram-v2
    [*] --> installing: register() 또는 바이트가 달라진 새 스크립트
    installing --> redundant: install의 waitUntil 거부
    installing --> waiting: 설치 성공, 이전 버전이 아직 페이지를 제어 중
    installing --> activating: 설치 성공, 제어 중인 이전 버전 없음
    waiting --> activating: 이전 버전을 쓰는 탭이 모두 닫힘 또는 skipWaiting()
    activating --> activated: activate의 waitUntil 완료
    activated --> redundant: 새 버전이 활성화됨
```

web.dev의 "The service worker lifecycle" 문서에서 실무에 영향을 주는 규칙만 추리면 다음과 같다.

- **install** 버전마다 한 번 온다. `event.waitUntil()`에 넘긴 Promise가 거부되면 그 버전은 버려지고 페이지를 제어하지 않는다
- **waiting** 새 버전이 설치돼도 이전 버전이 제어하는 탭이 하나라도 있으면 기다린다. 새로 고침만으로는 넘어가지 않는다
- **activate** 이전 버전이 물러난 뒤라 이전 캐시를 지우기 좋은 때다
- **첫 방문** 서비스 워커 없이 열린 페이지는 그 방문 동안 제어받지 않는다. 다음 이동부터 제어된다
- **업데이트 확인** 범위 안의 페이지로 이동할 때 스크립트를 다시 받아, 한 바이트라도 다르면 새 버전으로 설치한다. Chrome 68부터는 이 확인에서 HTTP 캐시 헤더를 기본으로 무시한다
- **scope** 기본 범위는 스크립트가 있는 폴더다. `/js/sw.js`는 `/js/` 아래만 제어하므로 예제는 `sw.js`를 루트에 둔다
{: .card-grid}

### 설치와 활성화

```javascript
const VERSION = 'v1';
const CACHE = `shell-${VERSION}`;
const SHELL = ['/', '/index.html', '/app.js', '/app.css', '/offline.html',
  '/manifest.webmanifest', '/icons/icon-192.png', '/icons/icon-512.png'];

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((key) => key.startsWith('shell-') && key !== CACHE)
        .map((key) => caches.delete(key))))
  );
});
```

화면에 필요한 파일, 즉 **app shell**을 설치 단계에서 미리 캐시에 넣는다. `cache.addAll()`은 목록 중 하나라도 받지 못하면 거부되고, 그러면 설치 전체가 실패한다. 반쯤 저장된 버전이 페이지를 제어하는 일은 생기지 않는다.

캐시 이름에 버전을 넣는 이유는 `activate`에서 이전 버전을 골라 지우기 위해서다. 파일 하나를 고쳐 배포할 때는 `VERSION`을 올린다. 그러면 `sw.js`의 바이트가 달라져 브라우저가 새 버전을 설치한다.

## 요청마다 다른 캐시 전략

```javascript
self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (request.mode === 'navigate') {
    event.respondWith(networkFirst(request));
  } else {
    event.respondWith(cacheFirst(request));
  }
});
```

```mermaid
flowchart TD
    A[fetch 이벤트] --> B{GET이고 같은 출처인가}
    B -- 아니오 --> C[respondWith 안 함<br/>브라우저가 직접 처리]
    B -- 예 --> D{페이지 이동인가<br/>mode = navigate}
    D -- 예 --> E[네트워크 먼저]
    E -- 성공 --> F[응답을 캐시에 갱신하고 반환]
    E -- 실패 --> G{저장본이 있나<br/>쿼리 무시}
    G -- 예 --> H[저장본 반환]
    G -- 아니오 --> I[offline.html 반환]
    D -- 아니오 --> J{캐시에 있나}
    J -- 예 --> K[저장본 반환]
    J -- 아니오 --> L[네트워크로 받기]
```

- **페이지 이동은 네트워크 먼저** HTML은 자주 바뀐다. 연결돼 있으면 최신을 받고 캐시도 갱신한다. 끊겼을 때만 저장본을 쓴다
- **정적 파일은 캐시 먼저** JS·CSS·아이콘은 설치 때 버전과 함께 저장했다. 저장본이 있으면 네트워크를 기다리지 않는다
- **나머지는 건드리지 않는다** POST나 다른 출처 요청을 가로채면 실패 처리까지 떠안게 된다. `respondWith`를 부르지 않으면 브라우저가 평소처럼 처리한다
{: .card-grid}

홈 화면에서 열면 `start_url`인 `/?source=pwa`로 이동한다. 설치 때 저장한 키는 `/`이므로, 오프라인 분기에서 `ignoreSearch: true`로 쿼리를 무시하고 찾는다. 이것을 빠뜨리면 홈 화면 아이콘으로 연 첫 화면만 오프라인 안내가 나오는 일이 생긴다.

메모 데이터는 서비스 워커가 아니라 페이지의 `localStorage`에 둔다. 캐시는 화면 파일을 위한 곳이고, 사용자 데이터를 섞으면 버전을 올릴 때 `activate`가 데이터까지 지운다.

## 브라우저 없이 분기를 확인한다

`test-sw.mjs`는 `sw.js`를 고치지 않고 Node의 `vm`에서 실행한다. `caches`와 `fetch`는 가짜로 바꾸고, 네트워크는 `online` 변수로 끊는다. Node의 `Request`는 `mode`를 `navigate`로 만들 수 없어서 페이지 이동 요청만 그 값을 덮어썼다. 브라우저 동작을 재현한 것이 아니라 **sw.js의 분기 코드가 의도대로 갈리는지** 보는 검사다. 이 컨테이너에서 실행한 출력이다.

```text
1) v1 설치 후 캐시: shell-v1 (8개 파일)
2) 온라인 페이지 이동 / : 200 오프라인 메모
3) 오프라인 홈 화면 실행 /?source=pwa : 오프라인 메모 (쿼리를 무시하고 / 저장본)
4) 오프라인 처음 보는 주소 /settings : 오프라인
5) 오프라인 /app.js : 저장본 1220바이트
6) POST /api/notes : respondWith 안 함 (브라우저가 직접 처리)
7) v2 설치 직후 캐시: shell-v1, shell-v2 (v1 화면이 아직 열려 있으면 v2는 대기)
8) v2 활성화 후 캐시: shell-v2
9) 없는 파일이 든 v3 설치: 실패 → addAll 실패: /missing.png 404
   v3 실패 뒤 캐시: shell-v2, shell-v3
```

7과 8 사이가 waiting 단계다. 두 버전의 캐시가 잠시 함께 있다가 v2가 활성화될 때 v1 캐시가 지워진다. 9는 목록에 없는 파일 하나가 설치 전체를 실패시키는 모습이다. `caches.open()`이 먼저 불려 빈 `shell-v3` 캐시가 남는데, 다음에 정상 버전이 활성화되면 `shell-`로 시작하는 다른 이름이라 함께 지워진다.

### 실제 브라우저에서 확인하는 순서

1. **서버 실행** `node server.mjs`로 띄우고 Chrome에서 `http://localhost:8080/`을 연다
2. **매니페스트** DevTools → Application → Manifest에서 이름·아이콘과 설치 관련 경고를 본다
3. **서비스 워커** Application → Service workers에서 상태가 activated인지, 페이지가 제어되는지 본다. 첫 방문이면 한 번 새로 고친다
4. **캐시** Application → Cache storage에 `shell-v1`과 파일 8개가 있는지 본다
5. **오프라인** Service workers의 Offline을 켜거나 Network 패널에서 Offline을 골라 새로 고친다. `/settings`처럼 처음 보는 주소로도 이동해 본다
6. **업데이트** `sw.js`의 `VERSION`을 `v2`로 바꾸고 새로 고친다. 새 버전이 waiting으로 남는 것을 확인한 뒤 탭을 닫았다 다시 연다
{: .steps}

개발 중에는 Service workers 패널의 "Update on reload"를 켜 두면 새로 고칠 때마다 대기 없이 새 버전이 활성화된다. 사용자 환경에서는 이 옵션이 없으므로, 배포 전에 한 번은 꺼 놓고 대기 단계를 확인한다.

## 업데이트를 사용자에게 알린다

새 버전이 waiting에 머무는 동안 사용자는 이전 화면을 계속 본다. 예제는 `updatefound` 이벤트에서 "앱을 모두 닫았다가 다시 열면 적용됩니다"라고만 알린다.

```javascript
const registration = await navigator.serviceWorker.register('/sw.js');
registration.addEventListener('updatefound', () => {
  document.querySelector('#sw-version').textContent =
    '새 버전을 받았습니다. 앱을 모두 닫았다가 다시 열면 적용됩니다.';
});
```

바로 바꾸고 싶다면 새 서비스 워커가 `self.skipWaiting()`을 부르게 한다. 대신 web.dev 문서가 경고하듯, 이전 버전으로 열린 페이지가 새 버전의 캐시에서 파일을 받게 되어 HTML과 JS 버전이 섞일 수 있다. 화면 구조가 바뀌는 배포라면 "새로 고침" 버튼을 보여 주고, 사용자가 누를 때 `skipWaiting`을 요청한 뒤 페이지를 다시 읽는 방식이 안전하다.

## iOS의 홈 화면 웹 앱은 다르게 동작한다

Safari에는 `beforeinstallprompt` 같은 설치 권유 이벤트가 없다. 사용자가 공유 메뉴에서 "홈 화면에 추가"를 직접 고른다. 무엇이 어떻게 열리는지는 iOS 버전마다 바뀌었다.

| | Chrome (Android·데스크톱) | Safari (iOS 26, iPadOS 26) |
| --- | --- | --- |
| 설치 시작 | 브라우저가 조건을 보고 설치를 권하거나 메뉴에서 설치 | 사용자가 공유 메뉴 → 홈 화면에 추가 |
| 매니페스트 | 설치 권유의 조건 | 없어도 된다. 있으면 아이콘 등을 가져다 쓴다 |
| 서비스 워커 | 메뉴 설치에는 불필요(108·112부터), 오프라인에는 필요 | 홈 화면 웹 앱에 요구된 적이 없다. 오프라인에는 필요 |
| 별도 창으로 열림 | `display` 값에 따른다 | 기본으로 모든 사이트가 웹 앱으로 열린다. 추가할 때 "Open as Web App"을 끄면 일반 Safari로 연다 |
| 웹 푸시 | 지원 | iOS 16.4부터 홈 화면에 추가한 웹 앱만, 사용자 동작에 대한 응답으로 권한 요청 |
{: .compare}

WebKit의 "WebKit Features in Safari 26.0" 글은 iOS 26과 iPadOS 26에서 **홈 화면에 추가한 모든 웹사이트가 기본으로 웹 앱으로 열린다**고 밝혔다. 매니페스트는 더 이상 필요 없고, 있으면 그 내용(예: 아이콘)이 반영된다. 글의 표현으로는 Safari의 "설치 가능" 조건이 0개가 됐다.

웹 푸시는 iOS·iPadOS 16.4에서 들어왔다. WebKit 블로그의 "Web Push for Web Apps on iOS and iPadOS"에 따르면 **홈 화면에 추가한 웹 앱**만 알림 권한을 요청할 수 있고, 요청은 구독 버튼을 누르는 것 같은 사용자 동작에 대한 응답이어야 한다. 같은 버전에서 `navigator.setAppBadge()`로 아이콘 배지를 다는 Badging API와 매니페스트의 `id`도 지원됐다. 그리고 웹 브라우저 권한(entitlement)을 가진 다른 브라우저 앱도 공유 메뉴에서 홈 화면에 추가할 수 있게 됐다.

iOS 앱 개발자로서 기억할 점은 세 가지다.

- **푸시 버튼 위치** Safari 탭에서는 푸시 권한을 요청할 수 없다. "홈 화면에 추가하면 알림을 받을 수 있다"는 안내를 먼저 보여 준다
- **저장소는 따로** 홈 화면 웹 앱은 Safari 탭과 저장소를 공유하지 않는다고 가정하고, 로그인 상태를 다시 확인하는 흐름을 둔다
- **아이콘** `apple-touch-icon` 링크를 함께 두면 매니페스트 아이콘을 읽지 않는 이전 버전에서도 아이콘이 나온다. 예제의 `index.html`이 그렇게 한다
{: .card-grid}

저장소 분리는 WebKit 글에서 확인한 내용이 아니라 보수적으로 잡은 가정이다. 대상 iOS 버전의 실기기에서 로그인 유지 여부를 직접 확인하는 것이 확실하다.

## 네이티브 앱 대신 PWA를 고를 때

| 필요한 것 | PWA로 충분한가 |
| --- | --- |
| 홈 화면 아이콘, 주소 표시줄 없는 화면 | 충분하다 |
| 오프라인에서 화면 열기, 마지막 데이터 보기 | 서비스 워커와 캐시로 가능 |
| 알림 | Android는 가능. iOS는 홈 화면에 추가한 뒤에만 |
| 스토어 검색 노출 | Android는 [TWA](/ios/twa/)로 Play에 올릴 수 있다. App Store 심사 지침 4.2는 웹사이트를 다시 포장한 수준을 넘는 기능을 요구한다 |
| 백그라운드에서 주기적으로 데이터 받기 | iOS 웹 앱에는 [BGTaskScheduler](/ios/bg-task-scheduler/) 같은 수단이 없다 |
| Keychain, Secure Enclave, 블루투스 같은 기기 기능 | 네이티브 앱이 필요하다 |

## 자주 하는 실수

| 실수 | 증상 | 고치는 방법 |
| --- | --- | --- |
| `sw.js`를 `/js/` 폴더에 둔다 | 루트 페이지가 제어되지 않는다 | 루트에 두거나 서버에서 `Service-Worker-Allowed` 헤더로 범위를 넓힌다 |
| `VERSION`을 안 올리고 JS만 고쳐 배포 | 캐시 먼저 전략 때문에 사용자는 계속 옛 JS를 받는다 | 배포마다 버전을 올려 `sw.js` 바이트가 바뀌게 한다 |
| 캐시 목록에 빌드 산출물 이름을 손으로 적는다 | 해시가 붙은 파일 이름이 바뀌어 `addAll`이 404로 설치 실패 | 빌드 도구가 목록을 생성하게 한다 |
| 모든 요청을 `respondWith`로 가로챈다 | POST 실패, 외부 API 오류가 서비스 워커 오류로 바뀐다 | GET·같은 출처만 가로챈다 |
| 아이콘 `sizes`만 맞추고 그림은 작은 것 | 설치 조건 미달 | 실제 픽셀 크기를 검사한다 |
| 첫 방문에서 오프라인 동작을 기대 | 첫 화면은 제어받지 않아 오프라인에서 안 열린다 | 한 번 이동하거나 새로 고친 뒤 확인한다 |
{: .compare}

## 정리

- PWA는 웹 앱 매니페스트(설치된 모습)와 서비스 워커(오프라인 응답)를 합친 것이다.
- Chrome은 HTTPS, 사용자 참여, 매니페스트 조건을 보고 설치를 권한다. 메뉴에서 직접 설치할 때는 서비스 워커가 필수가 아니지만, 오프라인 동작에는 여전히 필요하다.
- 서비스 워커는 설치 → (대기) → 활성화를 거친다. 설치에서 app shell을 저장하고, 활성화에서 이전 버전 캐시를 지운다. 새 버전은 이전 버전을 쓰는 탭이 모두 닫혀야 적용된다.
- 페이지 이동은 네트워크 먼저, 정적 파일은 캐시 먼저, POST와 다른 출처는 건드리지 않는다.
- iOS 26부터 홈 화면에 추가한 사이트는 매니페스트 없이도 웹 앱으로 열린다. 웹 푸시는 홈 화면에 추가한 웹 앱에서만 쓸 수 있다.
{: .summary}

## 참고

- [web.dev: What does it take to be installable?](https://web.dev/articles/install-criteria)
- [Chrome for Developers: Revisiting Chrome's installability criteria](https://developer.chrome.com/blog/update-install-criteria)
- [web.dev: The service worker lifecycle](https://web.dev/articles/service-worker-lifecycle)
- [MDN: Web app manifests](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Manifest)
- [MDN: Service Worker API](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API)
- [WebKit: WebKit Features in Safari 26.0](https://webkit.org/blog/17333/webkit-features-in-safari-26-0/)
- [WebKit: Web Push for Web Apps on iOS and iPadOS](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/)
- [Apple: App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/)
