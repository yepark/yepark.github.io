"""sampling.py의 함수들을 작은 가짜 분포에 적용해 차이를 출력한다. python3 demo.py"""
import random

from sampling import NEG_INF, greedy, process, sample, softmax


def show(title, logits, **kw):
    out = process(logits, kw.pop("history", []), **kw)
    probs = softmax(out)
    kept = [(t, probs[t]) for t in sorted(probs, key=probs.get, reverse=True) if out[t] != NEG_INF]
    body = ", ".join(f"{t} {pr:.2f}" for t, pr in kept)
    print(f"  {title:<14} {len(kept)}개 | {body}")


# 1. 확신하는 분포와 고른 분포
CAPITAL = {"서울": 6.0, "세종": 2.5, "부산": 1.0, "평양": 0.5, "도쿄": 0.2, "인천": 0.1}
DINNER = {"김치찌개": 1.2, "파스타": 1.1, "초밥": 1.0, "치킨": 0.95, "떡볶이": 0.9, "샐러드": 0.7}

print("1) 같은 설정, 다른 분포")
for name, logits in [("'대한민국의 수도는'", CAPITAL), ("'오늘 저녁 메뉴는'", DINNER)]:
    print(f" {name}")
    show("원래 분포", logits)
    show("top-k=3", logits, k=3)
    show("top-p=0.9", logits, p=0.9)
    show("min-p=0.1", logits, mp=0.1)

# 2. 온도를 올린 뒤 자르기
print("\n2) 온도 1.5 + 자르기 ('대한민국의 수도는')")
show("온도 1.5", CAPITAL, temp=1.5)
show("+ top-p=0.9", CAPITAL, temp=1.5, p=0.9)
show("+ min-p=0.1", CAPITAL, temp=1.5, mp=0.1)

# 3. 반복 루프
# 마지막 토큰만 보고 다음 점수를 정하는 가짜 모델. 탐욕 선택이면 '정말 좋아요'를 계속 돈다.
BIGRAM = {
    "<s>": {"이": 2.0, "그": 1.0},
    "이": {"카페": 2.0, "책": 1.5},
    "그": {"카페": 1.5, "책": 1.0},
    "카페": {"정말": 2.5, "커피가": 2.2, "자리가": 1.0},
    "책": {"정말": 2.5, "문장이": 2.0},
    "정말": {"좋아요": 3.0, "조용해요": 1.0, "맛있어요": 1.2},
    "좋아요": {"정말": 2.0, "그리고": 1.8, ".": 1.7},
    "커피가": {"맛있어요": 2.0, "진해요": 1.5},
    "자리가": {"넓어요": 2.0},
    "문장이": {"좋아요": 2.0},
    "조용해요": {".": 2.0, "그리고": 1.0},
    "맛있어요": {".": 2.0, "그리고": 1.0},
    "진해요": {".": 2.0},
    "넓어요": {".": 2.0},
    "그리고": {"커피가": 1.5, "자리가": 1.4, "정말": 1.3},
}
VOCAB = sorted({t for nxt in BIGRAM.values() for t in nxt} | set(BIGRAM))


def next_logits(last):
    row = BIGRAM.get(last, {".": 1.0})
    return {t: row.get(t, -4.0) for t in VOCAB if t != "<s>"}


def generate(pick, max_tokens=12, **kw):
    out = ["<s>"]
    while len(out) <= max_tokens and out[-1] != ".":
        logits = process(next_logits(out[-1]), out[1:], **kw)
        out.append(pick(logits))
    return " ".join(out[1:])


print("\n3) 반복 루프 (가짜 바이그램 모델, 최대 12토큰)")
print("  탐욕               ", generate(greedy))
print("  탐욕+반복 1.3      ", generate(greedy, repetition=1.3))
print("  탐욕+빈도 0.5      ", generate(greedy, frequency=0.5))
print("  탐욕+존재 1.0      ", generate(greedy, presence=1.0))
for seed in (1, 2, 3):
    rng = random.Random(seed)
    print(f"  top-p 0.9, seed {seed} ", generate(lambda lg: sample(lg, rng), p=0.9))

# 4. 반복 페널티가 꼭 필요한 반복까지 깎는 경우
print('\n4) JSON 키를 닫는 따옴표: {"name": "yep", "role" 다음 토큰')
JSON_NEXT = {'"': 4.0, ':': 1.0, ',': 0.5, '}': 0.3}
history = ['{', '"', 'name', '"', ':', '"', 'yep', '"', ',', '"', 'role']
for pen in (1.0, 1.3, 2.0):
    probs = softmax(process(JSON_NEXT, history, repetition=pen))
    print(f'  반복 페널티 {pen:<4} P(") = {probs[chr(34)]:.2f}')
for freq in (0.0, 0.5):
    probs = softmax(process(JSON_NEXT, history, frequency=freq))
    print(f'  빈도 페널티 {freq:<4} P(") = {probs[chr(34)]:.2f}  (따옴표가 앞에 {history.count(chr(34))}번 나옴)')
