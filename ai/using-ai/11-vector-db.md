---
title: "벡터 DB와 HNSW: ChromaDB로 거리 방식, 필터, 검색 속도 재 보기"
description: "벡터를 저장하고 빠르게 검색하는 원리를 설명합니다. ChromaDB로 거리 방식과 메타데이터 필터를 실행해 보고, 전부 비교와 HNSW의 속도와 재현율을 벡터 5만 개까지 재 봅니다."
parent: AI
study_group: input-retrieval
nav_order: 9
permalink: /ai/using-ai/vector-db/
last_modified_at: 2026-12-31
seo:
  type: BlogPosting
date: 2026-11-25
first_written: 2026-11-25
last_modified_date: 2026-12-31
tags: [AI, Vector-DB, RAG, ChromaDB, Python]
---

# 벡터 DB와 HNSW: ChromaDB로 거리 방식, 필터, 검색 속도 재 보기
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/3f5c486b-b4fc-44b8-9f0d-7c0c7f96885c/artifact/cc3251cd-3f08-480b-8df4-a534cc76fa84" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 12분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

**벡터 DB는 임베딩 벡터를 저장해 두고, 질문 벡터와 가까운 벡터를 빠르게 찾아 주는 데 특화된 저장소다.**

[임베딩]({{ "/ai/using-ai/embedding/" | relative_url }})으로 문서를 벡터로 바꿀 수 있다면, 그 벡터를 어디에 어떻게 저장하고 빠르게 꺼낼까? 문서가 수백만 개가 되면 모든 벡터와 질문 벡터를 하나씩 비교하는 방식으로는 버티기 어렵다. 벡터 DB는 이 검색 문제를 해결하기 위해 만들어진 저장소다.

이 글의 출력은 Apple 실리콘 Mac(macOS 27.2.1)에서 Python 3.13.18, chromadb 1.5.9, sentence-transformers 6.3.0으로 2026년 12월 15일에 실행한 결과다.

## 일반 DB와 무엇이 다른가

일반 관계형 DB는 "나이가 30 이상인 사용자"처럼 조건이 정확히 일치하는 행을 찾는다. 텍스트 검색도 단어가 포함돼 있는지를 확인한다.

벡터 DB는 "이 벡터와 가장 가까운 k개의 벡터를 찾아 줘"라는 질문에 답한다. 조건이 정확한 일치가 아니라 거리나 각도다.

| 구분 | 질문 형태 | 적합한 사례 |
| --- | --- | --- |
| 관계형 DB | `WHERE category = 'ios'` | 조건이 명확한 필터링 |
| 전문 검색 | `MATCH '동시성'` | 키워드 포함 여부 |
| 벡터 DB | 가장 가까운 k개의 벡터 | 의미 기반 유사도 검색 |
{: .compare}

## ANN: 정확하지 않아도 충분히 빠른 검색

벡터 수가 많아지면 모든 벡터와 거리를 계산하는 완전 탐색(Brute Force)은 느리다. 대부분의 벡터 DB는 **근사 최근접 이웃(ANN, Approximate Nearest Neighbor)** 알고리즘으로 이를 해결한다.

모든 벡터를 보지 않는 대신, 진짜 가까운 벡터를 가끔 놓친다. 얼마나 놓치는지는 **재현율**로 잰다. 전부 비교해서 찾은 상위 10개 가운데 9개를 찾았다면 재현율은 0.9다. 아래 [속도와 재현율 재 보기](#속도와-재현율-재-보기)에서 직접 잰다.

### HNSW

Hierarchical Navigable Small World. 계층 그래프로 가까운 이웃끼리 연결해 두고, 검색할 때 계층을 타고 내려오며 후보를 좁힌다. ChromaDB, Weaviate 등 여러 벡터 DB에서 기본 인덱스로 쓴다.

```text
[계층 2] ←→ 듬성듬성 연결 (큰 그림)
[계층 1] ←→ 보통 연결
[계층 0] ←→ 촘촘하게 연결 (실제 데이터)
```

넣을 때 그래프를 만들어 두므로 검색이 빠르다. 대신 넣는 데 시간이 걸린다.

### IVF (Inverted File Index)

벡터를 클러스터로 묶어 두고, 질문 벡터와 가까운 클러스터만 탐색한다. 클러스터 수(`nlist`)와 탐색 범위(`nprobe`)를 조정해 속도와 정확도를 균형 있게 맞출 수 있다.

## 메타데이터 필터

벡터 DB는 벡터와 함께 메타데이터(카테고리, 날짜, 출처 등)도 저장한다. 유사도 검색 전에 메타데이터 조건으로 범위를 좁히면 불필요한 계산을 줄이고 정확도를 높일 수 있다.

```text
질문: "Swift에서 메모리 관리하는 법"
필터: category = "swift" AND date >= 20250101
→ swift 카테고리의 최근 문서 중에서 의미 검색
```

의미 유사도만으로는 "2026년 이후 문서"나 "iOS 카테고리만" 같은 조건을 처리하기 어렵다. 메타데이터 필터와 조합해야 한다.

## ChromaDB로 직접 해 보기

ChromaDB는 로컬에서 바로 실행할 수 있는 오픈소스 벡터 DB다. API 키나 서버 없이 메모리나 로컬 파일에 저장한다.

```bash
pip install chromadb==1.5.9 sentence-transformers==6.3.0 torch==2.15.0 numpy==2.5.5
```

### 문서 저장

```python
import chromadb
from sentence_transformers import SentenceTransformer

# 모델과 DB 준비
embedding_model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
client = chromadb.Client()  # 메모리 저장. 파일 저장은 PersistentClient(path="./db")
collection = client.create_collection(
    "dev-notes",
    configuration={"hnsw": {"space": "cosine"}},  # 코사인 거리로 잰다
)

# 저장할 문서
documents = [
    "Swift의 async/await는 비동기 코드를 동기 코드처럼 작성하게 해 준다.",
    "ARC는 참조 카운트가 0이 되면 메모리를 자동으로 해제한다.",
    "Core Data는 객체 그래프와 영속성을 관리하는 Apple의 프레임워크다.",
    "LangGraph는 상태를 가진 멀티 에이전트 그래프를 실행하는 라이브러리다.",
    "RAG는 모델이 외부 문서를 검색해 답변 품질을 높이는 기법이다.",
]

metadatas = [
    {"category": "swift", "date": 20261101},
    {"category": "swift", "date": 20261102},
    {"category": "ios",   "date": 20261103},
    {"category": "ai",    "date": 20261104},
    {"category": "ai",    "date": 20261105},
]

# 임베딩 생성
vectors = embedding_model.encode(documents, normalize_embeddings=True)

collection.add(
    ids=[str(i) for i in range(len(documents))],
    embeddings=vectors,
    documents=documents,
    metadatas=metadatas,
)

print(f"저장된 문서 수: {collection.count()}")
```

```text
저장된 문서 수: 5
```

`configuration`에서 거리를 재는 방식을 `cosine`으로 정했다. 날짜는 `20261101`처럼 **숫자**로 넣었다. 까닭은 아래에서 본다.

### 유사도 검색

```python
def search(query, **options):
    query_vector = embedding_model.encode([query], normalize_embeddings=True)
    results = collection.query(query_embeddings=query_vector, n_results=2, **options)
    print(f"\n질문: {query}  {options or ''}")
    for doc, distance in zip(results["documents"][0], results["distances"][0]):
        print(f"거리: {distance:.4f} | {doc}")


search("비동기 프로그래밍 패턴")
search("메모리 관리")
```

```text
질문: 비동기 프로그래밍 패턴
거리: 0.4262 | Swift의 async/await는 비동기 코드를 동기 코드처럼 작성하게 해 준다.
거리: 0.6341 | LangGraph는 상태를 가진 멀티 에이전트 그래프를 실행하는 라이브러리다.

질문: 메모리 관리
거리: 0.6027 | ARC는 참조 카운트가 0이 되면 메모리를 자동으로 해제한다.
거리: 0.7438 | RAG는 모델이 외부 문서를 검색해 답변 품질을 높이는 기법이다.
```

두 질문 모두 맞는 문서가 1위다. 코사인 거리는 `1 - 코사인 유사도`이므로 작을수록 가깝다. `n_results=2`라고 했으니 관계가 없어도 두 번째 문서를 채워서 돌려준다.

### 메타데이터 필터와 함께 검색

같은 "메모리 관리"를 AI 문서에서만 찾아 보자. 조건이 둘 이상이면 `$and`로 묶는다.

```python
search("메모리 관리", where={"category": "ai"})
search("메모리 관리", where={"$and": [{"category": "ai"}, {"date": {"$gte": 20261105}}]})
```

```text
질문: 메모리 관리  {'where': {'category': 'ai'}}
거리: 0.7438 | RAG는 모델이 외부 문서를 검색해 답변 품질을 높이는 기법이다.
거리: 0.7605 | LangGraph는 상태를 가진 멀티 에이전트 그래프를 실행하는 라이브러리다.

질문: 메모리 관리  {'where': {'$and': [{'category': 'ai'}, {'date': {'$gte': 20261105}}]}}
거리: 0.7438 | RAG는 모델이 외부 문서를 검색해 답변 품질을 높이는 기법이다.
```

필터는 정확히 지켜졌지만 답은 나빠졌다. 정답인 ARC 문서가 `swift` 분류라서 빠졌기 때문이다. 필터는 사용자가 범위를 분명히 정했을 때 쓰고, 조건을 짐작해서 걸지 않는다.

## 처음 쓸 때 헷갈리는 동작

길이가 1인 작은 벡터 세 개로 확인했다. 코드는 실습 소스의 `behaviors.py`에 있다.

### 거리 방식마다 숫자가 다르다

같은 벡터와 같은 질문인데 방식만 바꾸었다.

| `space` | 세 벡터와의 거리 |
| --- | --- |
| `l2` (기본값) | 0.0, 0.8, 2.0 |
| `cosine` | 0.0, 0.4, 1.0 |

아무것도 정하지 않으면 제곱 L2 거리를 쓴다. 길이가 1인 벡터에서는 제곱 L2가 코사인 거리의 꼭 두 배라서 순서는 같다. 하지만 `1 - 거리`로 유사도를 구하거나 기준 거리를 정해 두었다면 값이 모두 틀어진다. 방식은 컬렉션을 만들 때 정한다. 이미 `cosine`으로 만든 컬렉션을 `get_or_create_collection`에서 `l2`로 적어 열어 보니 오류 없이 `cosine` 그대로였다. ([Chroma 설정 문서](https://docs.trychroma.com/docs/collections/configure))

### 같은 id를 다시 add하면 무시된다

```text
add 뒤: ['가'] 3
upsert 뒤: ['새 가'] 3
```

id가 `a`인 문서의 내용을 "새 가"로 바꾸려고 `add`를 불렀더니 오류 없이 예전 내용이 남았다. 고친 문서를 다시 넣을 때는 `upsert`를 쓴다.

### 크기를 비교할 값은 숫자로 넣는다

```text
글자 날짜: ValueError: Expected operand value to be an int or a float for operator $gte, got 2026-01-01 in query.
숫자 날짜: [['b', 'c']]
```

`$gte`(이상), `$lt`(미만) 같은 비교는 숫자만 받는다. 날짜를 `"2026-01-01"`로 저장해 두면 기간으로 거를 수 없으므로 처음부터 `20260101`이나 초 단위 시각으로 넣는다.

### 차원이 다르면 거절하지만 모델이 다른 것은 모른다

3차원 컬렉션에 2차원 질문을 넣으면 `Collection expecting embedding with dimension of 3, got 2` 오류가 난다. 차원이 같은 다른 모델은 막지 못한다. 실제로 섞었을 때의 결과는 [임베딩]({{ '/ai/using-ai/embedding/#rag에서-임베딩이-하는-일' | relative_url }})에서 확인했다.

## 속도와 재현율 재 보기

근사 검색은 언제부터 이득일까? 주제 200개 둘레에 흩어진 가짜 벡터(384차원)를 만들고, NumPy로 전부 비교한 결과를 정답으로 삼아 Chroma와 견주었다. `ef_search`는 HNSW가 검색할 때 살펴보는 후보의 수다. 기본값은 100이다.

```python
import time
import chromadb
import numpy as np

rng = np.random.default_rng(0)
DIM, TOP, QUERIES = 384, 10, 200
centers = rng.normal(size=(200, DIM))

def make(n):
    """주제 200개 둘레에 흩어진 가짜 벡터 n개를 만든다."""
    v = centers[rng.integers(0, 200, n)] + rng.normal(size=(n, DIM)) * 0.8
    return (v / np.linalg.norm(v, axis=1, keepdims=True)).astype("float32")

def timed(search, questions):
    """질문마다 걸린 시간의 중앙값(ms)과 결과를 돌려준다."""
    search(questions[0])  # 첫 호출은 준비 시간이 섞이므로 버린다
    times, results = [], []
    for q in questions:
        start = time.perf_counter()
        results.append(search(q))
        times.append((time.perf_counter() - start) * 1000)
    return float(np.median(times)), results

client = chromadb.Client()
print("chromadb", chromadb.__version__)
for n in (1_000, 10_000, 50_000):
    vectors, questions = make(n), make(QUERIES)
    exact_ms, exact = timed(lambda q: np.argsort(-(vectors @ q))[:TOP], questions)
    print(f"\n벡터 {n}개  전부 비교 {exact_ms:.2f}ms")
    for ef in (10, 100):
        name = f"n{n}-ef{ef}"
        collection = client.create_collection(
            name, configuration={"hnsw": {"space": "cosine", "ef_search": ef}}
        )
        start = time.perf_counter()
        for s in range(0, n, 5_000):
            batch = vectors[s:s + 5_000]
            collection.add(ids=[str(i) for i in range(s, s + len(batch))], embeddings=batch)
        build = time.perf_counter() - start
        ms, found = timed(
            lambda q: collection.query(query_embeddings=q[None], n_results=TOP, include=["distances"])["ids"][0],
            questions,
        )
        recall = np.mean([len(set(map(int, f)) & set(e.tolist())) / TOP for f, e in zip(found, exact)])
        print(f"  ef_search={ef:<3}  검색 {ms:.2f}ms  재현율 {recall:.3f}  넣는 시간 {build:.1f}초")
        client.delete_collection(name)
```

두 번 실행한 값이다. 시간은 질문 200개의 중앙값이고, 표의 `ef`는 `ef_search`다.

| 벡터 수와 방법 | 검색 시간 | 재현율 |
| --- | --- | --- |
| 1,000개, 전부 비교 | 0.06 / 0.06ms | 기준 |
| 1,000개, `ef` 10 | 0.40 / 0.63ms | 0.91 / 0.91 |
| 1,000개, `ef` 100 | 0.88 / 0.85ms | 1.00 / 1.00 |
| 10,000개, 전부 비교 | 1.14 / 0.99ms | 기준 |
| 10,000개, `ef` 10 | 0.28 / 0.40ms | 0.95 / 0.95 |
| 10,000개, `ef` 100 | 1.06 / 1.03ms | 1.00 / 1.00 |
| 50,000개, 전부 비교 | 6.53 / 6.10ms | 기준 |
| 50,000개, `ef` 10 | 0.38 / 0.42ms | 0.80 / 0.82 |
| 50,000개, `ef` 100 | 0.73 / 0.60ms | 1.00 / 1.00 |

{% include viz/bars.html title="벡터 50,000개에서 질문 하나의 검색 시간" data="전부 비교:6.53|ef_search 10:0.38|ef_search 100:0.73" unit="ms" note="위 표의 첫 번째 실행 값, 질문 200개의 중앙값. 재현율은 ef_search 10이 0.80, 100이 1.00" %}

- **천 개에서는 전부 비교가 더 빨랐다.** 만 개에서야 비슷해졌다. 문서 조각이 몇천 개뿐이라면 속도 때문에 벡터 DB를 쓸 까닭은 없다. 저장, 필터, 수정 같은 관리 기능이 필요할 때 쓴다.
- **5만 개에서는 기본값(`ef_search=100`)으로도 약 9~10배 빨랐다.** 전부 비교는 벡터 수만큼 시간이 늘고, HNSW는 거의 늘지 않았다.
- **후보를 줄이면 빨라지지만 놓친다.** `ef_search=10`은 5만 개에서 상위 10개 가운데 약 2개를 놓쳤다. 오류는 나지 않으므로 재 보지 않으면 모른다.
- **넣는 시간이 든다.** 5만 개를 넣고 그래프를 만드는 데 약 9~11초가 걸렸다.

다른 작업이 함께 도는 컴퓨터에서 잰 값이라 실행할 때마다 흔들린다. 실제 문서의 벡터는 가짜 벡터와 다르게 흩어져 있으므로, 재현율은 내 데이터로 다시 잰다. 전부 비교한 결과를 정답으로 삼는 방법은 그대로 쓸 수 있다.

## 청킹: 문서를 얼마나 잘라야 할까

임베딩 모델은 입력 길이에 제한이 있고, 넘는 부분은 [오류 없이 잘린다]({{ '/ai/using-ai/embedding/#긴-문서는-뒤가-잘린다' | relative_url }}). 긴 문서는 여러 조각(청크)으로 나눠 각각 임베딩한다. 청킹 방식이 검색 품질에 직접 영향을 미친다.

| 방식 | 설명 | 주의점 |
| --- | --- | --- |
| 고정 크기 | 500자마다 자른다 | 문장이나 문단 중간에서 잘릴 수 있다 |
| 문장 단위 | 문장 경계에서 자른다 | 짧은 문장의 맥락이 부족할 수 있다 |
| 문단 단위 | 문단 기준으로 자른다 | 블로그 글·기술 문서에 적합 |
| 겹치기 (overlap) | 앞 청크와 일부 겹치게 자른다 | 경계 주변 맥락을 보존 |

```text
나쁜 청킹: "Swift의 async/await는 비동기 코드를|동기 코드처럼 작성하게 해 준다."
좋은 청킹: "Swift의 async/await는 비동기 코드를 동기 코드처럼 작성하게 해 준다."
```

검색할 때는 작은 청크로 위치를 찾고, 모델에 넣을 때는 더 넓은 문맥을 함께 제공하는 방식을 쓰기도 한다.

## 주요 벡터 DB 비교

| 이름 | 특징 | 적합한 상황 |
| --- | --- | --- |
| ChromaDB | 로컬 실행, 간단한 API | 프로토타입, 소규모 |
| Qdrant | Rust로 만든 서버, 메타데이터 필터 제공 | 별도 검색 서버를 둘 때 |
| Weaviate | 벡터 검색과 키워드 검색을 섞는 하이브리드 검색 제공 | 두 검색을 함께 쓸 때 |
| Pinecone | 완전 관리형 클라우드 | 운영 편의가 중요할 때 |
| pgvector | PostgreSQL 확장 | 기존 Postgres 환경 |
{: .compare}

이 글에서는 ChromaDB만 실행했다. 이미 PostgreSQL을 쓴다면 pgvector가 관리할 서버를 늘리지 않는다.

## RAG 전체 흐름에서 벡터 DB의 위치

```text
[준비]
문서 → 청킹 → 임베딩 → 벡터 DB 저장

[실행]
질문 → 임베딩 → 벡터 DB 검색 (ANN + 메타데이터 필터)
     → 상위 k개 문서 → LLM 프롬프트에 삽입 → 응답
```

벡터 DB는 검색의 범위와 정확도를 결정한다. 임베딩 모델이 좋아도 청킹이 잘못되면 엉뚱한 조각이 검색되고, 검색된 조각이 맥락이 없으면 LLM도 올바른 답을 내기 어렵다.

## 운영할 때 주의할 점

**같은 모델을 유지한다.**  
저장할 때와 검색할 때 모델이 달라지면 벡터 공간 기준이 맞지 않아 유사도 계산이 의미 없어진다. 모델을 교체하면 전체 벡터를 다시 만들어야 한다.

**인덱스를 필요할 때 만든다.**  
pgvector처럼 인덱스를 직접 만드는 저장소에서는 처음 넣을 데이터를 먼저 모두 올리고 인덱스를 만드는 편이 빠르다. ([pgvector 문서](https://github.com/pgvector/pgvector#indexing)) Chroma는 문서를 넣으면 컬렉션의 인덱스를 스스로 관리한다.

**검색 결과를 그대로 믿지 않는다.**  
유사도 점수가 높아도 답변에 필요한 내용이 없을 수 있다. 검색 단계와 생성 단계를 각각 평가해야 한다. 검색이 맞았는지와 생성이 맞았는지는 별개의 문제다.

## 주요 API

| API | 역할 |
| --- | --- |
| `chromadb.Client()` | 메모리에 저장하는 클라이언트 |
| `chromadb.PersistentClient(path=)` | 로컬 폴더에 저장하는 클라이언트 |
| `client.create_collection(name, configuration=)` | 컬렉션 생성. `{"hnsw": {"space": "cosine"}}`으로 거리 방식을 정한다 |
| `client.get_or_create_collection(name)` | 있으면 가져오고 없으면 만든다 |
| `collection.add(ids=, documents=, embeddings=, metadatas=)` | 문서와 벡터, 메타데이터 저장. 이미 있는 id는 무시한다 |
| `collection.upsert(...)` | 있으면 바꾸고 없으면 넣는다 |
| `collection.query(query_embeddings=, n_results=, where=)` | 가까운 벡터 검색. `where`로 메타데이터 필터 |
| `collection.count()` | 저장된 항목 수 |

## 실습 소스

본문의 예제 코드를 파일로 받을 수 있다. 내려받은 파일을 한 폴더에 두고 본문 순서대로 실행한다.

패키지는 `pip install -r requirements.txt`로 설치한다.

- [requirements.txt]({{ '/assets/examples/ai/vector-db/requirements.txt' | relative_url }})
- [chroma_demo.py]({{ '/assets/examples/ai/vector-db/chroma_demo.py' | relative_url }})
- [behaviors.py]({{ '/assets/examples/ai/vector-db/behaviors.py' | relative_url }})
- [ann.py]({{ '/assets/examples/ai/vector-db/ann.py' | relative_url }})

**추가 준비가 필요한 파일** (Hugging Face 임베딩 모델 다운로드): `chroma_demo.py`

## 정리

벡터 DB는 임베딩 벡터를 저장하고 ANN으로 가까운 벡터를 찾아 주는 저장소다.

- 거리 방식은 만들 때 정한다. Chroma의 기본은 코사인이 아니라 제곱 L2다.
- 비교할 날짜는 숫자로 넣고, 고친 문서는 `upsert`로 넣는다.
- 벡터가 적으면 전부 비교로 충분하다. 근사 검색은 빠른 만큼 놓칠 수 있으므로 재현율을 잰다.
{: .summary}

## 참고

- [ChromaDB 공식 문서](https://docs.trychroma.com/)
- [Qdrant 공식 문서](https://qdrant.tech/documentation/)
- [pgvector GitHub](https://github.com/pgvector/pgvector)
- [HNSW 논문 요약 (Pinecone 블로그)](https://www.pinecone.io/learn/series/faiss/hnsw/)
