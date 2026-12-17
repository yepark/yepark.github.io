"""클래스가 치우친 데이터에서 정확도가 속이는 모습을 확인한다. 표준 라이브러리만 쓴다."""
import random

rng = random.Random(1)

# 메일 10000통 중 약 1%가 스팸(1). 스팸 점수는 스팸일수록 높게 나오지만 겹친다.
mails = []
for _ in range(10000):
    spam = 1 if rng.random() < 0.01 else 0
    score = rng.gauss(2.0 if spam else 0.0, 1.0)
    mails.append((score, spam))


def report(name, predict):
    tp = sum(1 for s, y in mails if predict(s) and y)
    fp = sum(1 for s, y in mails if predict(s) and not y)
    fn = sum(1 for s, y in mails if not predict(s) and y)
    tn = len(mails) - tp - fp - fn
    acc = (tp + tn) / len(mails)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    print(f"{name:<14} acc={acc:.3f} precision={precision:.3f} recall={recall:.3f} f1={f1:.3f} (TP={tp} FP={fp} FN={fn})")


print(f"전체 {len(mails)}통, 스팸 {sum(y for _, y in mails)}통")
report("모두 정상", lambda s: False)
for threshold in (3.0, 2.0, 1.0):
    report(f"점수>{threshold}", lambda s, t=threshold: s > t)
