"""structured.py의 작은 검증기와 jsonschema 라이브러리의 판정을 비교한다.

    python3 -m pip install jsonschema
    python3 compare_jsonschema.py
"""
import json
from importlib.metadata import version

from jsonschema import Draft202012Validator, FormatChecker

from structured import CASES, SCHEMA, SNEAKY, check, extract_json_text

plain = Draft202012Validator(SCHEMA)
with_format = Draft202012Validator(SCHEMA, format_checker=FormatChecker())


def judge(validator, obj):
    errors = sorted(validator.iter_errors(obj), key=lambda e: list(e.path))
    if not errors:
        return "통과"
    e = errors[0]
    where = "$" + "".join(f".{p}" if isinstance(p, str) else f"[{p}]" for p in e.path)
    return f"거부 {where}: {e.message}" + (f" 외 {len(errors) - 1}건" if len(errors) > 1 else "")


print("jsonschema", version("jsonschema"))
print("스키마 자체 검사:", Draft202012Validator.check_schema(SCHEMA) is None)

print("\n== 파싱된 응답만 비교 ==")
for name, raw, *_ in CASES + [(n, r) for n, r in SNEAKY]:
    text, _ = extract_json_text(raw)
    try:
        obj = json.loads(text) if text else None  # 일반 json.loads로 읽은 값을 넘긴다
    except json.JSONDecodeError:
        continue  # 파싱 단계에서 이미 걸러지는 응답은 비교하지 않는다
    mine = check(raw)
    print(f"[{name}]")
    print(f"  작은 검증기      : {'통과' if mine.ok else mine.stage + ' ' + mine.errors[0]}")
    print(f"  jsonschema       : {judge(plain, obj)}")
    print(f"  + FormatChecker  : {judge(with_format, obj)}")
