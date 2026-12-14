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
