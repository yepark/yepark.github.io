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
