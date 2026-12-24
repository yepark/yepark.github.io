---
title: "LLM 구조화 출력(JSON) 검증과 재시도"
description: "모델이 돌려준 JSON을 추출·엄격한 파싱·잘림 판정·스키마·업무 규칙 단계로 검사하고, 단계마다 다른 재시도 규칙을 기록된 응답 13종과 표준 라이브러리 Python으로 확인합니다."
parent: AI
study_group: verification
nav_order: 22
permalink: /ai/using-ai/structured-output/
date: 2026-12-17
first_written: 2026-12-17
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
seo:
  type: BlogPosting
tags: [AI, LLM, Structured-Output, JSON-Schema, Python]
---

# LLM 구조화 출력(JSON) 검증과 재시도
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/d67bd50f-4801-492a-92f1-0702bef9ea1b/artifact/d3e15d8e-a06c-4916-9382-91a3a511a3b5" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 29분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

“금요일(12/18) 오후 3시에 민지, 현우랑 디자인 리뷰 1시간 반 잡아줘. 중요한 거야.” 이 메시지를 모델에 보내 일정 JSON을 받고, 그 값으로 캘린더에 일정을 만든다고 하자. 대부분은 기대한 JSON이 온다. 그런데 가끔은 앞에 “네, 정리했습니다.”가 붙고, `duration_min`에 `"1시간 30분"`이 들어오고, 출력이 중간에 끊긴다.

`json.loads` 한 줄로 받으면 이 중 일부는 예외로 터지고, 일부는 **예외 없이 잘못된 값으로 통과한다**. 이 글은 실패 유형별로 기록해 둔 응답 13개를 검증기에 넣어 어느 단계에서 걸리는지 보고, 걸린 단계에 따라 다르게 대응하는 재시도 루프를 만든다. 모델 API는 부르지 않는다.

[프롬프트 엔지니어링](/ai/using-ai/prompt-engineering/)에서는 JSON 형식을 점수로 셌고, [LangChain](/ai/using-ai/langchain/)에서는 `with_structured_output`을 썼다. 여기서는 그 아래 단계, 응답 문자열을 받아 믿을 수 있는 값으로 바꾸는 코드를 직접 만든다.

## 검사를 단계로 나누고, 단계마다 대응을 다르게 한다

모델 출력의 실패는 종류에 따라 고치는 주체가 다르다. 코드 펜스는 프로그램이 지우면 되고, 빠진 필드는 모델에게 다시 시켜야 하며, 자정을 넘기는 일정은 사용자에게 물어야 한다. 그래서 검사를 다섯 단계로 나누고, 처음 걸린 단계의 이름을 결과로 남긴다.

| 단계 | 검사하는 것 | 걸렸을 때 |
| --- | --- | --- |
| 추출 | 응답 안에 JSON 객체가 있는가 | 코드 펜스와 앞뒤 문장은 지운다. 객체가 없으면 다시 요청한다 |
| 잘림 | 출력이 한도에서 끊겼는가 | 같은 요청을 더 큰 출력 한도로 다시 보낸다 |
| 파싱 | JSON 문법에 맞는가, 표준 밖 값이나 중복 키가 없는가 | 오류를 알려 주고 다시 요청한다 |
| 스키마 | 필드, 타입, 허용 값, 범위가 맞는가 | 오류 경로를 알려 주고 다시 요청한다 |
| 업무 규칙 | 값끼리 앞뒤가 맞는가 | 모델이 아니라 사용자에게 확인한다 |
{: .compare}

## 예제 실행

[structured-output 전체 소스 다운로드](/assets/examples/ai/structured-output.zip)를 풀고 실행한다. Python 3.13.18에서 확인했고, `structured.py`는 표준 라이브러리만 쓴다. 비교용 `compare_jsonschema.py`만 jsonschema 4.26.0이 필요하다.

```bash
python3 structured.py
python3 -m pip install -r requirements.txt
python3 compare_jsonschema.py
```

응답은 사람이 실패 유형별로 적어 둔 문자열이다. 그래서 아래 결과는 검증기와 루프가 어떻게 동작하는지를 보여 줄 뿐, 실제 모델이 얼마나 자주 틀리는지를 나타내지 않는다.

## 스키마부터 정한다

일정 하나를 JSON Schema로 적는다. 이 dict를 프롬프트에 넣고, 검증기에도 그대로 넘긴다.

```python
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
```

세 가지를 일부러 정했다.

- **시간은 분 단위 정수로 받는다.** “1시간 반”, “90분”, “1.5h”를 프로그램이 해석하지 않게, 변환은 모델의 몫으로 둔다.
- **우선순위는 열거형으로 묶는다.** 자유 문자열이면 `"중요"`, `"urgent"`, `"High"`가 모두 들어온다.
- **모르는 필드를 막는다.** `additionalProperties: false`가 없으면 모델이 덧붙인 `location`이 조용히 저장 코드까지 흘러간다.
{: .card-grid}

예제에는 이 스키마에 필요한 키워드만 처리하는 80줄 정도의 작은 검증기가 들어 있다. 동작을 보기 위한 구현이고, 제품에서는 검증된 JSON Schema 라이브러리를 쓴다. 뒤에서 jsonschema와 판정을 나란히 비교한다.

## 1단계: 추출은 의미를 바꾸지 않는 정리만 한다

모델은 JSON을 코드 펜스로 감싸거나 앞뒤에 인사말을 붙이곤 한다. 이것은 값의 의미를 건드리지 않으므로 다시 요청하지 않고 프로그램이 지운다. 지운 내용은 `repairs`에 남긴다.

```python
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
```

이 정리는 “첫 `{`부터 마지막 `}`까지”라는 단순한 규칙이다. 설명 문장 안에 중괄호가 있으면 엉뚱한 범위를 자른다. 그래도 잘못 자른 텍스트는 다음 단계의 파싱이나 스키마에서 걸리므로, 정리 단계가 틀린 값을 통과시키지는 않는다.

여기서 멈춰야 할 선이 있다. 작은따옴표를 큰따옴표로 바꾸거나, `"1시간 30분"`을 90으로 고치거나, 끊긴 JSON에 `"}`를 붙여 닫는 것은 정리가 아니라 **추측**이다. 특히 잘린 JSON을 닫으면 문법은 맞지만 마지막 값이 반쯤 잘린 채로 저장된다.

## 2단계: 끊긴 출력은 따로 구분한다

잘림을 다른 파싱 오류와 구분하는 이유는 대응이 다르기 때문이다. 문법 오류는 모델에게 고쳐 달라고 하지만, 잘림은 같은 요청을 더 큰 출력 한도로 보내면 된다.

API가 응답과 함께 종료 이유(`finish_reason`, `stop_reason` 등)를 주면 그것이 가장 확실하다. 그 값이 없거나 믿기 어려울 때를 위해, 문자열 밖의 괄호와 따옴표가 닫혔는지 센다.

```python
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
```

처음에는 `JSONDecodeError`의 오류 위치가 텍스트 끝이면 잘림으로 보려고 했다. 그런데 126글자 응답을 70글자에서 자르면 오류 위치는 끝이 아니었다.

```text
참고: 70글자에서 자른 응답의 JSONDecodeError 위치 pos=60, 텍스트 길이=70
```

`Unterminated string` 오류는 끊긴 지점이 아니라 **닫히지 않은 문자열이 시작한 곳**을 가리킨다. 오류 위치만 보면 잘림을 문법 오류로 잘못 분류하고, 모델에게 “문법을 고쳐라”라고 엉뚱한 요청을 보내게 된다.

## 3단계: 파싱은 표준 밖의 값까지 막는다

Python의 `json.loads`는 기본 설정에서 두 가지를 조용히 받아들인다. JSON 표준(RFC 8259)에 없는 `NaN`, `Infinity`를 숫자로 읽고, 같은 키가 두 번 나오면 마지막 값을 쓴다.

```text
참고: json.loads('NaN') = nan | math.isnan: True
참고: 중복 키를 json.loads로 읽으면 priority = low
```

두 번째 줄은 `"priority": "high"` 뒤에 `"priority": "low"`가 한 번 더 붙은 응답이다. 예외 없이 `low`가 됐다. 사람이 보면 `high`가 먼저 눈에 들어오므로 로그를 봐도 놓치기 쉽다. `json.loads`의 두 훅으로 둘 다 오류로 바꾼다.

```python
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
```

`parse_constant`는 `NaN`, `Infinity`, `-Infinity`를 만났을 때 불리고, `object_pairs_hook`은 객체를 dict로 만들기 전에 키-값 쌍 목록을 받는다. 중복을 검사할 수 있는 곳은 여기뿐이다. 파싱이 끝나 dict가 된 뒤에는 앞의 값이 이미 사라졌다.

## 4단계: 스키마 검증은 경로와 이유를 남긴다

스키마 검증기는 오류마다 `$.duration_min`처럼 위치를 붙인다. 이 문장이 그대로 재시도 요청에 들어가므로, 모델이 어느 필드를 고쳐야 하는지 알 수 있게 쓴다.

타입 검사에는 Python 특유의 함정이 있다. `bool`이 `int`의 하위 클래스라서 `isinstance(True, int)`가 참이다. 그래서 타입을 판별할 때 `bool`을 먼저 확인한다.

```python
def type_of(value) -> str:
    # bool은 int의 하위 클래스라서 int보다 먼저 확인해야 한다.
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    ...
```

흔히 쓰는 느슨한 검사, 즉 `json.loads` 뒤에 필수 키가 있는지와 `isinstance(..., (int, float))`, 날짜 정규식만 보는 코드에 다섯 가지 응답을 넣어 엄격한 검사와 비교했다.

```text
== 2. 느슨한 검사 vs 엄격한 검사 ==
불리언을 정수 자리에  느슨한 검사=통과  엄격한 검사=거부(스키마: $.duration_min: 정수이어야 하는데 불리언 true)
NaN          느슨한 검사=통과  엄격한 검사=거부(파싱: JSON 표준에 없는 값 NaN)
중복 키         느슨한 검사=통과  엄격한 검사=거부(파싱: 중복 키 'priority')
없는 날짜        느슨한 검사=통과  엄격한 검사=거부(스키마: $.date: '2026-02-30'는 달력에 없는 날짜)
소수 분         느슨한 검사=통과  엄격한 검사=거부(스키마: $.duration_min: 정수이어야 하는데 숫자 90.0)
```

다섯 개 모두 느슨한 검사를 통과했다. `2026-02-30`은 `\d{4}-\d{2}-\d{2}` 정규식에는 맞지만 달력에 없는 날짜다. 그래서 정규식 뒤에 `date.fromisoformat`으로 한 번 더 확인한다. 마지막 `90.0`은 판단이 갈리는 경우라 뒤의 jsonschema 비교에서 다시 본다.

## 5단계: 업무 규칙은 스키마 뒤에 따로 둔다

스키마는 값 하나하나의 모양만 본다. `start`가 `"23:30"`이고 `duration_min`이 90이면 각 값은 모두 유효하지만, 일정이 자정을 넘긴다. 이렇게 값끼리의 관계는 업무 규칙으로 따로 검사한다.

```python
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
```

업무 규칙 위반은 모델에게 다시 시키지 않는다. 사용자가 정말 밤샘 작업을 잡으려 했을 수도 있고, 메시지에 시각이 잘못 적혔을 수도 있다. 모델은 이 질문에 답할 정보가 없으므로, 재시도하면 아무 숫자나 바꿔서 규칙만 통과시킬 위험이 있다.

## 실패 유형 13개를 넣어 본다

정상 응답 하나를 기준으로, 실패 유형마다 응답을 한 개씩 만들어 검사 함수 `check`에 넣었다.

```text
== 1. 실패 유형별 검사 ==
정상                 통과
코드 펜스              통과      [수리: 코드 펜스 제거]
앞뒤 설명              통과      [수리: 앞 문장 제거, 뒤 문장 제거]
작은따옴표              파싱     Expecting property name enclosed in double quotes (줄 1, 열 2)
끝 쉼표               파싱     Illegal trailing comma before end of object (줄 1, 열 126)
필드 누락              스키마    $.duration_min: 필수 필드 없음
타입 오류              스키마    $.duration_min: 정수이어야 하는데 문자열 "1시간 30분"
추가 필드              스키마    $.location: 스키마에 없는 필드
범위 밖               스키마    $.duration_min: 600 > 최대 480 외 1건
잘림(finish_reason)  잘림     출력이 max_tokens에서 끊김
잘림(표시 없음)          잘림     괄호나 따옴표가 닫히지 않은 채 끝남 (Unterminated string starting at)
거절 문장              추출     응답에 JSON 객체가 없음
자정 넘김              업무 규칙  $.duration_min: 23:30 시작 90분이면 자정을 넘김
```

정상 응답과, 코드 펜스나 앞뒤 문장만 지운 응답 2개가 통과했다. 나머지 10개는 각자 다른 단계에서 멈췄다. “범위 밖” 응답의 나머지 1건은 `"urgent"`가 허용 값에 없다는 오류다. 검증기는 첫 오류에서 멈추지 않고 모든 오류를 모은다. 재시도 한 번에 여러 필드를 함께 고치게 하려면 오류를 전부 돌려줘야 한다.

## 재시도 루프

검사 결과의 단계에 따라 루프가 다음 행동을 정한다.

```python
def run_with_retry(model: ScriptedModel, max_attempts: int = 3, max_tokens: int = 200,
                   token_cap: int = 800, verbose: bool = True):
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": USER}]
    last_errors = None
    for attempt in range(1, max_attempts + 1):
        raw, finish = model.generate(messages, max_tokens)
        result = check(raw, finish)
        ...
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
```

`model`은 미리 정한 응답을 차례로 돌려주는 가짜 모델이다. 글자 수를 토큰 수 대신 써서, 응답이 `max_tokens`보다 길면 잘라서 `"length"`를 돌려준다.

스키마 오류가 나면 직전 응답과 함께 아래 메시지를 대화에 붙인다. 오류 문장은 검증기가 만든 것을 그대로 쓴다.

```text
직전 출력이 스키마 검사를 통과하지 못했다.
- $.duration_min: 필수 필드 없음
- $.location: 스키마에 없는 필드
위 항목만 고친 JSON 객체 하나를 다시 출력한다. 설명 문장은 쓰지 않는다.
```

1. **요청** 시스템 지시와 사용자 메시지를 보내고 `max_tokens`를 정한다
2. **검사** 응답을 추출 → 잘림 → 파싱 → 스키마 → 업무 규칙 순으로 검사한다
3. **통과했나?**
   - 예: 값을 돌려준다. 캘린더 저장 같은 부작용은 이때 한 번만 일어난다
   - 아니오: 걸린 단계를 본다
4. **단계별 대응**
   - 업무 규칙: 재시도하지 않고 사용자에게 확인한다
   - 잘림: 대화는 그대로 두고 `max_tokens`를 두 배로 늘린다. 상한을 넘으면 중단한다
   - 추출·파싱·스키마: 직전 오류와 같으면 중단한다. 다르면 오류 목록을 대화에 붙인다
5. **반복** 시도 횟수가 남았으면 1단계로 돌아간다. 소진되면 마지막 오류와 함께 실패를 돌려준다
{: .logic-flow data-title="구조화 출력 재시도 루프"}

여섯 가지 시나리오를 돌린 결과다.

```text
== 4. 재시도 시나리오 ==
[첫 시도에 통과]
  시도 1 (max_tokens=200): 통과
  => 성공, 모델 호출 1회
[필드 누락 + 추가 필드 → 고침]
  시도 1 (max_tokens=200): 스키마
      $.duration_min: 필수 필드 없음
      $.location: 스키마에 없는 필드
  시도 2 (max_tokens=200): 통과
  => 성공, 모델 호출 2회
[두 번 틀리고 세 번째 통과]
  시도 1 (max_tokens=200): 스키마
      $.duration_min: 정수이어야 하는데 문자열 "90분"
  시도 2 (max_tokens=200): 스키마
      $.priority: "urgent"는 허용 값 ['low', 'normal', 'high']에 없음
  시도 3 (max_tokens=200): 통과
  => 성공, 모델 호출 3회
[잘림 → 한도 두 배]
  시도 1 (max_tokens=120): 잘림
      출력이 max_tokens에서 끊김
  시도 2 (max_tokens=240): 통과
  => 성공, 모델 호출 2회
[같은 오류 반복]
  시도 1 (max_tokens=200): 스키마
      $.priority: "urgent"는 허용 값 ['low', 'normal', 'high']에 없음
  시도 2 (max_tokens=200): 스키마
      $.priority: "urgent"는 허용 값 ['low', 'normal', 'high']에 없음
  => 중단: 같은 오류 반복, 모델 호출 2회
[업무 규칙 위반]
  시도 1 (max_tokens=200): 업무 규칙
      $.duration_min: 23:30 시작 90분이면 자정을 넘김
  => 사용자 확인, 모델 호출 1회
```

“같은 오류 반복”은 최대 3회 중 2회에서 멈췄다. 오류 메시지를 보고도 같은 값을 낸 모델은 세 번째에도 같은 값을 낼 가능성이 높으므로, 남은 호출을 쓰지 않는다. “업무 규칙 위반”은 호출 1회로 끝나고 사용자 확인으로 넘어갔다.

재시도는 응답을 검증하는 구간 안에서만 돈다. 캘린더 저장처럼 밖에 흔적을 남기는 일은 통과한 값으로 루프가 끝난 뒤 한 번만 한다. 저장까지 루프 안에 넣으면 재시도할 때마다 일정이 하나씩 늘어날 수 있다.

## jsonschema 라이브러리와 비교한다

같은 응답을 jsonschema 4.26.0의 `Draft202012Validator`에도 넣었다. 파싱 단계에서 이미 걸리는 응답은 빼고, 일반 `json.loads`로 읽은 값을 넘겼다. 판정이 갈린 부분만 옮긴다.

```text
[자정 넘김]
  작은 검증기      : 업무 규칙 $.duration_min: 23:30 시작 90분이면 자정을 넘김
  jsonschema       : 통과
  + FormatChecker  : 통과
[중복 키]
  작은 검증기      : 파싱 중복 키 'priority'
  jsonschema       : 통과
  + FormatChecker  : 통과
[없는 날짜]
  작은 검증기      : 스키마 $.date: '2026-02-30'는 달력에 없는 날짜
  jsonschema       : 통과
  + FormatChecker  : 거부 $.date: '2026-02-30' is not a 'date'
[소수 분]
  작은 검증기      : 스키마 $.duration_min: 정수이어야 하는데 숫자 90.0
  jsonschema       : 통과
  + FormatChecker  : 통과
```

필드 누락, 타입 오류, 추가 필드, 범위 밖, 불리언, NaN은 두 검증기가 모두 거부했다. 갈린 네 가지에는 각각 이유가 있다.

- **자정 넘김** 스키마로는 값 사이의 관계를 표현하기 어렵다. 업무 규칙은 스키마 검증과 별도로 둔다.
- **중복 키** 스키마 검증기는 이미 파싱된 dict를 받는다. 중복은 파싱 단계에서 사라졌으므로 볼 방법이 없다. JSON Schema 2020-12 명세도 같은 키가 두 번 나온 객체의 동작을 정의하지 않는다.
- **없는 날짜** JSON Schema 2020-12에서 `format`은 기본적으로 주석이다. 명세는 형식 검사를 켜고 끄는 옵션을 두되 기본값은 꺼짐이어야 한다고 적는다. jsonschema에서는 `format_checker=FormatChecker()`를 넘겨야 `date` 형식을 검사했다.
- **소수 분** JSON Schema의 데이터 모델은 정수와 다른 숫자를 구분하지 않아 `90.0`도 integer로 통과한다. 받는 쪽 코드가 Python `int`를 기대한다면 검증 뒤에 변환하거나, 작은 검증기처럼 더 엄격하게 검사한다.
{: .card-grid}

## API의 구조화 출력을 쓰면 검증이 필요 없을까

모델 제공자의 구조화 출력 기능은 응답이 스키마를 따르도록 생성 단계에서 제한한다. 문법 오류와 필드 누락은 크게 줄어든다. 그래도 애플리케이션 쪽 검증을 빼기는 어렵다. 공식 문서가 직접 예외를 적어 두었기 때문이다.

- Claude 구조화 출력 문서는 스키마를 따르지 않을 수 있는 경우로 거절(`stop_reason: "refusal"`)과 토큰 한도 도달(`stop_reason: "max_tokens"`)을 든다. 한도에 걸리면 더 큰 `max_tokens`로 다시 시도하라고 안내한다. 이 글의 잘림 단계와 같은 대응이다.
- 같은 문서는 `minimum`, `maximum` 같은 숫자 제약과 `minLength`, `maxLength` 같은 문자열 제약을 지원하지 않는 기능으로 적는다. 문서에 따르면 대부분의 SDK 도우미는 이런 제약을 API로 보내는 스키마에서 빼고, 응답을 받은 뒤 검사한다. 어느 쪽이든 이 글 스키마의 `duration_min` 범위와 `title` 길이는 생성 단계에서 강제되지 않으므로 받은 뒤의 검사가 필요하다.
- 같은 문서는 문자열 enum 값의 대소문자가 보장되지 않는다고도 적는다. `"high"` 대신 `"High"`가 올 수 있다면 열거형 비교 전에 처리 방침을 정해야 한다.
- OpenAI 구조화 출력 문서는 JSON 모드와 구조화 출력 모두 올바른 JSON을 만들지만 스키마 준수는 구조화 출력만 보장한다고 설명하고, 거절과 완료되지 않은 응답은 애플리케이션이 처리해야 한다고 적는다.

정리하면 제공자 기능은 추출과 파싱 단계의 실패를 줄여 주고, 잘림 판정과 범위 검사, 업무 규칙은 여전히 애플리케이션의 몫이다. 지원하는 스키마 키워드는 제공자와 시점마다 다르므로, 쓰기 전에 해당 문서의 제한 목록을 확인한다.

## 흔한 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| `json.loads`가 성공하면 끝으로 본다 | `NaN`과 중복 키가 예외 없이 들어오고, 필드와 범위는 전혀 검사하지 않는다 | `parse_constant`, `object_pairs_hook`으로 막고 스키마 검증을 이어서 한다 |
| `isinstance(x, int)`로 정수를 검사한다 | `True`도 통과한다 | `bool`을 먼저 걸러 낸다 |
| 잘린 JSON에 괄호를 붙여 닫는다 | 문법은 맞지만 마지막 값이 잘린 채 저장된다 | 잘림으로 분류하고 출력 한도를 늘려 다시 요청한다 |
| `JSONDecodeError` 위치로 잘림을 판단한다 | 닫히지 않은 문자열은 끝이 아니라 시작 위치를 가리킨다 | 종료 이유를 먼저 보고, 없으면 괄호와 따옴표가 닫혔는지 센다 |
| `format: date`만 믿는다 | 검증기 기본 설정에서는 형식을 검사하지 않을 수 있다 | 형식 검사를 켜거나 직접 파싱해 확인한다 |
| 모든 실패를 같은 횟수만큼 재시도한다 | 같은 오류를 반복하는 모델에 호출을 낭비하고, 사람에게 물을 문제를 모델이 덮어쓴다 | 단계별로 대응을 나누고 같은 오류가 반복되면 멈춘다 |
| 저장 같은 부작용을 재시도 루프 안에 둔다 | 재시도할 때마다 같은 일이 반복된다 | 검증을 통과한 뒤 한 번만 실행한다 |
{: .compare}

## 정리

- 모델 출력은 추출, 잘림, 파싱, 스키마, 업무 규칙 순서로 검사하고 처음 걸린 단계를 남긴다.
- 프로그램이 고치는 것은 코드 펜스와 앞뒤 문장처럼 의미를 바꾸지 않는 것뿐이다. 값은 모델에게 다시 시키거나 사용자에게 묻는다.
- `json.loads`의 기본 동작은 `NaN`과 중복 키를 통과시키고, Python에서는 `True`가 `int`다. 느슨한 검사는 이번 실행에서 다섯 가지 잘못된 응답을 모두 통과시켰다.
- 재시도는 오류 경로를 담은 피드백과 함께 보내고, 같은 오류가 반복되면 멈추며, 잘림은 출력 한도를 늘려 다시 보낸다.
- API의 구조화 출력을 써도 거절, 잘림, 지원하지 않는 제약 때문에 받은 쪽 검증은 남겨 둔다.
{: .summary}

## 참고

- [Python 문서: json — JSON encoder and decoder](https://docs.python.org/3/library/json.html)
- [RFC 8259: The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [JSON Schema Validation 2020-12: Vocabularies for Structural Validation of JSON](https://json-schema.org/draft/2020-12/json-schema-validation)
- [JSON Schema Core 2020-12](https://json-schema.org/draft/2020-12/json-schema-core)
- [jsonschema 문서: Schema Validation](https://python-jsonschema.readthedocs.io/en/stable/validate/)
- [Claude 문서: Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)
- [OpenAI 문서: Structured model outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
