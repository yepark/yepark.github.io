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
