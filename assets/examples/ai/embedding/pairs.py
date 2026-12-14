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
