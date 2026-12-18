// Chrome 문서의 설치 조건 중 매니페스트 항목을 검사하고, 아이콘 파일의 실제 픽셀 크기를 PNG 헤더에서 읽는다.
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('.', import.meta.url));
const path = process.argv[2] ?? `${root}manifest.webmanifest`;
const manifest = JSON.parse(await readFile(path, 'utf8'));
const results = [];
const check = (ok, label) => results.push([ok, label]);

check(Boolean(manifest.name || manifest.short_name), 'name 또는 short_name');
check(typeof manifest.start_url === 'string', 'start_url');
check(['fullscreen', 'standalone', 'minimal-ui', 'window-controls-overlay'].includes(manifest.display),
  `display가 설치형 값 (${manifest.display ?? '없음'})`);
check(manifest.prefer_related_applications !== true, 'prefer_related_applications가 true가 아님');

async function pngSize(src) {
  const buf = await readFile(`${root}${src.replace(/^\//, '')}`);
  if (buf.toString('ascii', 1, 4) !== 'PNG') return null;
  return [buf.readUInt32BE(16), buf.readUInt32BE(20)];
}
for (const need of [192, 512]) {
  const icon = (manifest.icons ?? []).find((i) => i.sizes?.split(' ').includes(`${need}x${need}`)
    && (i.purpose ?? 'any').split(' ').includes('any'));
  if (!icon) { check(false, `${need}px 아이콘 (purpose any)`); continue; }
  const size = await pngSize(icon.src).catch(() => null);
  check(size?.[0] === need && size?.[1] === need,
    `${need}px 아이콘 ${icon.src} 실제 크기 ${size ? size.join('x') : '읽기 실패'}`);
}

for (const [ok, label] of results) console.log(`${ok ? 'PASS' : 'FAIL'}  ${label}`);
console.log('HTTPS와 사용자 참여 조건은 배포한 페이지에서 브라우저가 판단한다.');
process.exitCode = results.every(([ok]) => ok) ? 0 : 1;
