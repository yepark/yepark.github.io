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


def search(query, **options):
    query_vector = embedding_model.encode([query], normalize_embeddings=True)
    results = collection.query(query_embeddings=query_vector, n_results=2, **options)
    print(f"\n질문: {query}  {options or ''}")
    for doc, distance in zip(results["documents"][0], results["distances"][0]):
        print(f"거리: {distance:.4f} | {doc}")


search("비동기 프로그래밍 패턴")
search("메모리 관리")
search("메모리 관리", where={"category": "ai"})
search("메모리 관리", where={"$and": [{"category": "ai"}, {"date": {"$gte": 20261105}}]})
