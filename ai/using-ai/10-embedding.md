---
title: "임베딩과 코사인 유사도: 의미 검색 점수가 어긋나는 경우"
description: "텍스트를 벡터로 바꾸는 원리와 코사인 유사도를 Python으로 확인하고, 부정문·긴 문서·다른 모델을 넣었을 때 점수가 어떻게 어긋나는지 실행 결과로 살펴봅니다."
parent: AI
study_group: input-retrieval
nav_order: 8
permalink: /ai/using-ai/embedding/
last_modified_at: 2026-12-31
seo:
  type: BlogPosting
date: 2026-11-25
first_written: 2026-11-25
last_modified_date: 2026-12-31
tags: [AI, Embedding, RAG, Vector, Python]
---

# 임베딩과 코사인 유사도: 의미 검색 점수가 어긋나는 경우
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/3f5c486b-b4fc-44b8-9f0d-7c0c7f96885c/artifact/468a688d-f667-408a-84c8-0cef4fc84d3b" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 19분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

**임베딩은 텍스트를 의미가 비슷할수록 가까운 위치에 놓이는 숫자 배열(벡터)로 바꾼 것이다.**

검색창에 "사과 먹기"를 치면 "과일 섭취 방법"을 다루는 글도 찾아준다. 단어가 같지 않은데 의미가 가깝다고 판단한 것이다. 이처럼 **의미 기반 검색**의 핵심에는 임베딩이 있다.

이 글의 출력은 Apple 실리콘 Mac(macOS 27.2.1)에서 Python 3.13.18, sentence-transformers 6.3.0, torch 2.15.0으로 2026년 12월 15일에 실행한 결과다. 모델이나 버전이 다르면 점수도 조금씩 달라진다.

임베딩은 텍스트를 숫자 배열(벡터)로 바꾸는 과정이다. 모델이 학습하면서 의미가 비슷한 단어와 문장은 가까운 위치에, 다른 것은 먼 위치에 오도록 배운다. 위치가 가깝다는 말은 벡터 간 각도나 거리가 작다는 뜻이다.

## 벡터가 의미를 담는 방식

단어를 그냥 번호로 나타내면 1번(사과)과 2번(배)이 1번(사과)과 1000번(자동차)보다 의미상 가깝다는 사실을 표현할 수 없다. 번호는 순서만 있을 뿐 거리에 의미가 없다.

임베딩은 각 단어나 문장을 고차원 공간의 한 점으로 나타낸다. 예를 들어 768차원이라면 768개의 숫자로 이루어진 배열 하나가 단어 하나를 가리킨다.

```python
# 개념만 보여 주는 예시. 실제 값이 아님
사과  = [0.82, -0.14, 0.33, ...]  # 768개의 숫자
배    = [0.79, -0.11, 0.30, ...]  # 사과와 가까움
자동차 = [-0.41, 0.63, -0.22, ...]  # 사과와 멀리 있음
```

이 위치는 모델이 대량의 텍스트를 학습하면서 조정된 결과다. 직접 정한 값이 아니다.

## 유사도를 측정하는 방법

두 벡터가 얼마나 가까운지는 각도로 측정하는 경우가 많다. 같은 방향을 가리킬수록 의미가 비슷하다고 본다.

### 코사인 유사도

두 벡터 사이의 각도 코사인 값이다. 벡터의 길이는 보지 않고 방향만 비교한다.

- 같은 방향: 1.0
- 직각: 0.0
- 반대 방향: -1.0

`-1.0`은 벡터의 방향이 반대라는 뜻이지 **말뜻이 반대라는 뜻이 아니다.** 실제 문장에서 확인한 결과는 아래 [점수를 읽을 때 조심할 것](#점수를-읽을-때-조심할-것)에 있다.

```python
import numpy as np

def cosine_similarity(a: list[float], b: list[float]) -> float:
    a, b = np.array(a), np.array(b)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

# 간단한 2차원 예시
apple  = [0.9, 0.1]
pear   = [0.8, 0.2]
car    = [-0.3, 0.9]

print(cosine_similarity(apple, pear))  # 0.99 — 가깝다
print(cosine_similarity(apple, car))   # -0.21 — 멀다
```

### 내적 (Dot Product)

길이가 1로 정규화된 벡터끼리는 내적이 코사인 유사도와 같다. 나눗셈이 빠지므로 계산이 더 단순하다.

```python
def dot_product(a: list[float], b: list[float]) -> float:
    return float(np.dot(np.array(a), np.array(b)))
```

{: .note }
모델이 정규화된 벡터를 준다고 짐작하지 않는다. 아래에서 쓸 모델은 문장마다 길이가 `6.11`, `5.49`, `3.81`로 달랐다. 이대로 내적을 하면 길이가 긴 벡터가 유리해지므로 `normalize_embeddings=True`로 길이를 1로 맞춘다.

## 직접 임베딩 만들어 보기

외부 API 없이도 `sentence-transformers` 라이브러리로 임베딩을 만들 수 있다. 모델은 처음 실행할 때 자동으로 내려받는다(약 460MB).

```bash
pip install sentence-transformers==6.3.0 torch==2.15.0 numpy==2.5.5
```

```python
from sentence_transformers import SentenceTransformer
import numpy as np

model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")

sentences = [
    "사과를 먹었다.",
    "과일을 하나 먹었다.",
    "자동차를 수리했다.",
]

raw = model.encode(sentences)
print("모양:", raw.shape)
print("앞의 숫자 5개:", raw[0][:5].round(3))
print("벡터 길이:", np.linalg.norm(raw, axis=1).round(2))

embeddings = model.encode(sentences, normalize_embeddings=True)
query = embeddings[0]  # "사과를 먹었다."
for sentence, embedding in zip(sentences, embeddings):
    score = float(np.dot(query, embedding))  # 길이가 1이므로 내적 = 코사인 유사도
    print(f"{score:.4f}  {sentence}")
```

```text
모양: (3, 384)
앞의 숫자 5개: [ 0.4   -0.177  0.722  0.287  0.255]
벡터 길이: [6.11 5.49 3.81]
1.0000  사과를 먹었다.
0.7668  과일을 하나 먹었다.
0.2449  자동차를 수리했다.
```

문장이 길든 짧든 숫자 384개로 바뀐다. 숫자 하나하나에는 사람이 읽을 만한 뜻이 없고, 다른 벡터와 견줄 때만 쓸모가 있다. "사과"라는 단어가 없어도 과일을 먹었다는 문장이 자동차 문장보다 높은 점수를 받았다.

## 작은 검색기 만들기

문서 네 개를 벡터로 바꿔 두고 질문과 가까운 순서로 꺼내 보자. 질문도 문서와 같은 모델로 바꾼다.

검색기는 다음 순서로 움직인다.

1. **문서 임베딩** 문서 네 개를 `normalize_embeddings=True`로 벡터로 바꿔 둔다
2. **질문 임베딩** 질문도 문서와 같은 모델로 바꾼다
3. **점수 계산** `doc_vectors @ query`로 문서마다 내적을 한 번에 계산한다
4. **결과** `argsort()[::-1][:2]`로 점수가 높은 문서 두 개를 꺼낸다. 답이 없어도 1위는 나온다
{: .logic-flow data-title="작은 검색기가 문서를 고르는 흐름"}

```python
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")

docs = [
    "비밀번호를 잊으면 로그인 화면에서 재설정 메일을 받습니다.",
    "결제 후 7일 안에는 전액을 돌려받을 수 있습니다.",
    "앱 알림은 설정 화면에서 끌 수 있습니다.",
    "프로젝트는 무료 요금제에서 3개까지 만들 수 있습니다.",
]
doc_vectors = model.encode(docs, normalize_embeddings=True)

for question in ["환불은 언제까지 되나요?", "푸시가 너무 자주 와요", "고양이는 하루에 몇 시간 자나요?"]:
    query = model.encode(question, normalize_embeddings=True)
    scores = doc_vectors @ query  # 문서마다 내적을 한 번에 계산
    print(question)
    for i in scores.argsort()[::-1][:2]:
        print(f"  {scores[i]:.4f}  {docs[i]}")
```

```text
환불은 언제까지 되나요?
  0.6587  결제 후 7일 안에는 전액을 돌려받을 수 있습니다.
  0.3270  비밀번호를 잊으면 로그인 화면에서 재설정 메일을 받습니다.
푸시가 너무 자주 와요
  0.1062  비밀번호를 잊으면 로그인 화면에서 재설정 메일을 받습니다.
  0.0603  결제 후 7일 안에는 전액을 돌려받을 수 있습니다.
고양이는 하루에 몇 시간 자나요?
  0.1775  결제 후 7일 안에는 전액을 돌려받을 수 있습니다.
  0.0584  프로젝트는 무료 요금제에서 3개까지 만들 수 있습니다.
```

세 질문의 결과가 모두 다르다.

- **환불**: 문서에 "환불"이라는 단어가 없는데도 맞는 문서를 1위로 찾았다.
- **푸시**: 답이 있는 알림 문서가 위의 두 개에 들지 못했다. 이 모델은 "푸시"와 "앱 알림"을 가깝게 보지 않았다.
- **고양이**: 답이 없는 질문인데도 1위가 나온다. 검색은 가장 가까운 것을 고를 뿐 "없다"고 말하지 않는다.

점수가 낮으면 버리면 될 것 같지만, 답이 없는 고양이 질문의 1위(`0.1775`)가 푸시 질문의 1위(`0.1062`)보다 높다. 기준 점수를 정하려면 실제 질문을 모아 맞는 문서와 틀린 문서의 점수를 먼저 재 본다.

## 점수를 읽을 때 조심할 것

같은 모델로 문장 두 개씩을 비교했다.

```python
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")

pairs = [
    ("환불할 수 있습니다.", "돈을 돌려받을 수 있습니다."),
    ("How do I reset my password?", "비밀번호를 다시 설정하는 방법"),
    ("사과를 먹었다.", "친구에게 사과를 했다."),
    ("환불할 수 있습니다.", "환불할 수 없습니다."),
    ("결제 오류 E-4012", "결제 오류 E-4013"),
    ("강아지", "자동차"),
]

for a, b in pairs:
    va, vb = model.encode([a, b], normalize_embeddings=True)
    print(f"{float(va @ vb):.4f}  {a} / {b}")
```

```text
0.8880  환불할 수 있습니다. / 돈을 돌려받을 수 있습니다.
0.8149  How do I reset my password? / 비밀번호를 다시 설정하는 방법
0.2857  사과를 먹었다. / 친구에게 사과를 했다.
0.5615  환불할 수 있습니다. / 환불할 수 없습니다.
0.9876  결제 오류 E-4012 / 결제 오류 E-4013
0.4317  강아지 / 자동차
```

앞의 세 줄은 기대한 대로다. 표현이 달라도, 언어가 달라도 뜻이 같으면 높고, 먹는 사과와 미안하다는 사과는 구분했다.

뒤의 세 줄은 조심할 곳이다.

- **반대말도 가깝다.** "있습니다"와 "없습니다"는 답을 뒤집지만 둘 다 환불 이야기라서 `0.5615`가 나왔다.
- **번호는 거의 구분하지 못한다.** 오류 코드가 다른데도 `0.9876`이다.
- **점수에 절대 기준이 없다.** 강아지와 자동차가 `0.4317`이다. 앞의 푸시 질문에서는 맞는 답도 이보다 훨씬 낮았다. 점수는 같은 질문 안에서 순서를 매길 때 쓰고, 맞을 확률로 읽지 않는다.

{% include viz/bars.html title="문장 쌍의 유사도 점수" data="환불 / 돈을 돌려받음:0.8880|password / 비밀번호 재설정:0.8149|먹는 사과 / 미안하다는 사과:0.2857|있습니다 / 없습니다:0.5615|E-4012 / E-4013:0.9876|강아지 / 자동차:0.4317" note="paraphrase-multilingual-MiniLM-L12-v2, 정규화한 벡터의 내적" %}

## 임베딩 모델의 종류

| 구분 | 예시 | 특징 |
| --- | --- | --- |
| 로컬 (오픈소스) | `paraphrase-multilingual-MiniLM-L12-v2`, `bge-m3` | 무료, 오프라인 가능, 성능은 모델에 따라 다름 |
| API 호출 | OpenAI `text-embedding-3-small`, Cohere, Voyage | 편리하지만 비용 발생, 외부 의존 |
| 온디바이스 | Apple Core ML 변환 모델 | iOS·macOS에서 프라이버시 보호 |

한국어 텍스트를 다룬다면 다국어 모델이나 한국어 특화 모델을 사용한다. 모든 임베딩 모델이 한국어를 잘 처리하지는 않는다.

## 임베딩의 차원과 성능

차원이 높을수록 표현력은 늘지만 저장 공간과 계산 비용도 커진다.

| 모델 | 차원 | 비고 |
| --- | --- | --- |
| `paraphrase-multilingual-MiniLM-L12-v2` | 384 | 이 글에서 쓴 모델 |
| `bge-m3` | 1024 | 로컬에서 실행 |
| `text-embedding-3-large` (OpenAI) | 3072 | API 호출, 비용 발생 |

숫자 하나를 4바이트(`float32`)로 저장하면 384차원 벡터는 1,536바이트다. 문서 조각이 100만 개면 벡터만 약 1.5GB이고, 3072차원이면 약 12.3GB가 된다. 차원이 큰 모델로 바꾸기 전에 내 질문으로 검색이 실제로 나아지는지 먼저 비교한다.

## RAG에서 임베딩이 하는 일

RAG(Retrieval-Augmented Generation)는 질문과 의미적으로 가까운 문서를 검색해 모델에 넣어 주는 구조다. 임베딩은 이 검색 단계를 담당한다.

```text
[문서 준비 단계]
문서 → 임베딩 모델 → 벡터 → 벡터 DB에 저장

[질문 처리 단계]
질문 → 임베딩 모델 → 벡터 → 벡터 DB에서 가까운 문서 검색 → LLM에 전달
```

1. **문서 저장** 문서를 임베딩 모델로 벡터로 바꿔 벡터 DB에 저장한다
2. **질문 임베딩** 질문을 같은 모델로 벡터로 바꾼다
3. **검색** 벡터 DB에서 가까운 문서를 찾는다
4. **LLM에 전달** 찾은 문서를 모델에 넣어 준다
{: .flow}

문서를 저장할 때와 질문을 처리할 때는 **같은 모델**을 쓴다. 모델마다 벡터 공간의 기준이 다르기 때문이다. 문제는 섞어 써도 오류가 나지 않을 수 있다는 점이다. 문서는 그대로 두고 질문만 차원이 같은 다른 모델(`all-MiniLM-L6-v2`)로 바꿔 보았다.

```text
같은 모델 384차원  0.6587  결제 후 7일 안에는 전액을 돌려받을 수 있습니다.
다른 모델 384차원  0.0745  프로젝트는 무료 요금제에서 3개까지 만들 수 있습니다.
```

계산은 멀쩡히 끝났는데 환불 질문에 요금제 문서가 나왔다. 저장한 벡터 옆에 모델 이름을 함께 적어 두고, 모델을 바꾸면 모든 문서의 벡터를 다시 만든다.

### 긴 문서는 뒤가 잘린다

모델이 한 번에 읽는 길이에는 한도가 있다. 이 모델은 128토큰이다. 비밀번호 안내를 162토큰만큼 쓰고, 그 뒤에 "환불은 결제 후 7일 안에만 됩니다."를 붙여 보았다.

```text
모델이 읽는 최대 토큰: 128
앞부분 토큰: 162 / 전체 토큰: 172
환불 문장을 붙이기 전후의 벡터가 같은가: True
전체 문서 점수: 0.0005
환불 문장만 따로 넣은 점수: 0.6661
```

환불 문장을 붙이기 전과 후의 벡터가 같다. 모델이 그 문장을 읽지 않았다는 뜻이다. `encode`는 오류를 내지 않았고, 이 문서는 환불 질문으로 찾을 수 없게 됐다. 그래서 긴 문서는 한도보다 짧은 조각으로 나눈 뒤 조각마다 벡터를 만든다. 쓰는 모델의 한도는 `model.max_seq_length`로 확인한다. 조각을 나누는 방법은 [RAG]({{ '/ai/using-ai/rag/' | relative_url }})에서 다룬다.

두 실험의 코드는 아래 실습 소스의 `pitfalls.py`에 있다.

## 임베딩이 만능이 아닌 경우

의미 유사도는 항상 올바른 기준이 아닐 수 있다.

- **정확한 용어가 중요한 경우**: 앞에서 본 오류 코드처럼 글자 하나가 다른 이름을 찾을 때는 키워드 검색이 더 정확하다.
- **수치나 날짜 조건**: "2026년 이후 문서"를 의미 유사도로 걸러내기 어렵다. 메타데이터 필터가 필요하다.
- **도메인 편향**: 범용 모델은 특정 전문 분야의 용어를 충분히 구분하지 못할 수 있다.

의미 검색과 키워드 검색을 함께 쓰는 하이브리드 방식이 실무에서 자주 등장하는 이유다.

## 주요 API

| API | 역할 |
| --- | --- |
| `SentenceTransformer(model_name)` | `sentence_transformers`. 임베딩 모델을 불러온다. 처음 실행 때 내려받는다 |
| `model.encode(sentences, normalize_embeddings=)` | 문장 목록을 벡터 배열로 바꾼다 |
| `model.max_seq_length` | 모델이 한 번에 읽는 최대 토큰 수. 넘는 부분은 잘린다 |
| `np.dot(a, b)` | 내적. 정규화된 벡터끼리는 코사인 유사도와 같다 |
| `np.linalg.norm(a)` | 벡터 길이. 코사인 유사도의 분모 |

## 실습 소스

본문의 예제 코드를 파일로 받을 수 있다. 내려받은 파일을 한 폴더에 두고 본문 순서대로 실행한다.

패키지는 `pip install -r requirements.txt`로 설치한다.

- [requirements.txt]({{ '/assets/examples/ai/embedding/requirements.txt' | relative_url }})
- [embed.py]({{ '/assets/examples/ai/embedding/embed.py' | relative_url }})
- [similarity.py]({{ '/assets/examples/ai/embedding/similarity.py' | relative_url }})
- [search.py]({{ '/assets/examples/ai/embedding/search.py' | relative_url }})
- [pairs.py]({{ '/assets/examples/ai/embedding/pairs.py' | relative_url }})
- [pitfalls.py]({{ '/assets/examples/ai/embedding/pitfalls.py' | relative_url }})

**추가 준비가 필요한 파일** (Hugging Face 임베딩 모델 다운로드): `embed.py`, `search.py`, `pairs.py`, `pitfalls.py`

## 정리

임베딩은 텍스트를 의미를 담은 벡터로 바꾼다. 코사인 유사도나 내적으로 가까운 벡터를 찾으면 단어가 달라도 의미가 비슷한 문서를 고를 수 있다.

- 점수는 순서를 매기는 값이다. 반대말이나 다른 번호도 높게 나올 수 있고, 답이 없어도 1위는 나온다.
- 문서와 질문에 같은 모델을 쓴다. 섞어도 오류가 나지 않아 알아채기 어렵다.
- 모델의 최대 길이를 넘은 글은 조용히 잘린다. 나눈 뒤 벡터로 만든다.
{: .summary}

검색한 결과를 어떻게 저장하고 빠르게 조회하는지는 [벡터 DB]({{ "/ai/using-ai/vector-db/" | relative_url }})에서 이어서 살펴본다.

## 참고

- [Sentence Transformers 공식 문서](https://www.sbert.net/)
- [Hugging Face: paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2)
- [OpenAI Embeddings Guide](https://platform.openai.com/docs/guides/embeddings)
