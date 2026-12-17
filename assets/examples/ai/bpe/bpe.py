from collections import Counter

def as_bytes(text):
    return [bytes([byte]) for byte in text.encode("utf-8")]

def merge(parts, pair):
    merged = []
    index = 0
    while index < len(parts):
        if tuple(parts[index:index + 2]) == pair:
            merged.append(pair[0] + pair[1])
            index += 2
        else:
            merged.append(parts[index])
            index += 1
    return merged

def train(words, steps):
    pieces = [as_bytes(word) for word in words]
    merges = []
    for _ in range(steps):
        counts = Counter(
            pair for parts in pieces for pair in zip(parts, parts[1:])
        )
        if not counts:
            break
        pair = min(counts, key=lambda pair: (-counts[pair], pair))
        merges.append(pair)
        print(f"병합 {len(merges)}: {pair} ({counts[pair]}회)")
        pieces = [merge(parts, pair) for parts in pieces]
    return merges

def encode(text, merges):
    parts = as_bytes(text)
    ranks = {pair: rank for rank, pair in enumerate(merges)}
    while True:
        candidates = (pair for pair in zip(parts, parts[1:]) if pair in ranks)
        pair = min(candidates, key=ranks.__getitem__, default=None)
        if pair is None:
            return parts
        parts = merge(parts, pair)

merges = train(["banana", "banana", "bandana"], steps=3)
for text in ("banana", "bandana", "바나나"):
    parts = encode(text, merges)
    restored = b"".join(parts).decode("utf-8")
    assert restored == text
    print(f"{text}: {len(as_bytes(text))}바이트 → {len(parts)}토큰 {parts}")
    print("복원:", restored)
