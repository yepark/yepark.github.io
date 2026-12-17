"""병합 표가 한 단계씩 자라는 모습, 왕복 복원, 처음 보는 문자를 확인한다.

bpe.py와 같은 규칙을 쓴다. 표준 라이브러리만 쓴다.
"""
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


def show(token):
    """완성된 UTF-8이면 글자로, 아니면 바이트로 보여 준다."""
    try:
        return repr(token.decode("utf-8"))
    except UnicodeDecodeError:
        return token.hex(" ")


def train(words, steps, verbose=True):
    pieces = [as_bytes(word) for word in words]
    merges = []
    if verbose:
        total = sum(len(parts) for parts in pieces)
        print(f"시작: 어휘 256개, 말뭉치 {total}토큰")
        print("단계 | 합친 쌍 | 횟수 | 새 토큰 | 어휘 | 말뭉치 토큰")
    for _ in range(steps):
        counts = Counter(
            pair for parts in pieces for pair in zip(parts, parts[1:])
        )
        if not counts:
            break
        pair = min(counts, key=lambda pair: (-counts[pair], pair))
        merges.append(pair)
        pieces = [merge(parts, pair) for parts in pieces]
        if verbose:
            total = sum(len(parts) for parts in pieces)
            print(f"{len(merges)} | {show(pair[0])} + {show(pair[1])} | {counts[pair]} | "
                  f"{show(pair[0] + pair[1])} | {256 + len(merges)} | {total}")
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


def decode(parts):
    return b"".join(parts).decode("utf-8")


def main():
    # 1) 한글을 섞어 학습하고 병합 표가 자라는 모습을 본다
    corpus = ["banana", "banana", "bandana", "바나나", "바나나", "바나나우유", "나비"]
    print("[1] 병합 표")
    merges = train(corpus, steps=8)

    # 2) 토큰 번호를 붙여 인코딩하고 다시 복원한다
    #    0~255는 바이트 하나, 256부터는 병합 순서대로 번호를 준다
    vocab = [bytes([b]) for b in range(256)] + [a + b for a, b in merges]
    token_id = {token: i for i, token in enumerate(vocab)}
    print("\n[2] 왕복")
    for text in ("banana", "바나나우유", "나비 바나나", "🍌 바나나!"):
        parts = encode(text, merges)
        ids = [token_id[p] for p in parts]
        restored = decode([vocab[i] for i in ids])
        print(f"{text!r}: {len(text.encode('utf-8'))}바이트 → {len(ids)}토큰 {ids}")
        print(f"  조각 {[show(p) for p in parts]}")
        print(f"  복원 {restored!r} 같음={restored == text}")

    # 3) 학습에 없던 문자: 바이트로 내려가서 처리한다
    print("\n[3] 처음 보는 문자")
    for ch in ("é", "가", "🍌"):
        parts = encode(ch, merges)
        print(f"{ch!r}: UTF-8 {ch.encode('utf-8').hex(' ')} → {len(parts)}토큰, 복원 {decode(parts)!r}")


if __name__ == "__main__":
    main()
