"""샘플 체크인 본문(plist)과 상태 보고(JSON)를 samples/ 에 만든다.

체크인 plist의 키는 apple/device-management 의 mdm/checkin/declarativemanagement.yaml,
상태 보고의 모양은 declarative/protocol/statusreport.yaml 과
declarative/status/*.yaml, examples/declarative/status/*/example1.json 을 따른다.
상태 값(어떤 선언이 왜 실패했는지)은 설명을 위해 만든 가상의 값이다.
"""
from __future__ import annotations

import json
import plistlib
from pathlib import Path

from ddm_server import DDMServer, load_declarations

HERE = Path(__file__).resolve().parent
OUT = HERE / "samples"
UDID = "00008110-000A1B2C3D4E801E"  # 예시 값


def change_passcode_and_drop_update(srv: DDMServer) -> None:
    """데모의 두 번째 단계: 암호 최소 길이를 바꾸고, iPad 시범 업데이트를 거둬들인다."""
    pc = dict(srv.decls["ex.cfg.passcode"])
    pc["Payload"] = dict(pc["Payload"], MinimumLength=8)
    srv.put(pc)
    srv.remove("ex.act.ipad-pilot")
    srv.remove("ex.cfg.os-update")


def checkin(endpoint: str, data: dict | None = None) -> bytes:
    msg = {"MessageType": "DeclarativeManagement", "Endpoint": endpoint, "UDID": UDID}
    if data is not None:
        msg["Data"] = json.dumps(data, ensure_ascii=False).encode()  # plist <data> = Base64
    return plistlib.dumps(msg)


def entry(srv: DDMServer, ident: str, active: bool, valid: str = "valid", reasons=None) -> dict:
    e = {"identifier": ident, "server-token": srv.decls[ident]["ServerToken"], "active": active, "valid": valid}
    if reasons:
        e["reasons"] = reasons
    return e


def status_report_1(srv: DDMServer) -> dict:
    """첫 동기화 뒤 기기가 보낸다고 가정한 전체 보고 (iPhone, 부서 sales)."""
    mail_tok = srv.decls["ex.cfg.mail"]["ServerToken"]
    ipad = srv.decls["ex.act.ipad-pilot"]
    return {
        "StatusItems": {
            "device": {
                "identifier": {"serial-number": "12345678"},
                "model": {"family": "iPhone"},
                "operating-system": {"version": "27.0"},
            },
            "passcode": {"is-compliant": False},
            "softwareupdate": {"install-state": "none"},
            "management": {
                "declarations": {
                    "activations": [
                        entry(srv, "ex.act.baseline", True),
                        entry(srv, "ex.act.ipad-pilot", False, reasons=[{
                            "code": "Info.Predicate",
                            "details": {"Identifier": "ex.act.ipad-pilot",
                                        "ServerToken": ipad["ServerToken"],
                                        "Predicate": ipad["Payload"]["Predicate"]}}]),
                        entry(srv, "ex.act.sales-mail", True),
                    ],
                    "configurations": [
                        entry(srv, "ex.cfg.mail", False, "invalid", reasons=[{
                            "code": "Error.ConfigurationCannotBeApplied",
                            "details": {"Error": "예시: 서버에 연결할 수 없음"}}]),
                        entry(srv, "ex.cfg.os-update", False),
                        entry(srv, "ex.cfg.passcode", True),
                        entry(srv, "ex.cfg.status-subs", True),
                    ],
                    "assets": [
                        entry(srv, "ex.asset.user-identity", False, reasons=[{
                            "code": "Error.ConfigurationFailed",
                            "details": {"Identifier": "ex.cfg.mail", "ServerToken": mail_tok}}]),
                    ],
                    "management": [
                        entry(srv, "ex.mgmt.org-info", False),
                        entry(srv, "ex.mgmt.properties", False),
                        entry(srv, "ex.mgmt.server-capabilities", False),
                    ],
                }
            },
        },
        "Errors": [],
        "FullReport": True,
    }


def status_report_2(srv: DDMServer) -> dict:
    """서버 변경 후 다시 동기화한 기기가 보낸다고 가정한 증분 보고. 바뀐 항목만 담는다."""
    r1 = status_report_1(srv_before())
    decls = r1["StatusItems"]["management"]["declarations"]
    decls["activations"] = [e for e in decls["activations"] if e["identifier"] != "ex.act.ipad-pilot"]
    decls["configurations"] = [e for e in decls["configurations"] if e["identifier"] != "ex.cfg.os-update"]
    for e in decls["configurations"]:
        if e["identifier"] == "ex.cfg.passcode":
            e["server-token"] = srv.decls["ex.cfg.passcode"]["ServerToken"]
    return {
        "StatusItems": {"passcode": {"is-compliant": True}, "management": {"declarations": decls}},
        "Errors": [],
        "FullReport": False,
    }


def srv_before() -> DDMServer:
    return DDMServer(load_declarations(HERE / "declarations"), clock=lambda: "2026-12-17T00:00:00Z")


def main() -> None:
    OUT.mkdir(exist_ok=True)
    before = srv_before()
    after = srv_before()
    change_passcode_and_drop_update(after)
    files = {
        "checkin-1-tokens.plist": checkin("tokens"),
        "checkin-2-declaration-items.plist": checkin("declaration-items"),
        "checkin-3-declaration-passcode.plist": checkin("declaration/configuration/ex.cfg.passcode"),
        "checkin-4-declaration-missing.plist": checkin("declaration/configuration/ex.cfg.removed"),
        "checkin-5-status.plist": checkin("status", status_report_1(before)),
        "checkin-6-status-incremental.plist": checkin("status", status_report_2(after)),
    }
    for name, body in files.items():
        (OUT / name).write_bytes(body)
    (OUT / "status-report-1.json").write_text(
        json.dumps(status_report_1(before), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / "status-report-2.json").write_text(
        json.dumps(status_report_2(after), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for name in sorted(p.name for p in OUT.iterdir()):
        print(f"samples/{name}")


if __name__ == "__main__":
    main()
