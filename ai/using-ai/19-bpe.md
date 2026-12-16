---
title: "BPE 토크나이저를 직접 만들기"
description: "파이썬으로 바이트 기반 BPE를 구현해 자주 붙는 바이트를 합치고, 처음 보는 한글도 원문으로 복원합니다."
parent: AI
study_group: foundations
nav_order: 3
permalink: /ai/using-ai/bpe/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [AI, Tokenization, BPE, Python]
---

# BPE 토크나이저를 직접 만들기
{: .no_toc }

{% include article-toc.md %}

`banana`는 UTF-8로 6바이트다. 파이썬으로 만든 토크나이저에 넣었더니 `ban`과 `ana` 두 조각이 나왔다. `banana`를 통째로 외운 게 아니라, 연습에 쓴 단어에서 자주 붙어 나온 조각을 합친 결과다.

BPE(Byte Pair Encoding)는 이 합치기 규칙을 배우는 방법이다. 여기서는 글을 UTF-8 바이트로 나누고, 이웃한 조각을 가장 자주 붙어 나온 순서대로 합친다. 글자 중간에서 토큰이 끊겨도 마지막에 모든 바이트를 이어 붙이면 원문이 돌아온다.

## 세 번 합치기

아래 코드를 `bpe.py`로 저장하고 `python3 bpe.py`로 실행한다. 파이썬 3.9.6에서 표준 라이브러리만 사용했다.

```python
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
```

실행 결과다.

```text
병합 1: (b'a', b'n') (6회)
병합 2: (b'an', b'a') (3회)
병합 3: (b'b', b'an') (3회)
banana: 6바이트 → 2토큰 [b'ban', b'ana']
복원: banana
bandana: 7바이트 → 3토큰 [b'ban', b'd', b'ana']
복원: bandana
바나나: 9바이트 → 9토큰 [b'\xeb', b'\xb0', b'\x94', b'\xeb', b'\x82', b'\x98', b'\xeb', b'\x82', b'\x98']
복원: 바나나
```

첫 번째 `banana`에서 `a` 다음에 `n`이 두 번 나온다. 두 번째 `banana`와 `bandana`에도 각각 두 번 나와 합계가 6이다. 합친 뒤에는 `banana` 한 단어가 `b`, `an`, `an`, `a`로 바뀐다. 다음 차례는 이 새 목록에서 이웃한 쌍을 다시 센다. 횟수가 같으면 이 예제는 바이트 순서로 앞선 쌍을 고른다.

`train`이 병합 목록을 만드는 순서는 이렇다.

1. **바이트로 나누기** 단어마다 UTF-8 바이트 조각 목록으로 시작한다
2. **쌍 세기** 모든 단어에서 이웃한 조각 쌍이 몇 번 나오는지 센다
3. **센 쌍이 있나?**
   - 아니오: 병합을 멈춘다
   - 예: 가장 많이 나온 쌍을 고른다. 횟수가 같으면 바이트 순서로 앞선 쌍
4. **병합** 고른 쌍을 병합 목록에 넣고 모든 단어에서 합친다
5. **정한 횟수를 채웠나?**
   - 아니오: 합친 새 목록에서 2단계로 돌아간다
   - 예: 병합 목록을 돌려준다
{: .logic-flow data-title="train이 병합 규칙을 배우는 흐름"}

## 학습할 때는 횟수, 쓸 때는 순서

`train`은 연습에 쓴 단어에서 병합 목록을 만든다. `encode`는 그 목록을 받아 새 입력에 적용한다. 입력에 붙일 수 있는 쌍이 여럿이면 학습 때 먼저 얻은 쌍을 고른다. `bandana`는 가운데 `d`가 따로 남지만, 앞뒤의 `ban`과 `ana`는 그대로 쓴다.

`encode`가 새 입력을 나누는 순서는 이렇다.

1. **바이트로 나누기** 입력을 UTF-8 바이트 조각으로 나눈다
2. **병합 목록에 있는 이웃 쌍이 있나?**
   - 예: 학습 때 먼저 얻은 쌍을 골라 합치고 2단계를 다시 확인한다
   - 아니오: 지금 조각들을 토큰으로 돌려준다
3. **복원** 바이트부터 `join`으로 합치고 마지막에 한 번만 `decode`하면 원문이 돌아온다
{: .logic-flow data-title="encode가 병합 순서를 적용하는 흐름"}

{: .note }
코드는 중간 결과를 확인하기 위해 토큰의 바이트 조각을 출력한다. 실제 토크나이저는 조각마다 고정된 토큰 번호를 붙여 모델에 넘긴다. `tiktoken`의 교육용 구현도 병합 순위를 보관하며, 입력을 정규식으로 나누는 단계와 토큰 번호 변환이 추가된다.

## 한글에 쓸 병합이 없어도 복원하는 이유

실험에 쓴 연습 단어 세 개는 모두 영어다. 그래서 `바나나`에 적용할 병합 규칙은 없었다. 그래도 처음에 UTF-8의 각 바이트를 토큰처럼 다루므로 9개 바이트를 그대로 보관한다. 토큰 하나씩 문자열로 바꾸면 `b'\xeb'`처럼 완성되지 않은 UTF-8 조각이 나온다. 코드에서 `join`으로 바이트부터 합치고 마지막에 한 번만 `decode`한 이유다.

{: .question }
`train`에 `바나나`를 두 번 더 넣고 병합 횟수를 늘리면, 어떤 조각부터 합쳐질까? 실험 전에 UTF-8 바이트 배열에서 반복되는 이웃 쌍을 세어 보자.

## 정리

BPE는 연습 데이터에서 자주 붙는 쌍을 합쳐 새 조각을 만든다. 새 입력에는 미리 정한 병합 순서를 적용한다. 바이트로 시작하면 병합 목록에 없는 문자도 바이트 조각으로 보관하고 원문으로 복원할 수 있다.

[컨텍스트 엔지니어링]({{ '/ai/using-ai/context-engineering/' | relative_url }})에서는 실제 모델별 토큰 수를 비교한다. [추측 디코딩]({{ '/ai/using-ai/speculative-decoding/' | relative_url }})에서는 모델이 다음 토큰을 고르는 횟수를 줄이는 방법을 실험한다.

## 참고

- [Sennrich 외, Neural Machine Translation of Rare Words with Subword Units](https://aclanthology.org/P16-1162/)
- [OpenAI tiktoken의 교육용 BPE 구현](https://github.com/openai/tiktoken/blob/main/tiktoken/_educational.py)
