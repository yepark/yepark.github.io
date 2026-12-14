import numpy as np
from sentence_transformers import SentenceTransformer

NAME = "paraphrase-multilingual-MiniLM-L12-v2"
model = SentenceTransformer(NAME)
question = "환불은 언제까지 되나요?"
query = model.encode(question, normalize_embeddings=True)

# 1. 긴 문서의 뒷부분은 벡터에 들어가지 않는다
front = "비밀번호를 바꾸는 방법을 설명합니다. 설정 화면을 열고 계정 메뉴를 누릅니다. " * 8
tail = "환불은 결제 후 7일 안에만 됩니다."
count = lambda text: len(model.tokenizer(text, verbose=False)["input_ids"])
print("모델이 읽는 최대 토큰:", model.max_seq_length)
print("앞부분 토큰:", count(front), "/ 전체 토큰:", count(front + tail))

a, b, c = model.encode([front, front + tail, tail], normalize_embeddings=True)
print("환불 문장을 붙이기 전후의 벡터가 같은가:", np.allclose(a, b, atol=1e-5))
print(f"전체 문서 점수: {float(query @ b):.4f}")
print(f"환불 문장만 따로 넣은 점수: {float(query @ c):.4f}")

# 2. 차원이 같은 다른 모델을 섞어도 오류가 나지 않는다
docs = [
    "비밀번호를 잊으면 로그인 화면에서 재설정 메일을 받습니다.",
    "결제 후 7일 안에는 전액을 돌려받을 수 있습니다.",
    "앱 알림은 설정 화면에서 끌 수 있습니다.",
    "프로젝트는 무료 요금제에서 3개까지 만들 수 있습니다.",
]
doc_vectors = model.encode(docs, normalize_embeddings=True)
other = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
for name, m in [("같은 모델", model), ("다른 모델", other)]:
    q = m.encode(question, normalize_embeddings=True)
    scores = doc_vectors @ q
    best = int(scores.argmax())
    print(f"{name} {q.shape[0]}차원  {scores[best]:.4f}  {docs[best]}")
