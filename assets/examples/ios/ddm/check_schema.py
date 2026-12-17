"""declarations/ 의 선언을 Apple 공식 스키마(github.com/apple/device-management)로 검사한다.

  git clone --depth 1 https://github.com/apple/device-management.git
  python3 -m pip install PyYAML
  python3 check_schema.py device-management

검사하는 것: Type에 맞는 스키마가 있는지, 필수 키가 있는지, 모르는 키가 없는지,
rangelist 값과 정수 범위, 구독한 상태 항목 이름이 실제로 있는지, iOS/macOS 도입 버전.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent


def load_schemas(repo: Path) -> tuple[dict, dict]:
    decl, status = {}, {}
    for p in (repo / "declarative" / "declarations").rglob("*.yaml"):
        d = yaml.safe_load(p.read_text())
        t = d.get("payload", {}).get("declarationtype")
        if t and t != "any":
            decl[t] = (p.relative_to(repo), d)
    for p in (repo / "declarative" / "status").glob("*.yaml"):
        d = yaml.safe_load(p.read_text())
        t = d.get("payload", {}).get("statusitemtype")
        if t:
            status[t] = d
    return decl, status


def check_keys(keys: list[dict], value: dict, path: str, out: list[str]) -> None:
    known = {k["key"]: k for k in keys}
    if "ANY" in known:
        return
    for name, k in known.items():
        if k.get("presence") == "required" and name not in value:
            out.append(f"필수 키 없음: {path}{name}")
    for name, v in value.items():
        k = known.get(name)
        if k is None:
            out.append(f"모르는 키: {path}{name}")
            continue
        if "rangelist" in k and v not in k["rangelist"]:
            out.append(f"허용되지 않은 값: {path}{name}={v!r} (허용: {k['rangelist']})")
        rng = k.get("range") or {}
        if isinstance(v, int) and not isinstance(v, bool):
            if "min" in rng and v < rng["min"] or "max" in rng and v > rng["max"]:
                out.append(f"범위 밖: {path}{name}={v} ({rng})")
        if isinstance(v, dict) and k.get("subkeys"):
            check_keys(k["subkeys"], v, f"{path}{name}.", out)


def introduced(so: dict, os_name: str) -> str:
    v = so.get(os_name)
    return v.get("introduced", "-") if isinstance(v, dict) else "-"


def main(repo: Path) -> None:
    decl_schemas, status_schemas = load_schemas(repo)
    print(f"스키마: 선언 {len(decl_schemas)}종, 상태 항목 {len(status_schemas)}종")
    for f in sorted((HERE / "declarations").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        hit = decl_schemas.get(d["Type"])
        if hit is None:
            print(f"{f.name}: 스키마 없음 {d['Type']}")
            continue
        path, schema = hit
        so = schema["payload"]["supportedOS"]
        problems: list[str] = []
        check_keys(schema.get("payloadkeys", []), d["Payload"], "", problems)
        if d["Type"].endswith("status-subscriptions"):
            for item in d["Payload"]["StatusItems"]:
                st = status_schemas.get(item["Name"])
                if st is None:
                    problems.append(f"없는 상태 항목: {item['Name']}")
                else:
                    sso = st["payload"]["supportedOS"]
                    print(f"    상태 {item['Name']:<34} iOS {introduced(sso, 'iOS'):<5} macOS {introduced(sso, 'macOS')}")
        verdict = "OK" if not problems else "; ".join(problems)
        print(f"{d['Identifier']:<28} iOS {introduced(so, 'iOS'):<5} macOS {introduced(so, 'macOS'):<5} {path}  {verdict}")

    # 일부러 틀린 암호 구성: 범위 밖 값과 철자가 틀린 키
    bad = {"RequirePasscode": True, "MinimumLength": 20, "MaxFailedAttempts": 3}
    problems = []
    check_keys(decl_schemas["com.apple.configuration.passcode.settings"][1]["payloadkeys"], bad, "", problems)
    print("틀린 암호 구성 검사:")
    for p in problems:
        print(f"  - {p}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]))
