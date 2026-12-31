---
title: "추측 디코딩의 승인·거절·보정 분포를 정확히 검증하기"
description: "추측 디코딩의 보정 확률을 유도하고 두 토큰 초안·첫 거절·보너스 토큰을 구현해, 조건부 분포가 다른 8개 생성 경로를 유리수로 검증합니다."
parent: AI
study_group: foundations
nav_order: 5
permalink: /ai/using-ai/speculative-decoding/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-31
last_modified_date: 2026-12-31
seo:
  type: BlogPosting
tags: [AI, LLM, Inference, Python]
---

# 추측 디코딩의 승인·거절·보정 분포를 정확히 검증하기
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/d67bd50f-4801-492a-92f1-0702bef9ea1b/artifact/9469eba4-3e6a-45fc-bf34-a0f197a5d588" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 26분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

작은 모델이 토큰 여러 개를 먼저 쓰고 큰 모델이 맞는지만 검사하면 생성 속도를 줄일 수 있을까? 문제는 “맞다”의 기준이다. 큰 모델의 최빈 토큰과 일치하는지만 검사하면 큰 모델의 **샘플링 분포**를 유지하지 못한다. 추측 디코딩(speculative decoding)은 초안의 토큰을 확률적으로 승인하고, 거절된 자리의 분포를 보정해 이 문제를 해결한다.

여기서는 토큰 하나의 비율 계산에서 더 나아가, 두 토큰 초안의 첫 거절과 보너스 토큰까지 구현한다. 앞서 나온 토큰에 따라 다음 확률이 달라지는 작은 모델을 만들고, 길이 3의 모든 결과를 분수로 비교한다. 실제 LLM 추론 속도를 측정하는 실험은 아니다.

## 초안은 q에서 뽑고, 목표는 p를 따라야 한다

같은 prefix에서 목표 모델의 다음 토큰 확률을 `p`, 초안 모델의 확률을 `q`라고 하자. 초안 토큰 `x`는 q에서 뽑는다. 그 제안을 `min(1, p(x)/q(x))`의 확률로 승인한다.

| 토큰 | 목표 p | 초안 q | 제안 시 승인 확률 | 전체 승인 확률 질량 |
| --- | ---: | ---: | ---: | ---: |
| A | 3/10 | 4/5 | 3/8 | 3/10 |
| B | 7/10 | 1/5 | 1 | 1/5 |

마지막 열은 `q(x) × min(1, p(x)/q(x)) = min(p(x), q(x))`다. 승인만으로는 B의 목표 질량 중 1/2이 부족하다. 거절된 확률 질량을 이 부족한 부분에 채우면 된다.

거절 뒤의 보정 분포는 `r(x) = max(p(x)-q(x), 0) / Z`이고, `Z`는 분자의 전체 합이다. 위에서는 r이 B에만 질량을 가지므로 거절되면 B를 내보낸다. 최종 A는 3/10, B는 1/5 + 1/2 = 7/10이다.

표와 두 식을 시간 순서로 놓으면, 보정 분포는 거절된 경우에만 쓰인다는 점이 분명해진다.

1. **초안 제안** 초안 토큰 `x`를 q에서 뽑는다
2. **승인 판정** `min(1, p(x)/q(x))`의 확률로 승인할지 정한다
3. **승인됐나?**
   - 예: `x`를 내보낸다
   - 아니오: 보정 분포 `r(x) = max(p(x)-q(x), 0) / Z`에서 뽑은 토큰을 내보낸다
4. **결과** 위 예에서 최종 A는 3/10, B는 7/10으로 목표 p와 같다
{: .logic-flow data-title="초안 토큰 하나를 승인하거나 보정하는 흐름"}

## 왜 목표 분포에서 그냥 다시 뽑으면 안 될까

거절 확률을 `1-α`, 전체 승인 확률을 `α = Σ min(p,q)`라고 쓰자. 승인된 질량에 목표 p를 그대로 더하면 결과는 `min(p,q) + (1-α)p`가 된다. 이것은 일반적으로 p와 다르다.

보정 분포 r을 쓰면 `(1-α)r = max(p-q, 0)`이므로, 최종 질량은 `min(p,q) + max(p-q,0) = p`가 된다. 이미 승인으로 충분히 받은 토큰에는 질량을 더하지 않는 것이 핵심이다.

`α = 1 - 0.5 × Σ|p-q|`이므로 승인율은 두 분포가 겹치는 정도로 해석할 수 있다. 초안 모델이 큰 모델과 자주 같은 최빈 토큰을 낸다는 사실만으로 이 값이 높다고 결론 내릴 수는 없다. 실제 사용한 샘플링 분포 전체가 관계한다.

## 0으로 나누는 경우를 구분한다

q가 0인 토큰은 q에서 제안되지 않는다. 따라서 **제안된 토큰의 승인 계산**에는 분모 0이 나타나지 않는다. 반면 p는 양수이고 q는 0인 토큰이 보정 분포로 선택될 수 있다. 초안이 내지 못한 토큰을 목표 모델의 분포에 맞춰 복구하는 경로다.

p와 q가 같으면 모든 제안이 승인되고 거절 확률은 0이다. 이때 보정 분포의 정규화 상수도 0이므로 r을 계산하면 안 된다. 구현은 거절 질량이 실제로 양수일 때만 r을 만든다.

```python
def repaired(p, q):
    weights = tuple(max(pi - qi, F(0)) for pi, qi in zip(p, q))
    mass = sum(weights)
    if not mass:
        raise ValueError("repair is undefined when rejection probability is zero")
    return tuple(w / mass for w in weights)


def one_step(p, q):
    """Exact mass of the final token, including rejected proposals."""
    accepted = tuple(min(pi, qi) for pi, qi in zip(p, q))
    rejected = 1 - sum(accepted)
    if not rejected:
        return accepted
    repair = repaired(p, q)
    return tuple(a + rejected * r for a, r in zip(accepted, repair))
```

`Fraction`은 계산을 유리수로 유지한다. 예를 들어 3/10을 이진 부동소수점 근삿값으로 바꾸지 않는다. 이 실습에서 작은 통계 오차를 “분포가 같다”의 근거로 삼지 않기 위한 선택이다. GPU에서 실행하는 실제 모델의 확률 연산 방식과는 다르다.

## 두 토큰을 제안하면 목표 모델은 무엇을 채점할까

초안이 `x1, x2`를 만들면 필요한 목표 분포는 원래 prefix에서의 p1, prefix에 x1을 붙인 p2, 그리고 x1·x2를 붙인 다음 위치의 p3다. 자기회귀 Transformer는 causal mask 때문에 각 위치가 자기보다 뒤의 토큰을 보지 않는다. 이 구조를 사용해 제안된 prefix들의 확률을 한 번의 목표 모델 검증 단계에서 얻는 방식이다.

이것이 다음 토큰 선택의 의존성을 없애는 것은 아니다. **승인 판단은 앞에서부터 한다.** x1이 거절돼 다른 토큰을 내보내면 x1을 전제로 만든 x2는 버려야 한다. x2가 우연히 그럴듯한 토큰이어도 조건이 달라졌기 때문이다.

두 토큰 블록에서는 어느 단계에서 거절되느냐에 따라 한 번에 내보내는 토큰이 1개에서 3개까지 달라진다.

1. **초안** 초안이 `x1, x2`를 만든다
2. **목표 분포** 한 번의 목표 모델 검증 단계에서 p1, p2, p3를 얻는다
3. **x1을 승인하나?**
   - 아니오: p1·q1의 보정 토큰 하나를 내보내고 초안 전체를 버린다
   - 예: x1을 내보내고 다음 단계로
4. **x2를 승인하나?**
   - 아니오: p2·q2의 보정 토큰을 내보내고 x2를 버린다
   - 예: x2를 내보내고 다음 단계로
5. **보너스 토큰** p3에서 뽑은 보너스 토큰을 더해 x1, x2와 함께 내보낸다
{: .logic-flow data-title="두 토큰 초안을 앞에서부터 검증하는 흐름"}

| 검증 결과 | 내보내는 값 | 버리는 값 |
| --- | --- | --- |
| 첫 토큰 거절 | p1·q1의 보정 토큰 하나 | 초안 전체 |
| 첫 승인, 둘째 거절 | x1과 p2·q2의 보정 토큰 | x2 |
| 둘 다 승인 | x1, x2와 p3에서 뽑은 보너스 토큰 | 없음 |
{: .compare}

실제 구현에서는 거절된 초안의 KV cache도 그대로 유효한 상태로 취급하면 안 된다. 승인된 prefix와 새 보정 토큰에 맞게 캐시 길이와 위치를 조정해야 한다. 초안 모델의 캐시와 목표 모델의 캐시는 각각 관리한다. 이 실습은 토큰·확률만 다루며 KV cache를 구현하지 않는다.

## 가능한 분기를 모두 계산한다

[전체 소스 다운로드](/assets/examples/ai/speculative-exact.zip)를 풀고 실행한다. Python 3.9.6과 3.13.18에서 확인했다. 외부 패키지와 모델 다운로드가 없다.

```bash
python3 speculation.py
```

알파벳은 A, B 두 개다. prefix가 없거나 마지막이 A이면 목표 분포는 `(3/10, 7/10)`이고, 마지막이 B이면 `(3/5, 2/5)`다. 초안은 각각 `(4/5, 1/5)`, `(1/10, 9/10)`을 사용한다. 고정 분포에서 반복하는 실험과 달리 앞의 토큰을 틀리게 연결하면 이후의 정답 확률도 달라진다.

다음 함수는 샘플 하나를 무작위로 뽑는 대신, 가능한 초안·승인·거절·보너스의 확률을 전부 더한다. `surviving`은 그 초안을 뽑고 현재 위치까지 승인됐을 확률 질량이다.

```python
def block_distribution(prefix, width=2):
    """Enumerate every draft, acceptance, repair and bonus branch, without sampling."""
    outcomes = defaultdict(F)
    for proposals in product(VOCAB, repeat=width):
        proposal_mass = F(1)
        p_rows, q_rows = [], []
        history = prefix
        for token in proposals:
            p_rows.append(target(history))
            q_rows.append(draft(history))
            proposal_mass *= q_rows[-1][VOCAB.index(token)]
            history += (token,)
        if not proposal_mass:
            continue
        surviving = proposal_mass
        for i, token in enumerate(proposals):
            index = VOCAB.index(token)
            acceptance = min(F(1), p_rows[i][index] / q_rows[i][index])
            rejected = surviving * (1 - acceptance)
            if rejected:
                for replacement, mass in zip(VOCAB, repaired(p_rows[i], q_rows[i])):
                    outcomes[proposals[:i] + (replacement,)] += rejected * mass
            surviving *= acceptance
        for bonus, mass in zip(VOCAB, target(prefix + proposals)):
            outcomes[proposals + (bonus,)] += surviving * mass
    assert sum(outcomes.values()) == 1
    return {suffix: mass for suffix, mass in outcomes.items() if mass}
```

거절 분기에서는 그 앞까지 승인된 토큰과 보정 토큰만 결과에 넣는다. 이후 초안은 추가하지 않는다. 모든 토큰을 승인한 분기는 보너스 토큰까지 넣는다. 함수 끝에서는 각 결과의 확률 합이 1인지 확인한다.

## 블록 출력 길이와 최종 문장 길이는 다르다

블록 한 번이 내는 토큰 수는 1, 2, 3 중 하나다. 그런데 길이 3짜리 문장의 분포를 비교하려면, 첫 블록에서 한 토큰만 나온 경우 다음 블록을 이어서 실행해야 한다. 첫 블록에서 두 토큰만 나온 경우도 같다.

전체 코드의 `speculative_distribution`은 필요한 길이를 채울 때까지 블록 분기를 재귀적으로 연결한다. 넘친 부분은 잘라서 같은 길이의 결과에 확률을 합친다. 비교 대상인 `target_probability`는 목표 모델의 조건부 확률을 각 위치에서 곱한다.

아래 출력의 8개 문장은 모두 정확히 같았다. 이는 **이 유한한 조건부 확률표와 길이 3**에 대한 검증이다. 일반 알고리즘의 모든 모델·길이·부동소수점 구현을 형식적으로 증명했다는 뜻은 아니다.

```text
one-position edge cases=4, exact equality=ok
block emitted=1, probability=1/2
block emitted=2, probability=1/4
block emitted=3, probability=1/4
AAA: speculative=27/1000, target=27/1000
AAB: speculative=63/1000, target=63/1000
ABA: speculative=63/500, target=63/500
ABB: speculative=21/250, target=21/250
BAA: speculative=63/500, target=63/500
BAB: speculative=147/500, target=147/500
BBA: speculative=21/125, target=21/125
BBB: speculative=14/125, target=14/125
all 8 sequences: exact equality=ok
```

초기 prefix에서의 블록 출력 길이 확률은 각각 1/2, 1/4, 1/4였다. 승인·거절 이후의 prefix를 유지하지 않거나 보정 대신 목표 분포를 그대로 사용하면 최종 문장 분포를 맞출 수 없다.

{% include viz/bars.html title="블록 한 번이 내는 토큰 수의 확률" data="1토큰:0.5|2토큰:0.25|3토큰:0.25" note="초기 prefix에서 계산한 값. 각각 1/2, 1/4, 1/4" %}

## 승인율이 높아도 빨라진다는 보장은 없다

속도에는 초안 생성 비용, 목표 모델 검증 비용, 보정과 캐시 관리, 배치 크기와 메모리 사용이 함께 들어간다. 초안 길이를 늘리면 앞부분이 거절됐을 때 버리는 계산도 늘어난다. 큰 배치에서 이미 GPU를 충분히 활용하는 경우와 작은 배치의 지연 시간을 줄이는 경우를 같은 조건으로 비교할 수 없다.

단순한 비용 모델에서 매 위치 승인 확률을 같은 상수 α로 가정하면, 길이 K의 초안이 블록당 내는 토큰 수의 기대값은 `1 + α + α² + … + αᴷ`다. 각 위치의 승인 확률이 달라지는 실제 입력에는 그 상수 가정을 그대로 적용하면 안 된다. 또한 이 기대 토큰 수 자체는 시간 단위의 속도 향상이 아니다.

실측할 때는 동일한 목표 모델, 샘플링 옵션, 입력·출력 길이와 동시 요청 조건으로 전체 지연 시간을 비교해야 한다. 초안이 제안한 토큰 수, 실제 승인된 토큰 수, 보너스 포함 출력 수를 구분해 기록한다. 승인율만 공개하면 검증 비용을 판단할 수 없다.

## 적용 전에 맞춰야 할 계약

이 알고리즘의 p와 q는 실제로 샘플링에 사용하는 정규화된 분포다. temperature, top-k, top-p 같은 변환을 적용했다면 승인과 보정에도 그 변환이 반영된 확률을 써야 한다. 같은 토큰 ID가 두 모델에서 같은 사건을 의미하도록 어휘 대응도 필요하다. 토크나이저가 다르면 단순히 ID별 p/q를 계산할 수 없다.

목표 분포 유지와 동일한 난수 시드에서 문장이 글자까지 같은 것은 다른 주장이다. 추측 경로는 다른 수의 난수를 소비할 수 있다. 운영 구현의 수치 오차와 필터링 옵션도 별도로 검증해야 한다.

[MLX-LM의 토큰 생성과 KV cache]({{ '/ai/mlx/mlx-lm/' | relative_url }})를 읽은 뒤에는 실제 모델에서 승인 prefix와 캐시의 길이를 어떻게 맞추는지 확인하면 좋다. 이 글의 코드가 확인한 것은 생성 분포이며 GPU 성능이 아니다.

## 참고

- [Leviathan 외: Fast Inference from Transformers via Speculative Decoding](https://proceedings.mlr.press/v202/leviathan23a.html)
- [Chen 외: Accelerating Large Language Model Decoding with Speculative Sampling](https://arxiv.org/abs/2302.01318)
