---
title: AI
description: "LLM 기초와 프롬프트 설계부터 임베딩·RAG, 에이전트, 평가까지 이어지는 AI 글 묶음입니다. 대부분 유료 API 없이 작은 모델을 Python으로 실행해 결과를 확인합니다."
nav_order: 2
has_children: true
has_toc: false
permalink: /ai/
adsense_exclude: true
redirect_from:
  - /ai/using-ai/
last_modified_at: 2026-12-20
last_modified_date: 2026-12-20
study_groups:
  - id: foundations
    title: "모델과 토큰 이해하기"
    description: "모델이 입력을 처리하는 원리부터 학습과 추론 실습으로 이어진다."
  - id: input-retrieval
    title: "입력 설계와 검색"
    description: "프롬프트와 컨텍스트를 설계한 뒤 임베딩, 벡터 검색, RAG를 연결한다."
  - id: agent-runtime
    title: "에이전트 실행 구조"
    description: "반복, 그래프와 의존성의 원리를 읽고 LangChain·LangGraph 예제로 구현한다."
  - id: verification
    title: "검증과 협업"
    description: "실행을 재현하고 평가한 뒤 도구 연결과 여러 작업자의 협업으로 확장한다."
---

# AI

AI 기능을 만들다 보면 세 가지 질문을 만난다. 모델은 왜 이런 답을 냈을까? 모델에게 무엇을 보여 줘야 할까? 여러 단계를 맡겼을 때 실패는 어떻게 잡을까? 이 묶음은 그 순서대로 이어진다.

예제는 대부분 Python이고, 유료 API 없이 노트북에서 돌아가는 작은 모델이나 가짜 모델을 쓴다. 그래서 같은 입력을 여러 번 넣고 결과가 어디서 달라지는지 직접 볼 수 있다. Apple 실리콘에서 배열과 학습을 다루는 [MLX 연재](/ai/mlx/)와 iPhone 안의 모델을 쓰는 [Foundation Models](/ios/foundation-models/)는 iOS 묶음에 있다.

## 만들려는 것에서 고르기

| 하려는 일 | 읽는 순서 |
| --- | --- |
| LLM이 처음이다 | [LLM 기초](/ai/using-ai/llm-basics/) → [BPE 토크나이저](/ai/using-ai/bpe/) → [프롬프트 엔지니어링](/ai/using-ai/prompt-engineering/) |
| 우리 문서로 답하게 하고 싶다 | [임베딩](/ai/using-ai/embedding/) → [벡터 DB](/ai/using-ai/vector-db/) → [RAG](/ai/using-ai/rag/) |
| 도구를 쓰는 에이전트를 만든다 | [루프](/ai/using-ai/loop-engineering/) → [그래프](/ai/using-ai/graph-engineering/) → [하네스](/ai/using-ai/harness-engineering/) |
| 답이 같은 말을 되풀이하거나 엉뚱하다 | [LLM 기초](/ai/using-ai/llm-basics/) → [샘플링 파라미터](/ai/using-ai/sampling-parameters/) |
| 모델 답을 프로그램이 읽어야 한다 | [프롬프트 엔지니어링](/ai/using-ai/prompt-engineering/) → [구조화 출력 검증과 재시도](/ai/using-ai/structured-output/) |
| 에이전트를 다른 시스템과 잇는다 | 도구를 붙일 때는 [MCP](/ai/using-ai/mcp/), 다른 에이전트를 부를 때는 [A2A](/ai/using-ai/a2a/) |

프롬프트를 고쳤는데 정말 나아졌는지 모르겠다면 [AI 평가와 개선](/ai/using-ai/evaluation/)을 먼저 읽어도 된다. 어떤 기능이든 좋아졌는지 재는 방법이 있어야 다음 수정을 정할 수 있다.

{% include series-list.html heading="학습 경로" %}
