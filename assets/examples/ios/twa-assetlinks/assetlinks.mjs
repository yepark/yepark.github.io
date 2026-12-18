// Digital Asset Links 파일을 만들고, 호스팅된 파일이 TWA 검증 조건을 지키는지 확인한다.
//   node assetlinks.mjs generate <package> <SHA-256 지문> [지문...]   → assetlinks.json 내용을 출력
//   node assetlinks.mjs check <URL> <package> <SHA-256 지문>          → 호스팅 상태 검사
const RELATION = 'delegate_permission/common.handle_all_urls';
const FINGERPRINT = /^([0-9A-F]{2}:){31}[0-9A-F]{2}$/;

export function normalizeFingerprint(text) {
  const value = text.trim().toUpperCase();
  if (!FINGERPRINT.test(value)) throw new Error(`SHA-256 지문 형식이 아니다: ${text}`);
  return value;
}

export function generate(packageName, fingerprints) {
  return [{
    relation: [RELATION],
    target: {
      namespace: 'android_app',
      package_name: packageName,
      sha256_cert_fingerprints: fingerprints.map(normalizeFingerprint),
    },
  }];
}

export async function check(url, packageName, fingerprint) {
  const problems = [];
  const target = new URL(url);
  const local = ['localhost', '127.0.0.1'].includes(target.hostname);
  if (target.pathname !== '/.well-known/assetlinks.json') problems.push(`경로가 /.well-known/assetlinks.json이 아니다: ${target.pathname}`);
  if (target.protocol !== 'https:' && !local) problems.push('HTTPS가 아니다');

  const res = await fetch(url, { redirect: 'manual' });
  if (res.status >= 300 && res.status < 400) {
    problems.push(`리디렉션 ${res.status} → ${res.headers.get('location')} (리디렉션 없이 200이어야 한다)`);
    return problems;
  }
  if (res.status !== 200) { problems.push(`상태 코드 ${res.status}`); return problems; }

  const type = res.headers.get('content-type') ?? '';
  if (!type.toLowerCase().startsWith('application/json')) problems.push(`Content-Type이 application/json이 아니다: ${type || '없음'}`);

  let statements;
  try { statements = JSON.parse(await res.text()); } catch { problems.push('JSON으로 읽을 수 없다'); return problems; }
  if (!Array.isArray(statements)) { problems.push('최상위가 배열이 아니다'); return problems; }

  const want = normalizeFingerprint(fingerprint);
  const forPackage = statements.filter((s) => s?.relation?.includes(RELATION)
    && s?.target?.namespace === 'android_app' && s.target.package_name === packageName);
  if (forPackage.length === 0) {
    problems.push(`${packageName}에 handle_all_urls를 허락하는 문장이 없다`);
  } else if (!forPackage.some((s) => (s.target.sha256_cert_fingerprints ?? []).map((f) => f.toUpperCase()).includes(want))) {
    const listed = forPackage.flatMap((s) => s.target.sha256_cert_fingerprints ?? []);
    problems.push(`앱 서명 지문이 목록에 없다. 파일에 있는 지문: ${listed.map((f) => f.slice(0, 11) + '…').join(', ')}`);
  }
  return problems;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const [command, ...args] = process.argv.slice(2);
  if (command === 'generate') {
    const [pkg, ...fps] = args;
    console.log(JSON.stringify(generate(pkg, fps), null, 2));
  } else if (command === 'check') {
    const problems = await check(...args);
    console.log(problems.length ? problems.map((p) => `FAIL  ${p}`).join('\n') : 'PASS  검증 조건을 모두 지킨다');
    process.exitCode = problems.length ? 1 : 0;
  } else {
    console.log('사용법: node assetlinks.mjs generate <package> <지문...> | check <URL> <package> <지문>');
    process.exitCode = 2;
  }
}
