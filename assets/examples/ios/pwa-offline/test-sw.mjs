// 브라우저 없이 sw.js의 설치·활성화·fetch 분기를 확인한다.
// Node의 Request/Response 위에 가짜 caches와 fetch를 두고, sw.js를 그대로 vm에서 실행한다.
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const root = fileURLToPath(new URL('.', import.meta.url));
const ORIGIN = 'http://localhost:8080';
let online = true;

// --- 가짜 네트워크: 예제 폴더의 파일을 돌려준다. offline이면 TypeError (브라우저와 같은 실패 형태)
async function fakeFetch(input) {
  const url = new URL(typeof input === 'string' ? input : input.url, ORIGIN);
  if (!online) throw new TypeError('Failed to fetch');
  const path = url.pathname === '/' ? 'index.html' : url.pathname.slice(1);
  try {
    return new Response(await readFile(root + path), { status: 200 });
  } catch {
    return new Response('not found', { status: 404 });
  }
}

// --- 가짜 CacheStorage
const stores = new Map();
const keyOf = (req, ignoreSearch) => {
  const url = new URL(typeof req === 'string' ? req : req.url, ORIGIN);
  return ignoreSearch ? url.origin + url.pathname : url.href;
};
function openStore(name) {
  if (!stores.has(name)) stores.set(name, new Map());
  const map = stores.get(name);
  return {
    async addAll(urls) {
      const responses = await Promise.all(urls.map(async (u) => {
        const r = await fakeFetch(u);
        if (!r.ok) throw new TypeError(`addAll 실패: ${u} ${r.status}`);
        return [keyOf(u), r];
      }));
      for (const [k, r] of responses) map.set(k, r);
    },
    async put(req, res) { map.set(keyOf(req), res); },
    async match(req, opts = {}) {
      if (!opts.ignoreSearch) return map.get(keyOf(req))?.clone();
      const want = keyOf(req, true);
      for (const [k, r] of map) if (keyOf(k, true) === want) return r.clone();
      return undefined;
    },
    size: () => map.size,
  };
}
const caches = {
  open: async (name) => openStore(name),
  keys: async () => [...stores.keys()],
  delete: async (name) => stores.delete(name),
  match: async (req) => { for (const n of stores.keys()) { const r = await openStore(n).match(req); if (r) return r; } },
};

// --- sw.js를 불러 이벤트 처리기를 모은다
async function loadWorker(version, edit = (src) => src) {
  let source = edit(await readFile(root + 'sw.js', 'utf8'));
  if (version) source = source.replace(/const VERSION = '.*?';/, `const VERSION = '${version}';`);
  const handlers = {};
  const self = { location: new URL(ORIGIN), addEventListener: (type, fn) => { handlers[type] = fn; } };
  vm.runInNewContext(source, { self, caches, fetch: fakeFetch, URL, Response, Request, Promise, console });
  return async function dispatch(type, extra = {}) {
    const pending = []; let responded;
    handlers[type]?.({ ...extra, waitUntil: (p) => pending.push(p), respondWith: (p) => { responded = p; } });
    await Promise.all(pending);
    return responded ? await responded : undefined;
  };
}

// Node의 Request는 mode를 navigate로 만들 수 없어서, 페이지 이동 요청만 mode 값을 덮어쓴다
const nav = (path) => {
  const request = new Request(ORIGIN + path);
  Object.defineProperty(request, 'mode', { value: 'navigate' });
  return { request };
};
const sub = (path, method = 'GET') => ({ request: new Request(ORIGIN + path, { method }) });
const title = async (res) => (await res.text()).match(/<title>(.*?)<\/title>/)?.[1] ?? '(제목 없음)';

const v1 = await loadWorker();
await v1('install');
await v1('activate');
console.log('1) v1 설치 후 캐시:', [...stores.keys()].join(', '), `(${openStore('shell-v1').size()}개 파일)`);

let res = await v1('fetch', nav('/'));
console.log('2) 온라인 페이지 이동 / :', res.status, await title(res));

online = false;
res = await v1('fetch', nav('/?source=pwa'));
console.log('3) 오프라인 홈 화면 실행 /?source=pwa :', await title(res), '(쿼리를 무시하고 / 저장본)');
res = await v1('fetch', nav('/settings'));
console.log('4) 오프라인 처음 보는 주소 /settings :', await title(res));
res = await v1('fetch', sub('/app.js'));
console.log('5) 오프라인 /app.js :', res ? `저장본 ${(await res.text()).length}바이트` : '응답 없음');
res = await v1('fetch', sub('/api/notes', 'POST'));
console.log('6) POST /api/notes :', res === undefined ? 'respondWith 안 함 (브라우저가 직접 처리)' : '가로챔');

online = true;
const v2 = await loadWorker('v2');
await v2('install');
console.log('7) v2 설치 직후 캐시:', [...stores.keys()].join(', '), '(v1 화면이 아직 열려 있으면 v2는 대기)');
await v2('activate');
console.log('8) v2 활성화 후 캐시:', [...stores.keys()].join(', '));

// 목록의 파일 하나가 404면 addAll이 거부되고 install 자체가 실패한다
const broken = await loadWorker('v3', (src) => src.replace("'/offline.html',", "'/offline.html', '/missing.png',"));
try {
  await broken('install');
  console.log('9) 없는 파일이 든 v3 설치: 성공');
} catch (e) {
  console.log('9) 없는 파일이 든 v3 설치: 실패 →', e.message);
}
console.log('   v3 실패 뒤 캐시:', [...stores.keys()].join(', '));
