// 같은 assetlinks.json을 네 가지 방식으로 서빙하고, 설치된 앱의 서명 지문을 바꿔 가며 검사한다.
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { check } from './assetlinks.mjs';

const [file, bothFile, uploadFp, playFp] = process.argv.slice(2);
const body = await readFile(file, 'utf8');
const both = await readFile(bothFile, 'utf8');
const routes = {
  ok: (res) => res.writeHead(200, { 'Content-Type': 'application/json' }).end(body),
  redirect: (res) => res.writeHead(301, { Location: 'https://www.example.com/.well-known/assetlinks.json' }).end(),
  'ok-both': (res) => res.writeHead(200, { 'Content-Type': 'application/json' }).end(both),
  'text-plain': (res) => res.writeHead(200, { 'Content-Type': 'text/plain' }).end(body),
};

// 호스트 이름 대신 포트로 사이트를 나눈다. 각 포트의 /.well-known/assetlinks.json이 다른 상태를 낸다.
const servers = await Promise.all(Object.entries(routes).map(([name, handler]) => new Promise((resolve) => {
  const server = createServer((req, res) => req.url === '/.well-known/assetlinks.json'
    ? handler(res) : res.writeHead(404).end());
  server.listen(0, '127.0.0.1', () => resolve([name, server]));
})));
const url = (name) => `http://127.0.0.1:${Object.fromEntries(servers)[name].address().port}/.well-known/assetlinks.json`;

const cases = [
  ['정상 호스팅, 업로드 키로 서명한 테스트 APK', 'ok', uploadFp],
  ['정상 호스팅, Play가 다시 서명한 스토어 설치본', 'ok', playFp],
  ['두 지문을 모두 넣은 파일, Play가 다시 서명한 스토어 설치본', 'ok-both', playFp],
  ['apex 도메인이 www로 301 리디렉션', 'redirect', uploadFp],
  ['정적 호스팅이 text/plain으로 응답', 'text-plain', uploadFp],
];
for (const [label, route, fp] of cases) {
  const problems = await check(url(route), 'com.example.notes', fp);
  console.log(`- ${label}`);
  console.log(problems.length ? problems.map((p) => `    FAIL  ${p}`).join('\n') : '    PASS');
}
for (const [, server] of servers) server.close();
