"""k-최근접 이웃(k-NN)으로 모델 복잡도와 과적합을 확인한다. 표준 라이브러리만 쓴다."""
import math
import random

rng = random.Random(42)


def make_points(n, noise=0.15):
    """곡선 경계 위쪽이면 1, 아래쪽이면 0. noise 비율만큼 정답을 일부러 뒤집는다."""
    points = []
    for _ in range(n):
        x1, x2 = rng.uniform(-1, 1), rng.uniform(-1, 1)
        label = 1 if x2 > 0.5 * math.sin(3 * x1) else 0
        if rng.random() < noise:
            label = 1 - label
        points.append(((x1, x2), label))
    return points


train = make_points(60)
valid = make_points(300)
test = make_points(300)


def predict(x, k, data):
    nearest = sorted(data, key=lambda p: math.dist(x, p[0]))[:k]
    votes = sum(label for _, label in nearest)
    return 1 if votes * 2 > k else 0


def accuracy(k, points):
    return sum(predict(x, k, train) == y for x, y in points) / len(points)


print(f"train={len(train)} valid={len(valid)} test={len(test)}")
results = []
for k in (59, 31, 15, 7, 3, 1):
    tr, va = accuracy(k, train), accuracy(k, valid)
    results.append((va, k))
    print(f"k={k:2d}  train acc={tr:.3f}  valid acc={va:.3f}  gap={tr - va:+.3f}")

best_valid, best_k = max(results)
print(f"검증 정확도로 고른 k={best_k} (valid acc={best_valid:.3f})")
print(f"테스트는 마지막에 한 번: test acc={accuracy(best_k, test):.3f}")
