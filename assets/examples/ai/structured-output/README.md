# LLM 구조화 출력 검증과 재시도

Python 3.13.18에서 2026-12-17 실행했다. `structured.py`는 표준 라이브러리만 쓴다.
`compare_jsonschema.py`는 jsonschema 4.26.0이 필요하다.

```bash
python3 structured.py
python3 -m pip install -r requirements.txt
python3 compare_jsonschema.py
```

모델 API를 부르지 않는다. 실패 유형별로 미리 적어 둔 응답을 검증기와 재시도 루프에 넣는다.
`ScriptedModel`은 글자 수를 토큰 수 대신 써서 `max_tokens` 잘림을 흉내 낸다.
응답은 사람이 만든 것이라 실제 모델의 실패 빈도를 나타내지 않는다.
작은 검증기는 이 예제 스키마에 필요한 키워드만 구현했다. 제품에서는 검증된 JSON Schema 라이브러리를 쓴다.
