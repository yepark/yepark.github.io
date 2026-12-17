"""데이터 누수가 테스트 점수를 얼마나 부풀리는지 확인한다. 표준 라이브러리만 쓴다.

정답은 모두 동전 던지기로 정한다. 입력과 정답 사이에 배울 규칙이 없으므로
정직하게 평가하면 정확도는 0.5 근처가 나와야 한다.
"""
import math
import random
import statistics

rng = random.Random(7)


def nearest_label(x, data):
    return min(data, key=lambda p: math.dist(x, p[0]))[1]


def accuracy(train, test):
    return sum(nearest_label(x, train) == y for x, y in test) / len(test)


# 1) 같은 사용자의 메일이 학습과 테스트에 나뉘어 들어가는 경우
#    사용자 100명, 사람마다 비슷한 메일 4통. 정답(스팸 계정인가)은 사용자 단위로 무작위다.
mails = []
for user in range(100):
    style = [rng.gauss(0, 1) for _ in range(5)]
    label = rng.randint(0, 1)
    for _ in range(4):
        mails.append((user, [s + rng.gauss(0, 0.1) for s in style], label))

shuffled = mails[:]
rng.shuffle(shuffled)
cut = int(len(shuffled) * 0.75)
row_train = [(x, y) for _, x, y in shuffled[:cut]]
row_test = [(x, y) for _, x, y in shuffled[cut:]]

users = list(range(100))
rng.shuffle(users)
test_users = set(users[:25])
group_train = [(x, y) for u, x, y in mails if u not in test_users]
group_test = [(x, y) for u, x, y in mails if u in test_users]

print("[사용자 단위 누수] 정답은 무작위, 1-NN")
print(f"  메일 단위로 섞어 나눔   test acc={accuracy(row_train, row_test):.3f}")
print(f"  사용자 단위로 나눔       test acc={accuracy(group_train, group_test):.3f}")


# 2) 전체 데이터로 특징을 고른 뒤 나누는 경우
#    샘플 100개, 특징 1000개, 모두 정규분포 잡음. 정답도 무작위.
n, d, keep = 100, 1000, 20
X = [[rng.gauss(0, 1) for _ in range(d)] for _ in range(n)]
Y = [rng.randint(0, 1) for _ in range(n)]


def top_features(rows):
    """정답과 상관이 큰 특징 keep개의 번호."""
    ys = [Y[i] for i in rows]
    scores = []
    for j in range(d):
        col = [X[i][j] for i in rows]
        scores.append((abs(statistics.correlation(col, ys)), j))
    return [j for _, j in sorted(scores, reverse=True)[:keep]]


def centroid_accuracy(train_rows, test_rows, feats):
    """학습 쪽 클래스별 평균에 더 가까운 쪽으로 분류한다."""
    centers = {}
    for c in (0, 1):
        rows = [i for i in train_rows if Y[i] == c]
        centers[c] = [statistics.fmean(X[i][j] for i in rows) for j in feats]
    hits = 0
    for i in test_rows:
        x = [X[i][j] for j in feats]
        guess = min((0, 1), key=lambda c: math.dist(x, centers[c]))
        hits += guess == Y[i]
    return hits / len(test_rows)


order = list(range(n))
rng.shuffle(order)
folds = [order[f::5] for f in range(5)]
leaky_feats = top_features(range(n))  # 테스트 줄까지 보고 고름
leaky, clean = [], []
for f in range(5):
    test_rows = folds[f]
    train_rows = [i for g in range(5) if g != f for i in folds[g]]
    leaky.append(centroid_accuracy(train_rows, test_rows, leaky_feats))
    clean.append(centroid_accuracy(train_rows, test_rows, top_features(train_rows)))

print("[전처리 누수] 특징 1000개 중 20개 선택, 5겹 교차 검증")
print(f"  전체 데이터로 특징 선택  mean acc={statistics.fmean(leaky):.3f}  folds={[round(a, 2) for a in leaky]}")
print(f"  학습 겹에서만 특징 선택  mean acc={statistics.fmean(clean):.3f}  folds={[round(a, 2) for a in clean]}")
