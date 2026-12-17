"""BPE를 직접 만들 때 자주 하는 실수를 실행해 본다. 표준 라이브러리만 쓴다."""
from collections import Counter

from bpe_steps import as_bytes, encode, merge, train

merges = train(["banana", "banana", "bandana", "바나나", "바나나", "바나나우유", "나비"],
               steps=8, verbose=False)
parts = encode("바나나 🍌", merges)

# 실수 1: 토큰마다 따로 decode한다
print("[1] 토큰마다 decode")
try:
    print("".join(p.decode("utf-8") for p in parts))
except UnicodeDecodeError as error:
    print(f"  UnicodeDecodeError: {error.reason}")
print(f"  errors='replace' → {''.join(p.decode('utf-8', errors='replace') for p in parts)!r}")
print(f"  join 뒤 한 번 decode → {b''.join(parts).decode('utf-8')!r}")


# 실수 2: 횟수가 같을 때 고르는 기준을 정하지 않는다
def train_most_common(words, steps):
    pieces = [as_bytes(word) for word in words]
    merges = []
    for _ in range(steps):
        counts = Counter(pair for p in pieces for pair in zip(p, p[1:]))
        pair = counts.most_common(1)[0][0]  # 같은 횟수면 먼저 센 쌍
        merges.append(pair)
        pieces = [merge(p, pair) for p in pieces]
    return merges


print("\n[2] 동점 처리를 정하지 않음 (Counter.most_common)")
for words in (["ab", "cd"], ["cd", "ab"]):
    print(f"  {words} → 첫 병합 {train_most_common(words, 1)[0]}")
for words in (["ab", "cd"], ["cd", "ab"]):
    print(f"  bpe.py 규칙 {words} → 첫 병합 {train(words, 1, verbose=False)[0]}")


# 실수 3: 글자 단위 어휘로 시작한다
print("\n[3] 글자 단위 어휘")
char_vocab = sorted(set("".join(["banana", "bandana", "바나나"])))
print(f"  어휘 {char_vocab}")
for text in ("바나나", "바나나우유"):
    missing = [ch for ch in text if ch not in char_vocab]
    print(f"  {text!r}: 어휘에 없는 글자 {missing}")
print(f"  바이트 단위 '바나나우유' → {len(encode('바나나우유', merges))}토큰, 빠진 글자 없음")


# 실수 4: 겹치는 쌍의 횟수를 그대로 믿는다
print("\n[4] 겹치는 쌍")
pieces = as_bytes("aaa")
count = Counter(zip(pieces, pieces[1:]))[(b"a", b"a")]
print(f"  'aaa'에서 센 (a, a) = {count}회, 실제 합친 결과 = {merge(pieces, (b'a', b'a'))}")
