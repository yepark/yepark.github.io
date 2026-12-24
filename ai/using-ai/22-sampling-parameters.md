---
title: "top-k, top-p, min-p, 반복 페널티: LLM 샘플링 파라미터를 직접 구현해 비교하기"
description: "다음 토큰을 고르기 전에 확률 분포를 자르고 깎는 top-k, top-p(nucleus), min-p, 반복·빈도·존재 페널티를 표준 라이브러리 Python으로 구현하고, 확신하는 분포와 고른 분포, 높은 온도, 반복 루프, JSON 따옴표에서 각각 어떻게 다르게 동작하는지 실행 결과로 비교합니다."
parent: AI
study_group: foundations
nav_order: 23
permalink: /ai/using-ai/sampling-parameters/
date: 2026-12-20
first_written: 2026-12-20
last_modified_at: 2026-12-20
last_modified_date: 2026-12-20
seo:
  type: BlogPosting
tags: [AI, LLM, Sampling, top-p, Python]
---

# top-k, top-p, min-p, 반복 페널티: LLM 샘플링 파라미터를 직접 구현해 비교하기
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/d67bd50f-4801-492a-92f1-0702bef9ea1b/artifact/1e58fba6-37e8-45ba-81b0-f82e3f2b55ec" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 25분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

LLM API나 로컬 모델 실행기를 열면 `temperature` 옆에 `top_k`, `top_p`, `min_p`, `repetition_penalty`, `frequency_penalty`, `presence_penalty` 같은 값이 줄지어 있다. 기본값을 그대로 두기도 하고, 인터넷에서 본 조합을 옮겨 쓰기도 한다. 그런데 이 값들이 각각 무엇을 자르는지 모르면, 답이 이상할 때 어느 값을 건드려야 할지 알 수 없다.

[LLM 기초](/ai/using-ai/llm-basics/)에서 모델은 다음 토큰의 점수(logit)를 내고, 온도로 분포를 뾰족하게 또는 평평하게 만든 뒤 하나를 뽑는다는 것을 봤다. 이 글은 그 사이에 끼어드는 나머지 파라미터를 다룬다. 다섯 가지를 표준 라이브러리 Python으로 직접 구현하고, 같은 설정이 분포 모양에 따라 얼마나 다르게 동작하는지 실행 결과로 비교한다.

## 다음 토큰을 고르기까지

모델이 낸 점수는 바로 뽑히지 않는다. 몇 단계를 거치며 고쳐지고 잘린 뒤, 남은 후보에서 하나가 뽑힌다. Hugging Face `transformers`의 `generate()`는 샘플링할 때 다음 순서로 적용한다.

```mermaid
flowchart LR
    A[모델의 점수<br/>logits] --> B[반복 페널티<br/>이미 나온 토큰 감점]
    B --> C[온도<br/>점수를 T로 나눔]
    C --> D[top-k<br/>상위 k개만]
    D --> E[top-p<br/>누적 확률 p까지]
    E --> F[min-p<br/>1등 확률 × m 이상만]
    F --> G[softmax 후<br/>무작위로 하나 뽑기]
```

| 단계 | 하는 일 | 끄는 값 |
| --- | --- | --- |
| 반복 페널티 | 앞에 나온 토큰의 점수를 깎는다 | `1.0`(곱셈형), `0`(덧셈형) |
| 온도 | 점수를 T로 나눠 분포의 날카로움을 바꾼다. 순위는 그대로다 | `1.0` |
| top-k | 점수 상위 k개 말고는 버린다 | 설정하지 않음 |
| top-p | 확률이 큰 것부터 더해 p에 닿을 때까지만 남긴다 | `1.0` |
| min-p | 1등 확률에 m을 곱한 값보다 작은 후보를 버린다 | `0` |
{: .compare}

순서는 구현마다 다를 수 있다. 같은 값을 넣어도 실행기마다 결과가 다르다면 적용 순서부터 확인한다. Hugging Face 코드에는 min-p를 온도 다음에 적용한다는 주석이 따로 붙어 있다. 순서가 결과를 바꾸기 때문이다.

## 예제를 실행한다

[sampling 전체 소스 다운로드](/assets/examples/ai/sampling.zip)를 풀고 실행한다. Python 3.13.18에서 확인했고 표준 라이브러리만 쓴다.

```bash
python3 demo.py
python3 -m unittest -v
```

| 파일 | 내용 |
| --- | --- |
| `sampling.py` | softmax, 반복·빈도·존재 페널티, 온도, top-k, top-p, min-p, 적용 순서, 뽑기 |
| `demo.py` | 가짜 분포 네 가지에 적용해 결과를 출력한다 |
| `test_sampling.py` | 각 함수의 규칙을 확인하는 테스트 11개 |
{: .compare}

진짜 모델 대신 손으로 정한 점수표를 쓴다. 결과가 어떤 규칙 때문에 나왔는지 따라가기 쉽게 하려는 것이다. 점수는 `{토큰: 점수}` 딕셔너리이고, 버린 후보는 점수를 `-inf`로 바꿔 softmax에서 확률 0이 되게 한다.

## 세 가지 자르기

### top-k: 개수로 자른다

```python
def top_k(logits, k):
    ranked = sorted((v, t) for t, v in logits.items() if v != NEG_INF)[::-1]
    keep = {t for _, t in ranked[:k]}
    return {t: (v if t in keep else NEG_INF) for t, v in logits.items()}
```

가장 단순하다. 분포가 어떻게 생겼든 상위 k개를 남긴다.

### top-p: 누적 확률로 자른다

```python
def top_p(logits, p):
    probs = softmax(logits)
    ranked = sorted(((pr, t) for t, pr in probs.items() if pr > 0), reverse=True)
    keep, total = set(), 0.0
    for pr, t in ranked:
        keep.add(t)
        total += pr
        if total >= p:
            break
    return {t: (v if t in keep else NEG_INF) for t, v in logits.items()}
```

nucleus sampling이라고도 한다. Holtzman 등의 2019년 논문 "The Curious Case of Neural Text Degeneration"이 제안했다. 확률이 큰 후보부터 더해 가다가 합이 p에 닿는 순간 멈춘다. 경계를 넘긴 그 후보까지 포함하므로, p를 아주 작게 잡아도 최소 1개는 남는다. 분포가 뾰족하면 몇 개만, 평평하면 많이 남는다.

### min-p: 1등과 비교해 자른다

```python
def min_p(logits, m):
    probs = softmax(logits)
    threshold = m * max(probs.values())
    return {t: (v if probs[t] >= threshold else NEG_INF) for t, v in logits.items()}
```

1등 확률에 m을 곱한 값이 문턱이다. 1등이 0.9면 `min_p=0.1`의 문턱은 0.09이고, 1등이 0.2면 0.02다. Hugging Face 문서는 0.01에서 0.2 사이가 흔히 쓰는 값이고, top-p를 0.99에서 0.8로 둔 것과 비슷하게 걸러진다고 설명한다. 이 방식은 2024년 논문 "Turning Up the Heat: Min-p Sampling for Creative and Coherent LLM Outputs"에서 정리됐다.

## 같은 설정, 다른 분포

`demo.py`의 첫 부분은 두 문맥에 같은 세 설정을 적용한다. 하나는 정답이 사실상 하나인 문맥이고, 하나는 여러 답이 다 괜찮은 문맥이다.

```text
1) 같은 설정, 다른 분포
 '대한민국의 수도는'
  원래 분포          6개 | 서울 0.96, 세종 0.03, 부산 0.01, 평양 0.00, 도쿄 0.00, 인천 0.00
  top-k=3        3개 | 서울 0.96, 세종 0.03, 부산 0.01
  top-p=0.9      1개 | 서울 1.00
  min-p=0.1      1개 | 서울 1.00
 '오늘 저녁 메뉴는'
  원래 분포          6개 | 김치찌개 0.21, 파스타 0.19, 초밥 0.17, 치킨 0.16, 떡볶이 0.15, 샐러드 0.13
  top-k=3        3개 | 김치찌개 0.37, 파스타 0.33, 초밥 0.30
  top-p=0.9      6개 | 김치찌개 0.21, 파스타 0.19, 초밥 0.17, 치킨 0.16, 떡볶이 0.15, 샐러드 0.13
  min-p=0.1      6개 | 김치찌개 0.21, 파스타 0.19, 초밥 0.17, 치킨 0.16, 떡볶이 0.15, 샐러드 0.13
```

top-k=3은 두 문맥 모두 3개를 남긴다. 수도를 묻는 문맥에서는 확률이 낮은 "부산"까지 후보로 남기고, 저녁 메뉴 문맥에서는 충분히 그럴듯한 "치킨", "떡볶이", "샐러드"를 버린다. 확신이 클 때는 너무 많이, 작을 때는 너무 적게 남기는 것이다.

top-p와 min-p는 분포를 보고 남길 개수를 정한다. 확신하는 문맥에서는 1개, 고른 문맥에서는 6개 모두다. 그래서 다양성은 top-p나 min-p로 조절하고, top-k는 "어떤 경우에도 이 개수보다 많이는 보지 않는다"는 넉넉한 상한으로만 두는 편이 낫다.

## 온도를 올렸을 때 top-p와 min-p의 차이

다양한 답을 얻으려고 온도를 올리면 분포가 평평해지고, 확률이 낮던 후보들의 몫이 커진다. 같은 수도 문맥에 온도 1.5를 먼저 적용한 결과다.

```text
2) 온도 1.5 + 자르기 ('대한민국의 수도는')
  온도 1.5         6개 | 서울 0.83, 세종 0.08, 부산 0.03, 평양 0.02, 도쿄 0.02, 인천 0.02
  + top-p=0.9    2개 | 서울 0.91, 세종 0.09
  + min-p=0.1    1개 | 서울 1.00
```

온도를 올리자 "서울"의 확률이 0.96에서 0.83으로 내려갔다. top-p=0.9는 0.9를 채우려고 "세종"까지 남긴다. min-p=0.1은 문턱이 0.083인데 "세종"이 0.08이라 이번에는 걸러진다. 이 예에서는 min-p가 온도를 올려도 1등이 뚜렷한 문맥을 더 잘 지켰다. min-p 논문이 높은 온도에서 min-p를 권하는 이유가 이것이다. 다만 0.08과 0.083처럼 문턱 근처에서 갈린 결과라서, 값을 조금만 바꿔도 결과가 달라질 수 있다.

순서도 중요하다. min-p를 온도보다 먼저 적용하면 온도를 올리기 전의 분포로 문턱을 정하게 된다. `test_order_temperature_before_min_p`는 `process()`가 온도를 먼저 적용한 분포로 min-p를 계산하는지 확인한다.

## 반복을 막는 세 가지 페널티

작은 모델이나 탐욕 선택(greedy, 항상 1등을 고름)에서는 같은 구절을 계속 도는 일이 흔하다. `demo.py`의 세 번째 부분은 마지막 토큰만 보고 다음 점수를 정하는 가짜 모델을 쓴다. "정말" 다음에는 "좋아요"가, "좋아요" 다음에는 "정말"이 1등이다.

```text
3) 반복 루프 (가짜 바이그램 모델, 최대 12토큰)
  탐욕                이 카페 정말 좋아요 정말 좋아요 정말 좋아요 정말 좋아요 정말 좋아요
  탐욕+반복 1.3       이 카페 정말 좋아요 그리고 커피가 맛있어요 .
  탐욕+빈도 0.5       이 카페 정말 좋아요 그리고 커피가 맛있어요 .
  탐욕+존재 1.0       이 카페 정말 좋아요 그리고 커피가 맛있어요 .
  top-p 0.9, seed 1  그 카페 커피가 맛있어요 .
  top-p 0.9, seed 2  이 카페 자리가 넓어요 .
  top-p 0.9, seed 3  그 카페 정말 좋아요 정말 맛있어요 .
```

세 페널티 모두 루프를 끊었다. 식은 서로 다르다.

| 페널티 | 식 | 몇 번 나왔는지 | 출처 |
| --- | --- | --- | --- |
| 반복(`repetition_penalty`) | 점수가 양수면 `÷ r`, 음수면 `× r` | 보지 않는다. 한 번이라도 나왔으면 같은 감점 | CTRL 논문, Hugging Face 구현 |
| 빈도(`frequency_penalty`) | `점수 − 횟수 × f` | 많이 나올수록 더 깎는다 | OpenAI 문서 |
| 존재(`presence_penalty`) | `점수 − (나왔으면 1) × p` | 보지 않는다 | OpenAI 문서 |
{: .compare}

반복 페널티에서 양수와 음수를 다르게 다루는 이유는 방향을 맞추려는 것이다. 양수 점수를 나누면 0 쪽으로 작아지고, 음수 점수를 곱하면 더 작은 음수가 된다. 어느 쪽이든 확률이 내려간다. Hugging Face 문서는 CTRL 논문이 1.2 근처를 권했다고 적는다. OpenAI 문서는 반복을 조금 줄이려면 빈도·존재 페널티를 0.1에서 1 사이로, 강하게 막으려면 2까지 올릴 수 있지만 품질이 눈에 띄게 떨어질 수 있다고 설명한다.

샘플링만으로도 루프에서 벗어날 수 있다. top-p로 뽑은 세 번은 모두 문장이 끝났다. 하지만 seed 3처럼 "정말"이 두 번 나오기도 한다. 샘플링은 반복을 확률적으로 줄일 뿐 막지는 않는다.

{: .note }
OpenAI 문서는 빈도·존재 페널티가 "지금까지 뽑힌 토큰"에 적용된다고 설명한다. Hugging Face의 `repetition_penalty`는 기본으로 프롬프트의 토큰까지 포함하고, `prompt_ignore_length`로 앞부분을 뺄 수 있다. 같은 이름의 파라미터라도 무엇을 "이미 나온 것"으로 세는지가 다르다.

## 반복 페널티가 필요한 반복까지 깎는다

반복이 꼭 필요한 출력도 있다. JSON의 따옴표와 쉼표, 코드의 괄호와 들여쓰기, 표의 구분자가 그렇다. `demo.py`의 마지막 부분은 `{"name": "yep", "role` 다음에 닫는 따옴표가 올 확률을 본다. 따옴표는 이미 다섯 번 나왔다.

```text
4) JSON 키를 닫는 따옴표: {"name": "yep", "role" 다음 토큰
  반복 페널티 1.0  P(") = 0.91
  반복 페널티 1.3  P(") = 0.81
  반복 페널티 2.0  P(") = 0.63
  빈도 페널티 0.0  P(") = 0.91  (따옴표가 앞에 5번 나옴)
  빈도 페널티 0.5  P(") = 0.53  (따옴표가 앞에 5번 나옴)
```

반복 페널티 1.3만 넣어도 따옴표 확률이 0.91에서 0.81로 떨어진다. 빈도 페널티는 횟수에 비례하므로 0.5만 줘도 0.53까지 떨어진다. 긴 JSON일수록 따옴표가 많이 나오니 뒤로 갈수록 더 크게 깎인다. 형식이 깨진 JSON이 나오는 원인이 프롬프트가 아니라 페널티일 수도 있다. 구조화 출력을 받을 때는 반복 페널티를 끄고, [구조화 출력 검증과 재시도](/ai/using-ai/structured-output/)에서처럼 결과를 검사하는 편이 낫다.

## 무엇을 언제 쓸까

| 하려는 일 | 출발점 |
| --- | --- |
| 정답이 하나인 추출, 분류, JSON | 온도를 낮게(0 근처) 두고 페널티는 끈다 |
| 대화, 요약 | 실행기 기본값에서 시작하고, top-p나 min-p 중 하나만 조절한다 |
| 아이디어, 글쓰기처럼 다양한 답 | 온도를 올리고 min-p로 엉뚱한 후보를 막는다 |
| 작은 모델이 같은 말을 되풀이한다 | 반복 페널티를 1.1에서 1.2 정도로 조금씩 올린다. 코드나 JSON 출력이면 쓰지 않는다 |
{: .compare}

이 표는 출발점일 뿐이다. 값을 바꿨다면 같은 입력 여러 개로 전후를 비교해야 나아졌는지 알 수 있다. 비교하는 방법은 [AI 평가와 개선](/ai/using-ai/evaluation/)에서 다뤘다. 온도를 0으로 둬도 서버 쪽 배치 처리나 부동소수점 계산 순서 때문에 결과가 매번 같지 않을 수 있으니, 완전히 같은 답이 필요하면 결과를 저장해 두고 재사용한다.

## 흔한 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| top-k만으로 다양성을 조절한다 | 확신할 때는 너무 많이, 애매할 때는 너무 적게 남긴다 | top-p나 min-p로 조절하고 top-k는 상한으로만 둔다 |
| top-p와 min-p, top-k를 한꺼번에 빡빡하게 건다 | 앞 단계가 이미 자른 분포를 다음 단계가 또 잘라 후보가 1개만 남는다 | 하나를 주로 쓰고 나머지는 느슨하게 둔다 |
| 온도를 올리고 자르기를 끈다 | 확률 0.02짜리 엉뚱한 토큰이 가끔 뽑힌다 | 높은 온도에는 min-p나 top-p를 함께 둔다 |
| JSON·코드 생성에 반복 페널티를 켠다 | 따옴표, 괄호처럼 꼭 반복되는 토큰이 깎여 형식이 깨진다 | 구조화 출력에서는 페널티를 끈다 |
| 실행기마다 같은 값을 그대로 옮긴다 | 적용 순서와 "이미 나온 토큰"의 범위가 달라 결과가 다르다 | 문서에서 순서와 범위를 확인한다 |
| 탐욕 선택에 온도를 바꾼다 | 온도는 순위를 바꾸지 않아 1등은 그대로다 | 탐욕 선택이면 페널티나 샘플링으로 바꾼다 |
{: .compare}

마지막 줄은 `test_greedy_ignores_temperature`가 확인한다. 온도는 점수를 같은 값으로 나눌 뿐이라 순서가 바뀌지 않는다.

## 정리

- 모델의 점수는 반복 페널티, 온도, top-k, top-p, min-p를 거쳐 잘린 뒤 뽑힌다. Hugging Face는 이 순서로 적용하고, 순서가 바뀌면 결과도 바뀐다.
- top-k는 개수로, top-p는 누적 확률로, min-p는 1등 대비 비율로 자른다. top-p와 min-p는 분포 모양에 맞춰 남길 개수가 달라진다.
- 높은 온도에서는 min-p가 1등이 뚜렷한 문맥을 지키는 데 유리할 수 있다.
- 반복 페널티는 한 번 나온 토큰을 똑같이, 빈도 페널티는 나온 횟수만큼, 존재 페널티는 한 번만 깎는다. 따옴표·괄호처럼 필요한 반복도 깎이므로 구조화 출력에서는 끈다.
{: .summary}

## 참고

- [Holtzman et al., The Curious Case of Neural Text Degeneration (arXiv:1904.09751)](https://arxiv.org/abs/1904.09751)
- [Nguyen et al., Turning Up the Heat: Min-p Sampling for Creative and Coherent LLM Outputs (arXiv:2407.01082)](https://arxiv.org/abs/2407.01082)
- [Keskar et al., CTRL: A Conditional Transformer Language Model for Controllable Generation (arXiv:1909.05858)](https://arxiv.org/abs/1909.05858)
- [Hugging Face transformers: generation/logits_process.py](https://github.com/huggingface/transformers/blob/main/src/transformers/generation/logits_process.py)
- [Hugging Face transformers: generation/utils.py](https://github.com/huggingface/transformers/blob/main/src/transformers/generation/utils.py)
- [OpenAI: Advanced usage, frequency and presence penalties](https://developers.openai.com/api/docs/guides/advanced-usage)
