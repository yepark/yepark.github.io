// 화면 파일(app shell)을 버전별 캐시에 미리 넣고, 요청 종류마다 다른 전략으로 응답한다.
const VERSION = 'v1';
const CACHE = `shell-${VERSION}`;
const SHELL = ['/', '/index.html', '/app.js', '/app.css', '/offline.html',
  '/manifest.webmanifest', '/icons/icon-192.png', '/icons/icon-512.png'];

self.addEventListener('install', (event) => {
  // 목록 중 하나라도 실패하면 설치가 실패하고, 이 버전은 페이지를 제어하지 않는다.
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)));
});

self.addEventListener('activate', (event) => {
  // 이전 버전의 캐시를 지운다. 이 시점에는 이전 서비스 워커가 제어하는 페이지가 없다.
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((key) => key.startsWith('shell-') && key !== CACHE)
        .map((key) => caches.delete(key))))
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;                       // POST 등은 브라우저에 맡긴다
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;            // 다른 출처도 맡긴다

  if (request.mode === 'navigate') {
    event.respondWith(networkFirst(request));
  } else {
    event.respondWith(cacheFirst(request));
  }
});

// 페이지 이동: 네트워크를 먼저 시도해 최신 HTML을 받고, 실패하면 저장본, 그것도 없으면 오프라인 안내 페이지.
async function networkFirst(request) {
  const cache = await caches.open(CACHE);
  try {
    const response = await fetch(request);
    if (response.ok) await cache.put(request, response.clone());
    return response;
  } catch {
    return (await cache.match(request, { ignoreSearch: true }))
      ?? (await cache.match('/offline.html'));
  }
}

// 정적 파일: 저장본이 있으면 바로 쓰고, 없을 때만 네트워크로 받는다.
async function cacheFirst(request) {
  const cached = await caches.match(request);
  if (cached) return cached;
  return fetch(request);
}
