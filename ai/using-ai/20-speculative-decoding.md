---
title: "추측 디코딩에서 다음 토큰을 검증하는 법"
description: "작은 모델이 고른 토큰을 큰 모델의 확률로 승인하고, 거절할 때 보정하는 추측 디코딩을 파이썬으로 실행합니다."
parent: AI
study_group: foundations
nav_order: 5
permalink: /ai/using-ai/speculative-decoding/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [AI, LLM, Inference, Python]
---

# 추측 디코딩에서 다음 토큰을 검증하는 법
{: .no_toc }

{% include article-toc.md %}

언어 모델은 다음 토큰을 먼저 정해야 그다음 토큰을 계산할 수 있다. 큰 모델에 한 토큰씩 요청하면 이 계산을 차례로 기다린다. **추측 디코딩**은 계산 비용이 낮은 초안 모델이 여러 토큰을 먼저 만들고, 목표 모델이 그 초안을 한 번에 채점하는 방법이다.

가장 궁금한 건 이 부분이다. 작은 모델이 `A`를 80% 확률로 제안하는데 큰 모델은 `A`를 30%만 골라야 한다면, 제안을 어떻게 받아들여야 할까?

## 토큰 하나를 승인하고 보정하기

목표 모델의 확률을 `p`, 초안 모델의 확률을 `q`라고 하자. 초안 모델이 토큰 하나를 뽑으면 그 토큰을 `min(1, p / q)`의 확률로 승인한다. 위 예에서는 `A`가 제안될 때 `0.3 / 0.8 = 0.375` 확률로 받으므로, 전체 시행 중 `0.8 × 0.375 = 0.3`에서 `A`가 승인된다.

| 토큰 | 목표 확률 `p` | 초안 확률 `q` | 제안됐을 때 승인할 확률 | 전체에서 승인되는 몫 |
| --- | ---: | ---: | ---: | ---: |
| A | 0.3 | 0.8 | 0.375 | 0.3 |
| B | 0.7 | 0.2 | 1 | 0.2 |

이제 목표치 0.7에 비해 `B`가 0.5만큼 모자란다. 거절이 일어났을 때는 토큰별로 부족한 몫인 `max(p - q, 0)`을 가중치로 새 토큰을 뽑는다. 여기서는 부족한 쪽이 `B`뿐이라 거절된 0.5를 모두 `B`에 채운다. 최종 확률은 `A`가 0.3, `B`가 0.7이다.

아래를 `speculation.py`로 저장하고 `python3 speculation.py`를 실행한다. 파이썬 3.9.6에서 같은 확률표로 10만 번 뽑았다.

```python
from collections import Counter
from random import Random

tokens = ("A", "B")
p = (0.3, 0.7)
q = (0.8, 0.2)
repair = tuple(max(target - draft, 0) for target, draft in zip(p, q))
rng = Random(17)

def draw(weights):
    return rng.choices(range(len(tokens)), weights=weights, k=1)[0]

def speculative_step():
    proposal = draw(q)
    acceptance = min(1, p[proposal] / q[proposal])
    if rng.random() < acceptance:
        return proposal, True
    return draw(repair), False

total = 100_000
counts = Counter()
accepted = 0
for _ in range(total):
    result, kept = speculative_step()
    counts[tokens[result]] += 1
    accepted += kept

print("목표 확률:", dict(zip(tokens, p)))
print("승인 비율:", f"{accepted / total:.3f}")
for token in tokens:
    print(token, f"{counts[token] / total:.3f}")
assert all(
    abs(counts[token] / total - target) < 0.01
    for token, target in zip(tokens, p)
)
```

실행 결과다.

```text
목표 확률: {'A': 0.3, 'B': 0.7}
승인 비율: 0.497
A 0.298
B 0.702
```

{: .note }
`random.choices`는 상대 가중치를 받는다. `repair`의 가중치 합이 1이 아니어도, 가중치에 비례해 뽑는다. 초안 확률이 0인 토큰은 초안 모델이 제안하지 않으므로 승인 계산에서 0으로 나누지 않는다.

## 토큰을 여러 개 제안할 때

예제는 한 위치의 확률을 고정했다. 실제 언어 모델에서 다음 토큰의 확률은 앞에 나온 토큰에 따라 바뀐다. 논문의 알고리즘은 초안 모델이 먼저 토큰을 여러 개 만든 다음, 목표 모델이 초안에 나온 각 위치의 확률을 한 번의 순전파로 계산한다. 순전파는 입력을 넣어 모델에서 출력을 얻는 한 차례의 계산이다.

토큰은 앞에서부터 승인한다. 중간 토큰이 거절되면 그 뒤에 쓰인 초안은 버리고 거절된 자리의 보정 토큰을 뽑는다. 뒤의 초안은 거절된 토큰이 앞에 있다고 가정하고 만든 것이기 때문이다. 끝까지 승인했다면 목표 모델에서 다음 토큰도 하나 더 뽑을 수 있다.

{: .warning }
목표 모델과 같다는 말의 범위는 토큰을 뽑는 확률 분포다. 한 번 실행한 문장이 일반 생성과 글자까지 같아야 한다는 뜻은 아니다. 이 글의 실험은 한 위치의 승인을 확인했다. 모델 처리 시간은 측정하지 않았다.

## 정리

- 목표 모델이 초안의 각 토큰을 채점한다.
- 제안된 토큰을 목표 확률과 초안 확률의 비율로 승인한다.
- 거절될 때 부족한 확률을 채우는 분포에서 다시 뽑는다.

[MLX-LM 직접 실행하기]({{ '/ai/mlx/mlx-lm/' | relative_url }})에는 작은 Llama 모델의 토큰 생성 반복과 KV 캐시 예제가 있다. 생성 개선을 비교할 때는 초안 생성과 목표 모델 검증까지 포함해 걸린 시간을 비교한다.

## 참고

- [Leviathan 외, Fast Inference from Transformers via Speculative Decoding](https://proceedings.mlr.press/v202/leviathan23a.html)
- [Chen 외, Accelerating Large Language Model Decoding with Speculative Sampling](https://arxiv.org/abs/2302.01318)
