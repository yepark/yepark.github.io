"""LLM 구조화 출력(JSON) 검증과 재시도 실습.

API 키 없이 실행한다. 모델 대신 미리 적어 둔 응답(ScriptedModel)을 검증기에 넣는다.
표준 라이브러리만 사용한다.

    python3 structured.py
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# 1. 스키마: 메시지에서 뽑은 일정 하나
# ---------------------------------------------------------------------------
SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "minLength": 1, "maxLength": 40},
        "date": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$", "format": "date"},
        "start": {"type": "string", "pattern": r"^([01]\d|2[0-3]):[0-5]\d$"},
        "duration_min": {"type": "integer", "minimum": 5, "maximum": 480},
        "attendees": {
            "type": "array",
            "items": {"type": "string", "minLength": 1},
            "maxItems": 10,
        },
        "priority": {"enum": ["low", "normal", "high"]},
    },
    "required": ["title", "date", "start", "duration_min", "attendees", "priority"],
    "additionalProperties": False,
}

TODAY = dt.date(2026, 12, 17)  # 메시지를 받은 날. 업무 규칙에서 쓴다.

# ---------------------------------------------------------------------------
# 2. 작은 스키마 검증기 (이 글의 스키마에 필요한 키워드만)
# ---------------------------------------------------------------------------
TYPE_NAMES = {
    "object": "객체", "array": "배열", "string": "문자열",
    "integer": "정수", "number": "숫자", "boolean": "불리언", "null": "null",
}


def type_of(value) -> str:
    # bool은 int의 하위 클래스라서 int보다 먼저 확인해야 한다.
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def type_ok(value, expected: str) -> bool:
    actual = type_of(value)
    if expected == "number":
        return actual in ("integer", "number")
    # JSON Schema는 30.0도 integer로 본다. 여기서는 일부러 더 엄격하게 int만 받는다.
    return actual == expected


def validate(value, schema: dict, path: str = "$") -> list[str]:
    errors: list[str] = []
    expected = schema.get("type")
    if expected and not type_ok(value, expected):
        shown = json.dumps(value, ensure_ascii=False)
        return [f"{path}: {TYPE_NAMES[expected]}이어야 하는데 {TYPE_NAMES.get(type_of(value), type_of(value))} {shown}"]

    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {json.dumps(value, ensure_ascii=False)}는 허용 값 {schema['enum']}에 없음")

    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            errors.append(f"{path}: 길이 {len(value)} < 최소 {schema['minLength']}")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append(f"{path}: 길이 {len(value)} > 최대 {schema['maxLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{path}: {value!r}가 형식 {schema['pattern']}와 맞지 않음")
        elif schema.get("format") == "date":
            try:
                dt.date.fromisoformat(value)
            except ValueError:
                errors.append(f"{path}: {value!r}는 달력에 없는 날짜")

    if type_of(value) in ("integer", "number"):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: {value} < 최소 {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: {value} > 최대 {schema['maximum']}")

    if isinstance(value, list):
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{path}: 항목 {len(value)}개 > 최대 {schema['maxItems']}개")
        for i, item in enumerate(value):
            errors += validate(item, schema.get("items", {}), f"{path}[{i}]")

    if isinstance(value, dict):
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}.{key}: 필수 필드 없음")
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    errors.append(f"{path}.{key}: 스키마에 없는 필드")
        for key, sub in props.items():
            if key in value:
                errors += validate(value[key], sub, f"{path}.{key}")
    return errors


# ---------------------------------------------------------------------------
# 3. 응답 한 개를 검사하는 파이프라인
# ---------------------------------------------------------------------------
class StrictJSONError(ValueError):
    pass


def _reject_constant(name: str):
    raise StrictJSONError(f"JSON 표준에 없는 값 {name}")


def _no_duplicates(pairs):
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise StrictJSONError(f"중복 키 {key!r}")
        seen[key] = value
    return seen


def parse_strict(text: str):
    return json.loads(text, parse_constant=_reject_constant, object_pairs_hook=_no_duplicates)


FENCE = re.compile(r"^```[a-zA-Z]*\s*\n(.*?)\n?```\s*$", re.S)


def extract_json_text(raw: str) -> tuple[str | None, list[str]]:
    """의미를 바꾸지 않는 정리만 한다: 코드 펜스와 앞뒤 설명 문장 제거."""
    repairs = []
    text = raw.strip()
    m = FENCE.match(text)
    if m:
        text = m.group(1).strip()
        repairs.append("코드 펜스 제거")
    if not text.startswith("{"):
        start = text.find("{")
        if start < 0:
            return None, repairs
        text = text[start:]
        repairs.append("앞 문장 제거")
    end = text.rfind("}")
    if end >= 0 and text[end + 1:].strip():
        text = text[: end + 1]
        repairs.append("뒤 문장 제거")
    return text, repairs


def looks_truncated(text: str) -> bool:
    """문자열 밖의 { [ 와 } ] 를 세어, 열린 채로 끝났는지 본다."""
    depth, in_string, escaped = 0, False, False
    for ch in text:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch in "{[":
            depth += 1
        elif ch in "}]":
            depth -= 1
    return in_string or depth > 0


def business_rules(obj: dict) -> list[str]:
    errors = []
    day = dt.date.fromisoformat(obj["date"])
    if day < TODAY:
        errors.append(f"$.date: {obj['date']}는 메시지를 받은 {TODAY}보다 과거")
    h, m = map(int, obj["start"].split(":"))
    end = h * 60 + m + obj["duration_min"]
    if end > 24 * 60:
        errors.append(f"$.duration_min: {obj['start']} 시작 {obj['duration_min']}분이면 자정을 넘김")
    return errors


@dataclass
class Check:
    ok: bool
    stage: str  # 통과 / 추출 / 잘림 / 파싱 / 스키마 / 업무 규칙
    errors: list[str] = field(default_factory=list)
    repairs: list[str] = field(default_factory=list)
    value: dict | None = None


def check(raw: str, finish_reason: str = "stop") -> Check:
    if finish_reason == "length":
        return Check(False, "잘림", ["출력이 max_tokens에서 끊김"])
    text, repairs = extract_json_text(raw)
    if text is None:
        return Check(False, "추출", ["응답에 JSON 객체가 없음"], repairs)
    try:
        obj = parse_strict(text)
    except StrictJSONError as e:
        return Check(False, "파싱", [str(e)], repairs)
    except json.JSONDecodeError as e:
        # 오류 위치(e.pos)는 잘린 지점이 아니라 문자열이 시작한 곳을 가리킬 수 있다.
        # 그래서 괄호와 따옴표가 끝까지 닫혔는지를 따로 센다.
        if looks_truncated(text):
            return Check(False, "잘림", [f"괄호나 따옴표가 닫히지 않은 채 끝남 ({e.msg})"], repairs)
        return Check(False, "파싱", [f"{e.msg} (줄 {e.lineno}, 열 {e.colno})"], repairs)
    errors = validate(obj, SCHEMA)
    if errors:
        return Check(False, "스키마", errors, repairs)
    rule_errors = business_rules(obj)
    if rule_errors:
        return Check(False, "업무 규칙", rule_errors, repairs, obj)
    return Check(True, "통과", [], repairs, obj)


# ---------------------------------------------------------------------------
# 4. 기록해 둔 응답: 실패 유형별 한 개씩
# ---------------------------------------------------------------------------
GOOD = ('{"title": "디자인 리뷰", "date": "2026-12-18", "start": "15:00", '
        '"duration_min": 90, "attendees": ["민지", "현우"], "priority": "high"}')

CASES = [
    ("정상", GOOD, "stop"),
    ("코드 펜스", "```json\n" + GOOD + "\n```", "stop"),
    ("앞뒤 설명", "네, 일정을 정리했습니다.\n" + GOOD + "\n필요하면 수정해 주세요.", "stop"),
    ("작은따옴표", GOOD.replace('"', "'"), "stop"),
    ("끝 쉼표", GOOD[:-1] + ", }", "stop"),
    ("필드 누락", GOOD.replace('"duration_min": 90, ', ""), "stop"),
    ("타입 오류", GOOD.replace('"duration_min": 90', '"duration_min": "1시간 30분"'), "stop"),
    ("추가 필드", GOOD[:-1] + ', "location": "3층 회의실"}', "stop"),
    ("범위 밖", GOOD.replace("90", "600").replace('"high"', '"urgent"'), "stop"),
    ("잘림(finish_reason)", GOOD[:70], "length"),
    ("잘림(표시 없음)", GOOD[:70], "stop"),
    ("거절 문장", "죄송하지만 이 메시지에서는 일정을 찾을 수 없습니다.", "stop"),
    ("자정 넘김", GOOD.replace('"15:00"', '"23:30"'), "stop"),
]

# 흔히 쓰는 느슨한 검사가 통과시키는 응답
SNEAKY = [
    ("불리언을 정수 자리에", GOOD.replace('"duration_min": 90', '"duration_min": true')),
    ("NaN", GOOD.replace('"duration_min": 90', '"duration_min": NaN')),
    ("중복 키", GOOD[:-1] + ', "priority": "low"}'),
    ("없는 날짜", GOOD.replace("2026-12-18", "2026-02-30")),
    ("소수 분", GOOD.replace('"duration_min": 90', '"duration_min": 90.0')),
]


def naive_check(raw: str) -> bool:
    """많이 보이는 검사: json.loads + 키 존재 + isinstance."""
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        return False
    required = SCHEMA["required"]
    return (isinstance(obj, dict) and all(k in obj for k in required)
            and isinstance(obj["duration_min"], (int, float))
            and isinstance(obj["date"], str)
            and re.fullmatch(r"\d{4}-\d{2}-\d{2}", obj["date"]) is not None)


# ---------------------------------------------------------------------------
# 5. 재시도 루프
# ---------------------------------------------------------------------------
SYSTEM = ("메시지에서 일정 하나를 뽑아 JSON 객체 하나만 출력한다. "
          "스키마: " + json.dumps(SCHEMA, ensure_ascii=False))
USER = "금요일(12/18) 오후 3시에 민지, 현우랑 디자인 리뷰 1시간 반 잡아줘. 중요한 거야."


class ScriptedModel:
    """미리 정한 응답을 차례로 돌려주는 가짜 모델. 글자 수를 토큰 수 대신 쓴다."""

    def __init__(self, replies: list[str]):
        self.replies = list(replies)
        self.calls: list[dict] = []

    def generate(self, messages: list[dict], max_tokens: int) -> tuple[str, str]:
        reply = self.replies[min(len(self.calls), len(self.replies) - 1)]
        self.calls.append({"messages": len(messages), "max_tokens": max_tokens})
        if len(reply) > max_tokens:
            return reply[:max_tokens], "length"
        return reply, "stop"


def feedback(errors: list[str]) -> str:
    lines = "\n".join(f"- {e}" for e in errors)
    return ("직전 출력이 스키마 검사를 통과하지 못했다.\n" + lines +
            "\n위 항목만 고친 JSON 객체 하나를 다시 출력한다. 설명 문장은 쓰지 않는다.")



def run_with_retry(model: ScriptedModel, max_attempts: int = 3, max_tokens: int = 200,
                   token_cap: int = 800, verbose: bool = True):
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": USER}]
    last_errors = None
    for attempt in range(1, max_attempts + 1):
        raw, finish = model.generate(messages, max_tokens)
        result = check(raw, finish)
        if verbose:
            mark = "통과" if result.ok else result.stage
            print(f"  시도 {attempt} (max_tokens={max_tokens}): {mark}"
                  + (f" | 수리: {', '.join(result.repairs)}" if result.repairs else ""))
            for e in result.errors:
                print(f"      {e}")
        if result.ok:
            return "성공", attempt, result
        if result.stage == "업무 규칙":
            return "사용자 확인", attempt, result  # 모델이 아니라 사람에게 물어야 한다
        if result.stage == "잘림":
            if max_tokens * 2 > token_cap:
                return "중단: 출력 한도", attempt, result
            max_tokens *= 2  # 같은 요청을 더 큰 한도로 다시 보낸다
            continue
        if result.errors == last_errors:
            return "중단: 같은 오류 반복", attempt, result
        last_errors = result.errors
        messages += [{"role": "assistant", "content": raw},
                     {"role": "user", "content": feedback(result.errors)}]
    return "중단: 시도 소진", max_attempts, result


SCENARIOS = [
    ("첫 시도에 통과", [GOOD]),
    ("필드 누락 + 추가 필드 → 고침", [
        GOOD.replace('"duration_min": 90, ', "")[:-1] + ', "location": "3층"}', GOOD]),
    ("두 번 틀리고 세 번째 통과", [
        GOOD.replace('"duration_min": 90', '"duration_min": "90분"'),
        GOOD.replace('"high"', '"urgent"'), GOOD]),
    ("잘림 → 한도 두 배", [GOOD]),  # max_tokens=120으로 시작
    ("같은 오류 반복", [GOOD.replace('"high"', '"urgent"')] * 3),
    ("업무 규칙 위반", [GOOD.replace('"15:00"', '"23:30"')]),
]


def main():
    print("== 1. 실패 유형별 검사 ==")
    for name, raw, finish in CASES:
        r = check(raw, finish)
        detail = r.errors[0] if r.errors else ""
        more = f" 외 {len(r.errors) - 1}건" if len(r.errors) > 1 else ""
        repairs = f" [수리: {', '.join(r.repairs)}]" if r.repairs else ""
        print(f"{name:<18} {r.stage:<6} {detail}{more}{repairs}")

    try:
        json.loads(GOOD[:70])
    except json.JSONDecodeError as e:
        print(f"참고: 70글자에서 자른 응답의 JSONDecodeError 위치 pos={e.pos}, 텍스트 길이={len(GOOD[:70])}")

    print("\n== 2. 느슨한 검사 vs 엄격한 검사 ==")
    for name, raw in SNEAKY:
        r = check(raw)
        loose = "통과" if naive_check(raw) else "거부"
        strict = "통과" if r.ok else f"거부({r.stage}: {r.errors[0]})"
        print(f"{name:<12} 느슨한 검사={loose:<3} 엄격한 검사={strict}")
    print("참고: json.loads('NaN') =", json.loads("NaN"), "| math.isnan:", math.isnan(json.loads("NaN")))
    print("참고: 중복 키를 json.loads로 읽으면 priority =",
          json.loads(GOOD[:-1] + ', "priority": "low"}')["priority"])

    print("\n== 3. 재시도 피드백 메시지 예 ==")
    print(feedback(check(SCENARIOS[1][1][0]).errors))

    print("\n== 4. 재시도 시나리오 ==")
    summary = []
    for name, replies in SCENARIOS:
        print(f"[{name}]")
        model = ScriptedModel(replies)
        start_tokens = 120 if name.startswith("잘림") else 200
        outcome, attempts, result = run_with_retry(model, max_tokens=start_tokens)
        print(f"  => {outcome}, 모델 호출 {len(model.calls)}회")
        summary.append((name, outcome, len(model.calls)))

    print("\n== 5. 요약 ==")
    for name, outcome, calls in summary:
        print(f"{name:<26} {outcome:<16} 호출 {calls}회")
    print("기록 응답 길이(글자):", len(GOOD))


if __name__ == "__main__":
    main()
