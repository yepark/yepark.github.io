"""최소 DDM(Declarative Device Management) 서버 쪽 처리기. 표준 라이브러리만 쓴다.

- 선언 묶음에서 ServerToken, DeclarationsToken, TokensResponse, DeclarationItemsResponse를 만든다
- MDM 체크인 본문(plist, MessageType=DeclarativeManagement)을 받아 Endpoint별로 응답한다
- 기기가 보낸 StatusReport(JSON, Base64로 Data에 담김)를 누적하고, 선언별 적용 결과를 판정한다

모양은 Apple 문서와 github.com/apple/device-management 의 아래 파일을 따른다.
  mdm/checkin/declarativemanagement.yaml, mdm/commands/declarativemanagement.yaml
  declarative/protocol/{tokensresponse,declarationitemsresponse,statusreport}.yaml
  declarative/status/management.declarations.yaml

학습용이다. 실제 서버는 기기 ID 인증서(mTLS)나 Mdm-Signature로 요청을 검증해야 한다.

사용법:
  python3 ddm_server.py <체크인 plist 파일>...     # 파일마다 처리 결과 출력
  python3 ddm_server.py serve [포트]              # 로컬 HTTP 서버 (PUT /checkin)
"""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import plistlib
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

KINDS = {  # Type의 세 번째 토큰 -> 목록 응답의 키
    "activation": "Activations",
    "asset": "Assets",
    "configuration": "Configurations",
    "management": "Management",
}
STATUS_KINDS = {  # management.declarations 상태 항목의 키(소문자) -> 종류
    "activations": "activation",
    "assets": "asset",
    "configurations": "configuration",
    "management": "management",
}


def canonical(obj) -> bytes:
    """키 순서와 공백을 고정한 JSON 바이트. 같은 내용이면 항상 같은 바이트가 나온다."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def kind_of(dtype: str) -> str:
    parts = dtype.split(".")
    if len(parts) < 4 or parts[0] != "com" or parts[1] != "apple" or parts[2] not in KINDS:
        raise ValueError(f"알 수 없는 선언 Type: {dtype}")
    return parts[2]


def server_token(decl: dict) -> str:
    """선언 내용 전체(Type, Identifier, Payload)의 해시. 내용이 바뀌면 반드시 바뀐다."""
    body = {k: decl[k] for k in ("Type", "Identifier", "Payload")}
    return hashlib.sha256(canonical(body)).hexdigest()[:16]


def asset_refs(obj) -> list[str]:
    """Payload 안에서 이름이 ...AssetReference 인 키의 값을 모두 찾는다."""
    found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.endswith("AssetReference") and isinstance(v, str):
                found.append(v)
            else:
                found += asset_refs(v)
    elif isinstance(obj, list):
        for v in obj:
            found += asset_refs(v)
    return found


def deep_merge(dst: dict, src: dict) -> None:
    for k, v in src.items():
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            deep_merge(dst[k], v)
        else:
            dst[k] = copy.deepcopy(v)


class DDMServer:
    def __init__(self, declarations: list[dict], clock=None):
        self.clock = clock or (lambda: datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        self.decls: dict[str, dict] = {}
        self.devices: dict[str, dict] = {}  # 기기 식별자 -> 누적 상태
        for d in declarations:
            self.put(d, touch=False)
        self.updated_at = self.clock()

    # ---------- 선언 관리 ----------
    def put(self, decl: dict, touch: bool = True) -> None:
        d = {k: copy.deepcopy(decl[k]) for k in ("Type", "Identifier", "Payload")}
        kind_of(d["Type"])
        if len(d["Identifier"].encode()) > 64:
            raise ValueError(f"Identifier가 64옥텟을 넘음: {d['Identifier']}")
        d["ServerToken"] = server_token(d)
        self.decls[d["Identifier"]] = d
        if touch:
            self.updated_at = self.clock()

    def remove(self, identifier: str) -> None:
        del self.decls[identifier]
        self.updated_at = self.clock()

    def validate(self, client_types: set[str] | None = None) -> list[str]:
        """기기에 보내기 전에 서버가 잡을 수 있는 문제를 찾는다."""
        problems = []
        by_kind = {k: {i for i, d in self.decls.items() if kind_of(d["Type"]) == k} for k in KINDS}
        referenced = set()
        for d in self.decls.values():
            if kind_of(d["Type"]) == "activation":
                for cid in d["Payload"].get("StandardConfigurations", []):
                    referenced.add(cid)
                    if cid not in by_kind["configuration"]:
                        problems.append(f"{d['Identifier']}: 없는 구성 {cid} 참조")
            if kind_of(d["Type"]) == "configuration":
                for aid in asset_refs(d["Payload"]):
                    if aid not in by_kind["asset"]:
                        problems.append(f"{d['Identifier']}: 없는 자산 {aid} 참조")
            if client_types is not None and d["Type"] not in client_types:
                problems.append(f"{d['Identifier']}: 기기가 지원한다고 알리지 않은 Type {d['Type']}")
        for cid in sorted(by_kind["configuration"] - referenced):
            problems.append(f"{cid}: 어떤 활성화도 참조하지 않음 (기기는 적용하지 않는다)")
        seen = {}
        for d in self.decls.values():
            if d["Type"] == "com.apple.management.properties":
                for key in d["Payload"]:
                    if key in seen:
                        problems.append(f"속성 키 {key}가 {seen[key]}와 {d['Identifier']}에 중복")
                    seen[key] = d["Identifier"]
        return problems

    # ---------- 응답 본문 ----------
    def declarations_token(self) -> str:
        lines = sorted(f"{kind_of(d['Type'])}:{i}:{d['ServerToken']}" for i, d in self.decls.items())
        return hashlib.sha256("\n".join(lines).encode()).hexdigest()[:16]

    def tokens_response(self) -> dict:
        return {"SyncTokens": {"DeclarationsToken": self.declarations_token(), "Timestamp": self.updated_at}}

    def declaration_items(self) -> dict:
        out = {name: [] for name in KINDS.values()}
        for i in sorted(self.decls):
            d = self.decls[i]
            out[KINDS[kind_of(d["Type"])]].append({"Identifier": i, "ServerToken": d["ServerToken"]})
        return {"Declarations": out, "DeclarationsToken": self.declarations_token()}

    def declaration(self, kind: str, identifier: str):
        d = self.decls.get(identifier)
        if d is None or kind_of(d["Type"]) != kind:
            return None
        return d

    def command_plist(self, command_uuid: str) -> bytes:
        """DDM을 켜거나 동기화를 일으키는 MDM 명령. Data에 TokensResponse를 Base64로 싣는다."""
        cmd = {
            "CommandUUID": command_uuid,
            "Command": {"RequestType": "DeclarativeManagement", "Data": canonical(self.tokens_response())},
        }
        return plistlib.dumps(cmd)  # plistlib은 bytes를 <data>(Base64)로 쓴다

    # ---------- 체크인 처리 ----------
    def handle_checkin(self, body: bytes) -> tuple[int, bytes]:
        msg = plistlib.loads(body)
        if msg.get("MessageType") != "DeclarativeManagement":
            return 400, b""
        device = msg.get("UDID") or msg.get("EnrollmentID") or "unknown"
        ep = msg.get("Endpoint", "")
        if ep == "tokens":
            return 200, canonical(self.tokens_response())
        if ep == "declaration-items":
            return 200, canonical(self.declaration_items())
        if ep.startswith("declaration/"):
            parts = ep.split("/", 2)
            if len(parts) != 3 or parts[1] not in KINDS:
                return 400, b""
            d = self.declaration(parts[1], parts[2])
            return (200, canonical(d)) if d else (404, b"")
        if ep == "status":
            report = json.loads(msg["Data"])  # plistlib이 <data>를 이미 bytes로 풀어 준다
            self.ingest_status(device, report)
            return 200, b""
        return 400, b""

    # ---------- 상태 보고 ----------
    def ingest_status(self, device: str, report: dict) -> None:
        st = self.devices.setdefault(device, {"items": {}, "errors": [], "reports": 0})
        items = copy.deepcopy(report.get("StatusItems", {}))
        if report.get("FullReport"):
            st["items"] = {}
        # management.declarations는 받을 때마다 통째로 바꾼다(이 예제의 설계 선택)
        decl_status = items.get("management", {}).pop("declarations", None)
        deep_merge(st["items"], items)
        if decl_status is not None:
            st["items"].setdefault("management", {})["declarations"] = decl_status
        st["errors"] = report.get("Errors", [])
        st["reports"] += 1

    def item(self, device: str, name: str):
        cur = self.devices.get(device, {}).get("items", {})
        for part in name.split("."):
            if not isinstance(cur, dict) or part not in cur:
                return None
            cur = cur[part]
        return cur

    def analyze(self, device: str) -> list[dict]:
        """서버의 선언 하나하나가 그 기기에서 어떤 상태인지 판정한다."""
        reported = {}
        for key, kind in STATUS_KINDS.items():
            for e in (self.item(device, "management.declarations") or {}).get(key, []):
                reported[e["identifier"]] = (kind, e)
        rows = []
        for i in sorted(self.decls):
            d = self.decls[i]
            kind = kind_of(d["Type"])
            r = reported.pop(i, None)
            if r is None:
                verdict, why = "미보고", ""
            else:
                e = r[1]
                why = ", ".join(x.get("code", "?") for x in e.get("reasons", []))
                if e.get("server-token") != d["ServerToken"]:
                    verdict = "이전 버전"
                    why = f"기기 {e.get('server-token')} / 서버 {d['ServerToken']}"
                elif e.get("valid") == "invalid":
                    verdict = "실패"
                elif e.get("valid") == "unknown":
                    verdict = "확인 전"
                elif kind == "management":
                    verdict = "수신"  # 관리 선언의 active는 항상 false
                elif not e.get("active"):
                    verdict = "비활성"
                else:
                    verdict = "적용됨"
            rows.append({"id": i, "kind": kind, "verdict": verdict, "why": why})
        for i, (kind, e) in sorted(reported.items()):
            rows.append({"id": i, "kind": kind, "verdict": "서버에 없음", "why": "다음 동기화 때 기기가 지운다"})
        return rows


def load_declarations(folder: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))]


def print_rows(rows: list[dict]) -> None:
    for r in rows:
        tail = f"  ({r['why']})" if r["why"] else ""
        print(f"  {r['kind']:<13} {r['id']:<28} {r['verdict']}{tail}")


def make_handler(server: DDMServer):
    class Handler(BaseHTTPRequestHandler):
        def do_PUT(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            code, out = server.handle_checkin(body)
            self.send_response(code)
            if out:
                self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, fmt, *args):  # 데모 출력이 섞이지 않게 접속 로그는 끈다
            pass

    return Handler


def main(argv: list[str]) -> None:
    here = Path(__file__).resolve().parent
    srv = DDMServer(load_declarations(here / "declarations"), clock=lambda: "2026-12-17T00:00:00Z")
    if argv and argv[0] == "serve":
        port = int(argv[1]) if len(argv) > 1 else 8080
        print(f"PUT http://127.0.0.1:{port}/checkin")
        ThreadingHTTPServer(("127.0.0.1", port), make_handler(srv)).serve_forever()
        return
    for name in argv:
        body = Path(name).read_bytes()
        ep = plistlib.loads(body).get("Endpoint")
        code, out = srv.handle_checkin(body)
        print(f"== {Path(name).name}  Endpoint={ep}  -> HTTP {code}")
        if out:
            print(json.dumps(json.loads(out), indent=2, ensure_ascii=False))
    for dev in srv.devices:
        print(f"== 상태 판정: {dev}")
        print_rows(srv.analyze(dev))


if __name__ == "__main__":
    main(sys.argv[1:])
