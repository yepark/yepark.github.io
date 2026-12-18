# pwa-offline

웹 앱 매니페스트와 서비스 워커로 오프라인에서도 열리는 메모 화면을 만든다.

| 파일 | 역할 |
| --- | --- |
| `manifest.webmanifest` | 이름, 시작 주소, 표시 방식, 아이콘 |
| `sw.js` | 화면 파일을 버전별 캐시에 저장하고 요청 종류별로 응답 |
| `app.js` | 메모 저장(localStorage)과 서비스 워커 등록 |
| `server.mjs` | 로컬 확인용 정적 서버(Node 18 이상) |
| `check-manifest.mjs` | Chrome 설치 조건 중 매니페스트 항목과 아이콘 실제 크기 검사 |
| `test-sw.mjs` | 브라우저 없이 sw.js의 설치·활성화·fetch 분기를 검사 |

```bash
node check-manifest.mjs
node test-sw.mjs
node server.mjs          # http://localhost:8080/ 을 Chrome에서 연다
```

`test-sw.mjs`는 Node에서 캐시와 네트워크를 흉내 낸 검사다. 실제 설치와 오프라인 동작은
Chrome DevTools의 Application 패널에서 확인한다.
