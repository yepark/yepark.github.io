"""다음 토큰 샘플링: 반복 페널티, 온도, top-k, top-p, min-p를 표준 라이브러리만으로 구현한다.

logits는 {토큰: 점수} 딕셔너리다. 걸러 낸 토큰은 -inf로 바꾼다.
"""
from __future__ import annotations

import math
import random
from collections import Counter

NEG_INF = float("-inf")


def softmax(logits: dict[str, float]) -> dict[str, float]:
    finite = [v for v in logits.values() if v != NEG_INF]
    top = max(finite)
    exps = {t: (math.exp(v - top) if v != NEG_INF else 0.0) for t, v in logits.items()}
    total = sum(exps.values())
    return {t: e / total for t, e in exps.items()}


# ---------- 1. 이미 나온 토큰에 감점 ----------

def repetition_penalty(logits: dict[str, float], history: list[str], penalty: float) -> dict[str, float]:
    """CTRL 논문 방식(Hugging Face RepetitionPenaltyLogitsProcessor와 같은 식).
    나온 적 있는 토큰의 점수가 양수면 penalty로 나누고, 음수면 penalty를 곱한다. 횟수와 무관하게 한 번만."""
    seen = set(history)
    out = dict(logits)
    for t in seen:
        if t in out and out[t] != NEG_INF:
            out[t] = out[t] * penalty if out[t] < 0 else out[t] / penalty
    return out


def frequency_presence_penalty(logits: dict[str, float], history: list[str],
                               frequency: float, presence: float) -> dict[str, float]:
    """OpenAI 문서의 식: mu[j] - c[j] * frequency - (c[j] > 0) * presence.
    frequency는 나온 횟수에 비례하고, presence는 한 번이라도 나왔으면 한 번 뺀다."""
    counts = Counter(history)
    out = dict(logits)
    for t, c in counts.items():
        if t in out and out[t] != NEG_INF:
            out[t] = out[t] - c * frequency - (1.0 if c > 0 else 0.0) * presence
    return out


# ---------- 2. 분포의 모양 바꾸기 ----------

def temperature(logits: dict[str, float], t: float) -> dict[str, float]:
    return {k: (v / t if v != NEG_INF else v) for k, v in logits.items()}


# ---------- 3. 후보 자르기 ----------

def top_k(logits: dict[str, float], k: int) -> dict[str, float]:
    """점수 상위 k개만 남긴다. 분포가 어떻게 생겼든 개수는 k로 같다."""
    ranked = sorted((v, t) for t, v in logits.items() if v != NEG_INF)[::-1]
    keep = {t for _, t in ranked[:k]}
    return {t: (v if t in keep else NEG_INF) for t, v in logits.items()}


def top_p(logits: dict[str, float], p: float) -> dict[str, float]:
    """확률이 큰 순서로 더해 p를 넘기는 데 필요한 토큰까지 남긴다(nucleus sampling).
    누적 확률이 p에 닿은 그 토큰까지 포함하고, 최소 1개는 남긴다."""
    probs = softmax(logits)
    ranked = sorted(((pr, t) for t, pr in probs.items() if pr > 0), reverse=True)
    keep, total = set(), 0.0
    for pr, t in ranked:
        keep.add(t)
        total += pr
        if total >= p:
            break
    return {t: (v if t in keep else NEG_INF) for t, v in logits.items()}


def min_p(logits: dict[str, float], m: float) -> dict[str, float]:
    """가장 큰 확률에 m을 곱한 값보다 작은 토큰을 버린다.
    1등이 확실할수록 문턱이 높아지고, 분포가 고를수록 문턱이 낮아진다."""
    probs = softmax(logits)
    threshold = m * max(probs.values())
    return {t: (v if probs[t] >= threshold else NEG_INF) for t, v in logits.items()}


# ---------- 4. 순서대로 적용하고 뽑기 ----------

def process(logits: dict[str, float], history: list[str], *, repetition: float = 1.0,
            frequency: float = 0.0, presence: float = 0.0, temp: float = 1.0,
            k: int | None = None, p: float | None = None, mp: float | None = None) -> dict[str, float]:
    """Hugging Face generate()와 같은 순서: 반복 페널티 → 온도 → top-k → top-p → min-p."""
    out = logits
    if repetition != 1.0:
        out = repetition_penalty(out, history, repetition)
    if frequency or presence:
        out = frequency_presence_penalty(out, history, frequency, presence)
    if temp != 1.0:
        out = temperature(out, temp)
    if k is not None:
        out = top_k(out, k)
    if p is not None:
        out = top_p(out, p)
    if mp is not None:
        out = min_p(out, mp)
    return out


def sample(logits: dict[str, float], rng: random.Random) -> str:
    probs = softmax(logits)
    tokens = sorted(probs)
    return rng.choices(tokens, weights=[probs[t] for t in tokens])[0]


def greedy(logits: dict[str, float]) -> str:
    return max(logits, key=lambda t: (logits[t], t))
