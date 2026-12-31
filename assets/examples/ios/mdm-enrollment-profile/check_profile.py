"""등록 프로파일을 Apple이 공개한 스키마(schema/*.yaml)로 검사하고, 일부러 망가뜨린 사본도 검사한다.

  python3 -m pip install -r requirements.txt   # PyYAML
  python3 build_profile.py
  python3 check_profile.py enrollment.mobileconfig

검사 항목은 두 종류로 나눠 출력한다.
  [스키마]  YAML에 기계적으로 적힌 것: presence(필수), type, format(정규식), rangelist,
            subkeys, repetition, 알 수 없는 키, supportedOS.iOS.multiple
  [설명문]  YAML에 정규식이나 범위로는 없고 content 설명 문장에만 있는 규칙을 옮긴 것:
            Topic 접두어, AccessRights의 0 금지·비트 의존 관계, 비트 값 해석
  [참조]    프로파일 안의 교차 참조: IdentityCertificateUUID가 같은 프로파일의 페이로드를
            가리키는지, PayloadUUID·PayloadIdentifier가 겹치지 않는지
기기에 설치하거나 MDM 서버와 통신하지 않는다. 구조만 본다.
"""
from __future__ import annotations

import copy
import datetime as dt
import plistlib
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
SCHEMA = HERE / "schema"

TYPES = {
    "<string>": str, "<integer>": int, "<boolean>": bool, "<dictionary>": dict,
    "<array>": list, "<data>": bytes, "<date>": dt.datetime, "<real>": (int, float),
}
CERT_TYPES = {"com.apple.security.scep", "com.apple.security.acme",
              "com.apple.security.pkcs12", "com.apple.security.pkcs1",
              "com.apple.security.root", "com.apple.security.pem"}


def load(name: str) -> dict:
    return yaml.safe_load((SCHEMA / f"{name}.yaml").read_text(encoding="utf-8"))


TOP = load("TopLevel")
COMMON = load("CommonPayloadKeys")
BY_TYPE = {d["payload"]["payloadtype"]: d
           for d in (load("com.apple.mdm"), load("com.apple.security.scep"))}


def type_ok(spec: str, v) -> bool:
    if spec == "<any>" or spec not in TYPES:
        return True
    if spec in ("<integer>", "<real>") and isinstance(v, bool):
        return False  # plist의 true/false는 정수가 아니다
    return isinstance(v, TYPES[spec])


def check_value(k: dict, v, path: str, out: list[str]) -> None:
    t = k.get("type", "<any>")
    if not type_ok(t, v):
        out.append(f"[스키마] 타입 불일치: {path} = {v!r} ({type(v).__name__}, 스키마 {t})")
        return
    if "format" in k and isinstance(v, str) and not re.fullmatch(k["format"], v):
        out.append(f"[스키마] 형식 불일치: {path} = {v!r} (format {k['format']})")
    if "rangelist" in k and t != "<array>" and v not in k["rangelist"]:
        out.append(f"[스키마] 허용 목록 밖: {path} = {v!r} (허용 {k['rangelist']})")
    subs = k.get("subkeys") or []
    if isinstance(v, dict) and subs:
        check_dict(subs, v, path + ".", out)
    elif isinstance(v, list) and subs:
        item = subs[0]
        rep = item.get("repetition") or {}
        if "min" in rep and len(v) < rep["min"] or "max" in rep and len(v) > rep["max"]:
            out.append(f"[스키마] 개수 불일치: {path} 항목 {len(v)}개 (repetition {rep})")
        for i, x in enumerate(v):
            check_value(item, x, f"{path}[{i}]", out)


def check_dict(keys: list[dict], d: dict, path: str, out: list[str]) -> None:
    known = {k["key"]: k for k in keys}
    if "ANY" in known:
        return
    for name, k in known.items():
        if k.get("presence") == "required" and name not in d:
            out.append(f"[스키마] 필수 키 없음: {path}{name}")
    for name, v in d.items():
        if name not in known:
            out.append(f"[스키마] 스키마에 없는 키: {path}{name}")
            continue
        check_value(known[name], v, path + name, out)


def access_bits(schema: dict) -> dict[int, str]:
    """com.apple.mdm.yaml의 AccessRights 설명 문장에서 비트 목록을 읽는다."""
    k = next(k for k in schema["payloadkeys"] if k["key"] == "AccessRights")
    return {int(b): text for b, text in re.findall(r"- `(\d+)`: (.+?)\.?$", k["content"], re.M)}


def check_access_rights(v: int, bits: dict[int, str], path: str, out: list[str]) -> None:
    if not isinstance(v, int) or isinstance(v, bool):
        return  # 타입 오류는 스키마 검사가 이미 보고한다
    if v == 0:
        out.append(f"[설명문] {path} = 0 (설명문: Don't set to `0`)")
    if v & 2 and not v & 1:
        out.append(f"[설명문] {path} = {v}: 2(프로파일 설치·제거)를 켜면 1(조회)도 켜야 함")
    if v & 128 and not v & 64:
        out.append(f"[설명문] {path} = {v}: 128(프로비저닝 프로파일 설치·제거)을 켜면 64도 켜야 함")
    unknown = v & ~sum(bits)
    if v < 0 or unknown:
        out.append(f"[설명문] {path} = {v}: 설명문에 없는 비트 {unknown:#x}")


def check_profile(p: dict) -> list[str]:
    out: list[str] = []
    check_dict(TOP["payloadkeys"], p, "", out)
    items = p.get("PayloadContent") or []
    common = COMMON["payloadkeys"]
    uuids: dict[str, str] = {}
    idents: set[str] = set()
    count: dict[str, int] = {}
    for i, it in enumerate(items):
        ptype = it.get("PayloadType", "?")
        path = f"PayloadContent[{i}]({ptype})."
        count[ptype] = count.get(ptype, 0) + 1
        schema = BY_TYPE.get(ptype)
        if schema is None:
            out.append(f"[스키마] 이 예제에 스키마가 없는 페이로드: {ptype}")
            continue
        # 공통 키(PayloadUUID 등) + 페이로드별 키. 페이로드 쪽 정의가 있으면 그쪽을 쓴다.
        merged = {k["key"]: k for k in common}
        merged.update({k["key"]: k for k in schema["payloadkeys"]})
        check_dict(list(merged.values()), it, path, out)
        if "PayloadUUID" in it:
            if it["PayloadUUID"] in uuids or it["PayloadUUID"] == p.get("PayloadUUID"):
                out.append(f"[참조] PayloadUUID 중복: {path}PayloadUUID = {it['PayloadUUID']}")
            uuids[it["PayloadUUID"]] = ptype
        if it.get("PayloadIdentifier") in idents:
            out.append(f"[참조] PayloadIdentifier 중복: {it['PayloadIdentifier']}")
        idents.add(it.get("PayloadIdentifier"))
        if ptype == "com.apple.mdm":
            topic = it.get("Topic")
            if isinstance(topic, str) and not topic.startswith("com.apple.mgmt."):
                out.append(f"[설명문] {path}Topic = {topic!r}: 'com.apple.mgmt.'로 시작해야 함")
            if "AccessRights" in it:
                check_access_rights(it["AccessRights"], access_bits(schema), path + "AccessRights", out)
    for ptype, n in count.items():
        ios = (BY_TYPE.get(ptype) or {}).get("payload", {}).get("supportedOS", {}).get("iOS", {})
        if n > 1 and ios.get("multiple") is False:
            out.append(f"[스키마] {ptype} 페이로드가 {n}개 (iOS multiple: false)")
    for i, it in enumerate(items):
        if it.get("PayloadType") != "com.apple.mdm":
            continue
        ref = it.get("IdentityCertificateUUID")
        if isinstance(ref, str):
            if ref not in uuids:
                out.append(f"[참조] IdentityCertificateUUID {ref} 를 PayloadUUID로 가진 페이로드가 없음")
            elif uuids[ref] not in CERT_TYPES:
                out.append(f"[참조] IdentityCertificateUUID 가 인증서가 아닌 {uuids[ref]} 를 가리킴")
    return out


def mdm_of(p: dict) -> dict:
    return next(x for x in p["PayloadContent"] if x["PayloadType"] == "com.apple.mdm")


def scep_of(p: dict) -> dict:
    return next(x for x in p["PayloadContent"] if x["PayloadType"] == "com.apple.security.scep")


def breakages():
    def drop_topic(p): del mdm_of(p)["Topic"]
    def ar_zero(p): mdm_of(p)["AccessRights"] = 0
    def ar_2_only(p): mdm_of(p)["AccessRights"] = 2
    def ar_8192(p): mdm_of(p)["AccessRights"] = 8191 | 8192
    def bad_ref(p): mdm_of(p)["IdentityCertificateUUID"] = "8A7B2C3D-0000-4000-8000-0000000000FF"
    def sign_str(p): mdm_of(p)["SignMessage"] = "true"
    def http_url(p): mdm_of(p)["ServerURL"] = "http://mdm.example.com/mdm/connect"
    def typo_key(p): mdm_of(p)["CheckinURL"] = mdm_of(p).pop("CheckInURL")
    def keysize(p): scep_of(p)["PayloadContent"]["Keysize"] = 3072
    def no_scep_url(p): del scep_of(p)["PayloadContent"]["URL"]
    def two_mdm(p):
        extra = copy.deepcopy(mdm_of(p))
        extra["PayloadUUID"] = "8A7B2C3D-0000-4000-8000-000000000004"
        extra["PayloadIdentifier"] += ".2"
        p["PayloadContent"].append(extra)
    def other_topic(p):
        mdm_of(p)["Topic"] = "com.apple.mgmt.External.11111111-2222-3333-4444-555555555555"
    def same_url(p): del mdm_of(p)["CheckInURL"]
    return [
        ("Topic 삭제", drop_topic),
        ("AccessRights = 0", ar_zero),
        ("AccessRights = 2 (1 없이)", ar_2_only),
        ("AccessRights = 16383 (8192 비트 추가)", ar_8192),
        ("IdentityCertificateUUID가 없는 UUID", bad_ref),
        ("SignMessage를 문자열 \"true\"로", sign_str),
        ("ServerURL을 http://로", http_url),
        ("CheckInURL 오타(CheckinURL)", typo_key),
        ("SCEP Keysize = 3072", keysize),
        ("SCEP URL 삭제", no_scep_url),
        ("com.apple.mdm 페이로드 2개", two_mdm),
        ("CheckInURL 생략", same_url, "오류 아님. 설명문: 없으면 ServerURL을 쓴다"),
        ("Topic을 푸시 인증서와 다른 UUID로", other_topic, "푸시 인증서는 프로파일 밖에 있어 비교할 수 없다"),
    ]


def main(path: Path) -> int:
    print(f"Python {sys.version.split()[0]}, PyYAML {yaml.__version__}")
    p = plistlib.loads(path.read_bytes())
    mdm_schema = BY_TYPE["com.apple.mdm"]
    req = [k["key"] for k in mdm_schema["payloadkeys"] if k.get("presence") == "required"]
    opt = [k["key"] for k in mdm_schema["payloadkeys"] if k.get("presence") != "required"]
    print(f"com.apple.mdm 스키마: 필수 {req}, 선택 {len(opt)}개")
    scep_keys = {k["key"]: k for k in BY_TYPE["com.apple.security.scep"]["payloadkeys"][0]["subkeys"]}
    print(f"SCEP Keysize 허용 {scep_keys['Keysize']['rangelist']}, 기본값 {scep_keys['Keysize']['default']}")

    print(f"\n== {path.name} ==")
    problems = check_profile(p)
    print("문제 없음" if not problems else "\n".join(problems))
    ar = mdm_of(p).get("AccessRights")
    bits = access_bits(mdm_schema)
    print(f"AccessRights {ar} = " + " + ".join(str(b) for b in bits if ar & b))
    for b, text in bits.items():
        print(f"  {'x' if ar & b else ' '} {b:>4}  {text}")

    print("\n== 일부러 망가뜨린 사본 ==")
    for title, mutate, *note in breakages():
        q = copy.deepcopy(p)
        mutate(q)
        found = check_profile(q)
        print(f"- {title}: " + (f"통과 ({note[0] if note else '스키마상 문제 없음'})" if not found else found[0]))
        for extra in found[1:]:
            print(f"    {extra}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "enrollment.mobileconfig")))
