"""로컬 HTTP 서버와 가짜 기기로 DDM 동기화 전체를 돌려 본다. 표준 라이브러리만 쓴다.

가짜 기기(FakeDevice)는 Apple 문서와 WWDC21 세션이 설명하는 순서를 흉내 낸다.
  tokens -> (DeclarationsToken이 달라졌으면) declaration-items
  -> 새로 생기거나 ServerToken이 바뀐 선언만 declaration/<종류>/<Identifier> 로 받기
  -> 목록에서 사라진 선언은 지우기 -> 상태 보고(status)
실제 기기의 내부 동작은 이 코드와 다를 수 있다. 서버 쪽 응답을 확인하려는 용도다.
"""
from __future__ import annotations

import json
import plistlib
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from ddm_server import DDMServer, load_declarations, make_handler, print_rows
from make_samples import UDID, change_passcode_and_drop_update

HERE = Path(__file__).resolve().parent
ITEM_KIND = {"Activations": "activation", "Assets": "asset", "Configurations": "configuration", "Management": "management"}


class FakeDevice:
    def __init__(self, url: str, udid: str):
        self.url, self.udid = url, udid
        self.store: dict[str, dict] = {}  # Identifier -> 선언
        self.declarations_token: str | None = None
        self.requests = 0

    def put(self, endpoint: str, data: bytes | None = None) -> tuple[int, dict | None]:
        msg = {"MessageType": "DeclarativeManagement", "Endpoint": endpoint, "UDID": self.udid}
        if data is not None:
            msg["Data"] = data
        req = urllib.request.Request(self.url, data=plistlib.dumps(msg), method="PUT")
        self.requests += 1
        try:
            with urllib.request.urlopen(req) as r:
                body = r.read()
                return r.status, (json.loads(body) if body else None)
        except urllib.error.HTTPError as e:
            return e.code, None

    def sync(self, label: str) -> None:
        start = self.requests
        _, tok = self.put("tokens")
        new_token = tok["SyncTokens"]["DeclarationsToken"]
        if new_token == self.declarations_token:
            print(f"[{label}] DeclarationsToken {new_token} 그대로 -> 할 일 없음 (요청 {self.requests - start}번)")
            return
        _, items = self.put("declaration-items")
        wanted, fetched = {}, []
        for group, entries in items["Declarations"].items():
            for e in entries:
                wanted[e["Identifier"]] = e["ServerToken"]
                have = self.store.get(e["Identifier"])
                if have is None or have["ServerToken"] != e["ServerToken"]:
                    code, decl = self.put(f"declaration/{ITEM_KIND[group]}/{e['Identifier']}")
                    if code == 200:
                        self.store[e["Identifier"]] = decl
                        fetched.append(e["Identifier"])
        removed = sorted(set(self.store) - set(wanted))
        for i in removed:
            del self.store[i]
        self.declarations_token = items["DeclarationsToken"]
        print(f"[{label}] 토큰 {new_token}: 받음 {len(fetched)}개, 지움 {len(removed)}개, "
              f"보유 {len(self.store)}개 (요청 {self.requests - start}번)")
        if fetched and len(fetched) <= 3:
            print(f"    받은 것: {', '.join(fetched)}")
        if removed:
            print(f"    지운 것: {', '.join(removed)}")

    def send_status(self, report_file: str) -> None:
        data = (HERE / "samples" / report_file).read_bytes()
        code, _ = self.put("status", data)
        print(f"[상태 보고] {report_file} ({len(data)}바이트) -> HTTP {code}")


def step_clock():
    """실행할 때마다 같은 출력이 나오도록, 부를 때마다 1분씩 가는 가짜 시계."""
    n = iter(range(10_000))
    return lambda: f"2026-12-17T09:{next(n):02d}:00Z"


def main() -> None:
    srv = DDMServer(load_declarations(HERE / "declarations"), clock=step_clock())

    print("1) 보내기 전 검사")
    caps = json.loads((HERE / "samples" / "apple-client-capabilities.json").read_text())
    decl_types = caps["management"]["client-capabilities"]["supported-payloads"]["declarations"]
    client_types = {t for types in decl_types.values() for t in types}
    problems = srv.validate(client_types)
    print(f"  선언 {len(srv.decls)}개, 기기가 알린 지원 Type {len(client_types)}개, 문제 {len(problems)}개")
    for p in problems:
        print(f"  - {p}")
    bad = dict(srv.decls["ex.act.sales-mail"])
    bad["Payload"] = {"StandardConfigurations": ["ex.cfg.mail", "ex.cfg.vpn"]}
    trial = DDMServer(list(srv.decls.values()), clock=step_clock())
    trial.put(bad)
    trial.put({"Type": "com.apple.configuration.passcode.settings", "Identifier": "ex.cfg.orphan",
               "Payload": {"RequirePasscode": True}})
    print("  (일부러 틀린 선언을 넣어 본 결과)")
    for p in trial.validate(client_types):
        print(f"  - {p}")

    print("\n2) DDM을 켜는 MDM 명령")
    cmd = plistlib.loads(srv.command_plist("0001_DeclarativeManagement"))
    print(f"  RequestType={cmd['Command']['RequestType']}  Data(Base64 풀면)={cmd['Command']['Data'].decode()}")

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(srv))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    dev = FakeDevice(f"http://127.0.0.1:{httpd.server_address[1]}/checkin", UDID)

    print("\n3) 동기화")
    dev.sync("첫 동기화")
    dev.sync("다시 동기화")
    dev.send_status("status-report-1.json")
    print_rows(srv.analyze(UDID))
    print(f"  passcode.is-compliant = {srv.item(UDID, 'passcode.is-compliant')}, "
          f"device.model.family = {srv.item(UDID, 'device.model.family')}")

    print("\n4) 서버가 선언을 바꾼다 (암호 최소 길이 6 -> 8, iPad 시범 업데이트 제거)")
    change_passcode_and_drop_update(srv)
    print_rows([r for r in srv.analyze(UDID) if r["verdict"] != "적용됨" and r["kind"] != "management"])
    cmd = plistlib.loads(srv.command_plist("0002_DeclarativeManagement"))
    print(f"  동기화를 일으키는 명령의 Data={cmd['Command']['Data'].decode()}")
    dev.sync("변경 후 동기화")
    dev.send_status("status-report-2.json")
    print_rows(srv.analyze(UDID))
    print(f"  passcode.is-compliant = {srv.item(UDID, 'passcode.is-compliant')}, "
          f"device.model.family = {srv.item(UDID, 'device.model.family')} (증분 보고라 앞의 값 유지)")

    print("\n5) 지운 선언을 직접 요청하면")
    code, _ = dev.put("declaration/configuration/ex.cfg.os-update")
    print(f"  declaration/configuration/ex.cfg.os-update -> HTTP {code}")
    httpd.shutdown()


if __name__ == "__main__":
    main()
