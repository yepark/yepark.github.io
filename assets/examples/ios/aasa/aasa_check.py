"""apple-app-site-association(AASA)의 applinks 규칙을 문서대로 옮긴 모의 검사기.
실제 판정은 iOS가 한다. Mac에서는 `sudo swcutil verify -d 도메인 -j 파일 -u URL`로 확인한다.
실행: python3 aasa_check.py aasa.json
"""
import json, re, sys
from urllib.parse import urlsplit, parse_qsl

APP_ID = re.compile(r"^[A-Z0-9]{10}\.[A-Za-z0-9.-]+$")

def lint(doc):
    problems = []
    details = doc.get("applinks", {}).get("details")
    if not isinstance(details, list):
        return ["applinks.details가 배열이 아니다"]
    for i, d in enumerate(details):
        if "appID" in d or "paths" in d:
            problems.append(f"details[{i}]: 예전 형식(appID, paths)이 섞였다")
        for app in d.get("appIDs", []):
            if not APP_ID.match(app):
                problems.append(f"details[{i}]: appIDs 값 '{app}'이 '팀ID.번들ID' 모양이 아니다")
        for j, c in enumerate(d.get("components", [])):
            unknown = set(c) - {"/", "?", "#", "exclude", "comment", "caseSensitive", "percentEncoded"}
            if unknown:
                problems.append(f"details[{i}].components[{j}]: 모르는 키 {sorted(unknown)}")
    return problems

def pattern_to_regex(p):
    # * = 0자 이상(탐욕적), ? = 정확히 1자, ?* = 1자 이상
    out, i = "", 0
    while i < len(p):
        if p.startswith("?*", i):
            out += ".+"; i += 2
        elif p[i] == "*":
            out += ".*"; i += 1
        elif p[i] == "?":
            out += "."; i += 1
        else:
            out += re.escape(p[i]); i += 1
    return out

def match(pattern, text, case):
    return re.fullmatch(pattern_to_regex(pattern), text, 0 if case else re.IGNORECASE) is not None

def component_matches(c, url, defaults):
    case = c.get("caseSensitive", defaults.get("caseSensitive", True))
    parts = urlsplit(url)
    if not match(c.get("/", "*"), parts.path, case):
        return False
    q = c.get("?", "*")
    if isinstance(q, dict):
        items = dict(parse_qsl(parts.query, keep_blank_values=True))
        if not all(k in items and match(v, items[k], case) for k, v in q.items()):
            return False
    elif not match(q, parts.query, case):
        return False
    return match(c.get("#", "*"), parts.fragment, case)

def decide(doc, url):
    defaults = doc["applinks"].get("defaults", {})
    for d in doc["applinks"]["details"]:
        for j, c in enumerate(d.get("components", [])):
            if component_matches(c, url, defaults):
                verdict = "앱으로 열지 않음(exclude)" if c.get("exclude") else "앱으로 연다"
                return f"{verdict} ← components[{j}] {c.get('comment', '')}".rstrip()
    return "어느 규칙에도 맞지 않음 → 브라우저"

if __name__ == "__main__":
    doc = json.load(open(sys.argv[1], encoding="utf-8"))
    print("검사:", sys.argv[1])
    for p in lint(doc) or ["형식 문제 없음"]:
        print("  -", p)
    for url in doc.get("_test_urls", []):
        print(f"  {url}\n      → {decide(doc, url)}")
