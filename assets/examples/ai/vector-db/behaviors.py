import chromadb

client = chromadb.Client()
vectors = [[1, 0, 0], [0.6, 0.8, 0], [0, 0, 1]]  # 길이가 1인 작은 벡터
query = [[1, 0, 0]]


def attempt(label, action):
    try:
        print(f"{label}: {action()}")
    except Exception as error:
        print(f"{label}: {type(error).__name__}: {error}")


# 1. 거리 방식에 따라 숫자가 다르다
for space in ("l2", "cosine"):
    c = client.create_collection(f"notes-{space}", configuration={"hnsw": {"space": space}})
    c.add(ids=["a", "b", "c"], embeddings=vectors, documents=["가", "나", "다"],
          metadatas=[{"date": 20250103}, {"date": 20261104}, {"date": 20261201}])
    print(space, c.query(query_embeddings=query)["distances"][0])

# 2. 만든 뒤에 다른 방식을 적어도 바뀌지 않는다
again = client.get_or_create_collection("notes-cosine", configuration={"hnsw": {"space": "l2"}})
print("다시 연 컬렉션의 방식:", again.configuration_json["hnsw"]["space"])

# 3. 같은 id를 다시 넣으면
c.add(ids=["a"], embeddings=[[0, 1, 0]], documents=["새 가"])
print("add 뒤:", c.get(ids=["a"])["documents"], c.count())
c.upsert(ids=["a"], embeddings=[[0, 1, 0]], documents=["새 가"])
print("upsert 뒤:", c.get(ids=["a"])["documents"], c.count())

# 4. 크기 비교는 숫자만 된다
attempt("글자 날짜", lambda: c.query(query_embeddings=query, where={"date": {"$gte": "2026-01-01"}})["ids"])
attempt("숫자 날짜", lambda: c.query(query_embeddings=query, where={"date": {"$gte": 20260101}})["ids"])

# 5. 차원이 다른 벡터는 거절한다
attempt("2차원 질문", lambda: c.query(query_embeddings=[[1, 0]])["ids"])
