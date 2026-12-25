---
title: "BPE 토크나이저를 직접 만들기"
description: "파이썬으로 바이트 기반 BPE를 구현해 병합 표가 한 단계씩 자라는 과정, 토큰 번호 왕복, 처음 보는 문자 처리와 흔한 실수를 직접 실행한 출력으로 확인합니다."
parent: AI
study_group: foundations
nav_order: 3
permalink: /ai/using-ai/bpe/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
seo:
  type: BlogPosting
tags: [AI, Tokenization, BPE, Python]
---

# BPE 토크나이저를 직접 만들기
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/d67bd50f-4801-492a-92f1-0702bef9ea1b/artifact/0989a2f6-fb64-4eac-b0c1-f741171fe0fb" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 19분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

`banana`는 UTF-8로 6바이트다. 파이썬으로 만든 토크나이저에 넣었더니 `ban`과 `ana` 두 조각이 나왔다. `banana`를 통째로 외운 게 아니라, 연습에 쓴 단어에서 자주 붙어 나온 조각을 합친 결과다.

BPE(Byte Pair Encoding)는 이 합치기 규칙을 배우는 방법이다. 여기서는 글을 UTF-8 바이트로 나누고, 이웃한 조각을 가장 자주 붙어 나온 순서대로 합친다. 글자 중간에서 토큰이 끊겨도 마지막에 모든 바이트를 이어 붙이면 원문이 돌아온다.

## 세 번 합치기

아래 코드를 `bpe.py`로 저장하고 `python3 bpe.py`로 실행한다. 이 글의 예제는 [전체 소스 다운로드]({{ '/assets/examples/ai/bpe.zip' | relative_url }})로도 받을 수 있다. 파이썬 3.9.6에서 처음 작성했고, 2026-12-17에 Python 3.11.18, 3.12.3, 3.13.18에서 다시 실행해 세 버전 모두 같은 출력을 확인했다. 표준 라이브러리만 쓴다.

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

## 한글을 섞으면 병합 표가 어떻게 자라나

`bpe_steps.py`는 같은 규칙으로 영어 세 단어에 `바나나`, `바나나`, `바나나우유`, `나비`를 더해 여덟 번 병합한다. 단계마다 합친 쌍과 횟수, 새 토큰, 어휘 크기, 말뭉치 전체 토큰 수를 출력한다. 완성된 UTF-8 글자가 아닌 토큰은 16진수 바이트로 적었다.

```text
시작: 어휘 256개, 말뭉치 58토큰
단계 | 합친 쌍 | 횟수 | 새 토큰 | 어휘 | 말뭉치 토큰
1 | 82 + 98 | 7 | 82 98 | 257 | 51
2 | eb + 82 98 | 7 | '나' | 258 | 44
3 | 'a' + 'n' | 6 | 'an' | 259 | 38
4 | 'an' + 'a' | 3 | 'ana' | 260 | 35
5 | 'b' + 'an' | 3 | 'ban' | 261 | 32
6 | 94 + '나' | 3 | 94 eb 82 98 | 262 | 29
7 | 94 eb 82 98 + '나' | 3 | 94 eb 82 98 eb 82 98 | 263 | 26
8 | b0 + 94 eb 82 98 eb 82 98 | 3 | b0 94 eb 82 98 eb 82 98 | 264 | 23
```

| 단계 | 일어난 일 | 말뭉치 토큰 |
| --- | --- | --- |
| 시작 | 바이트 256개가 어휘의 전부다 | 58 |
| 1~2 | `나`(`eb 82 98`)가 7번 나와 가장 먼저 한 토큰이 된다. 3바이트 글자라 병합 두 번이 필요하다 | 44 |
| 3~5 | 영어 쪽 `an`, `ana`, `ban`이 앞의 예제와 같은 순서로 생긴다 | 32 |
| 6~8 | 글자 경계를 넘어 `바`의 뒤 두 바이트와 `나나`가 붙는다 | 23 |
{: .compare}

병합 한 번마다 어휘는 정확히 하나씩 늘고, 말뭉치는 그 쌍이 나온 횟수만큼 줄었다. 1단계는 7회였으니 58에서 51이 됐다. 어휘를 키우는 대가로 같은 글을 더 적은 토큰으로 쓰는 것이 BPE의 거래다.

6단계부터는 횟수가 모두 3회로 같았다. `eb`+`b0`, `b0`+`94`, `94`+`나`, `나`+`나`가 동점이었고, 바이트 순서로 가장 앞선 `0x94`로 시작하는 쌍이 뽑혔다. 그 결과 8단계가 끝나도 `바나나`는 `eb`와 `b0 94 eb 82 98 eb 82 98` 두 토큰으로 남는다. `바`라는 글자 하나가 두 토큰에 걸쳐 쪼개진 것이다. 바이트 BPE의 토큰은 완성된 글자라는 보장이 없다.

{: .note }
앞의 질문대로 처음 예제에 `바나나`만 두 번 더 넣고 돌려 보면 1단계는 여전히 `a`+`n`(6회)이다. 2단계에서 `82`+`98`(4회), 3단계에서 `eb`+`82 98`이 합쳐져 `나`가 완성된다.

`train`이 병합 하나를 고를 때 동점을 가르는 순서는 이렇다.

1. **쌍 세기** 모든 단어에서 이웃한 조각 쌍의 횟수를 센다
2. **가장 많은 횟수 찾기** 6단계에서는 3회짜리 쌍이 넷이었다
3. **동점인가?**
   - 아니오: 그 쌍을 고른다
   - 예: 바이트 순서로 가장 앞선 쌍을 고른다. 6단계는 `0x94`로 시작하는 쌍
4. **결과** 고른 쌍이 글자 경계를 넘어도 그대로 합친다
{: .logic-flow data-title="동점일 때 병합을 고르는 흐름"}

## 토큰 번호를 붙여 왕복하기

모델은 바이트 조각이 아니라 정수를 받는다. `bpe_steps.py`는 0~255번에 바이트 하나씩을, 256번부터는 병합 순서대로 새 토큰을 둔다. 인코딩한 번호를 다시 바이트로 바꾸고 `join`한 뒤 한 번 `decode`해 원문과 비교했다.

```text
'banana': 6바이트 → 2토큰 [260, 259]
  조각 ["'ban'", "'ana'"]
  복원 'banana' 같음=True
'바나나우유': 15바이트 → 8토큰 [235, 263, 236, 154, 176, 236, 156, 160]
  조각 ['eb', 'b0 94 eb 82 98 eb 82 98', 'ec', '9a', 'b0', 'ec', '9c', 'a0']
  복원 '바나나우유' 같음=True
'나비 바나나': 16바이트 → 7토큰 [257, 235, 185, 132, 32, 235, 263]
  조각 ["'나'", 'eb', 'b9', '84', "' '", 'eb', 'b0 94 eb 82 98 eb 82 98']
  복원 '나비 바나나' 같음=True
'🍌 바나나!': 15바이트 → 8토큰 [240, 159, 141, 140, 32, 235, 263, 33]
  조각 ['f0', '9f', '8d', '8c', "' '", 'eb', 'b0 94 eb 82 98 eb 82 98', "'!'"]
  복원 '🍌 바나나!' 같음=True
```

네 입력 모두 원문과 같게 돌아왔다. 번호 257은 2단계에서 생긴 `나`, 263은 8단계에서 생긴 긴 조각이다. `우유`는 학습 말뭉치에 한 번만 나와 병합 표에 들지 못했기 때문에 6바이트가 그대로 6토큰이 됐다. 학습 데이터에 자주 나온 글일수록 토큰이 적게 든다는 뜻이고, 같은 문장이라도 토크나이저를 학습한 데이터에 따라 토큰 수가 달라지는 이유다.

## 처음 보는 문자

학습에 한 번도 나오지 않은 문자를 넣으면 이렇게 된다.

```text
'é': UTF-8 c3 a9 → 2토큰, 복원 'é'
'가': UTF-8 ea b0 80 → 3토큰, 복원 '가'
'🍌': UTF-8 f0 9f 8d 8c → 4토큰, 복원 '🍌'
```

세 문자 모두 UTF-8 바이트 수만큼 토큰이 나왔고 원문으로 돌아왔다. `가`에도 `b0` 바이트가 있지만 병합 표에 `ea`+`b0` 쌍이 없어서 합쳐지지 않았다. 어휘의 0~255번이 모든 바이트를 덮고 있으니 "모르는 문자" 토큰이 따로 필요 없다. 대신 처음 보는 문자는 토큰을 많이 쓴다.

## 흔한 실수

`bpe_mistakes.py`가 아래 네 가지를 실제로 실행한다.

```text
[1] 토큰마다 decode
  UnicodeDecodeError: unexpected end of data
  errors='replace' → '���나나 ����'
  join 뒤 한 번 decode → '바나나 🍌'

[2] 동점 처리를 정하지 않음 (Counter.most_common)
  ['ab', 'cd'] → 첫 병합 (b'a', b'b')
  ['cd', 'ab'] → 첫 병합 (b'c', b'd')
  bpe.py 규칙 ['ab', 'cd'] → 첫 병합 (b'a', b'b')
  bpe.py 규칙 ['cd', 'ab'] → 첫 병합 (b'a', b'b')

[3] 글자 단위 어휘
  어휘 ['a', 'b', 'd', 'n', '나', '바']
  '바나나': 어휘에 없는 글자 []
  '바나나우유': 어휘에 없는 글자 ['우', '유']
  바이트 단위 '바나나우유' → 8토큰, 빠진 글자 없음

[4] 겹치는 쌍
  'aaa'에서 센 (a, a) = 2회, 실제 합친 결과 = [b'aa', b'a']
```

| 실수 | 실행 결과 | 대신 할 일 |
| --- | --- | --- |
| 토큰마다 따로 `decode`한다 | 첫 토큰 `eb`에서 `UnicodeDecodeError`. `errors="replace"`를 주면 오류 대신 `�`가 7개 섞인다 | 바이트를 모두 `join`한 뒤 한 번만 `decode`한다 |
| 동점일 때 고르는 기준을 정하지 않는다 | `Counter.most_common`은 먼저 센 쌍을 골라, 단어 순서만 바꿔도 첫 병합이 `a`+`b`에서 `c`+`d`로 바뀐다 | 바이트 순서처럼 입력 순서와 무관한 기준을 고정한다 |
| 글자 단위 어휘로 시작한다 | 학습에 없던 `우`, `유`를 표현할 토큰이 없다 | 바이트 256개로 시작한다. 같은 입력이 8토큰으로 빠짐없이 인코딩됐다 |
| 센 횟수만큼 토큰이 줄어든다고 계산한다 | `aaa`에서 `a`+`a`를 2회로 세지만 합치면 `aa`, `a`로 한 번만 줄어든다 | 횟수는 쌍을 고르는 데만 쓰고, 토큰 수는 합친 뒤 다시 센다 |
{: .compare}

동점 처리는 사소해 보이지만, 학습할 때마다 병합 표가 달라지면 같은 문장이 다른 토큰 번호로 바뀐다. 한 번 배포한 토크나이저의 번호가 달라지면 그 번호로 학습한 모델과 맞지 않게 된다.

## 정리

- BPE는 학습 데이터에서 가장 자주 붙어 나온 이웃 쌍을 하나씩 합쳐 병합 표를 만든다. 병합 한 번에 어휘가 하나 늘고 말뭉치 토큰은 그 쌍의 횟수만큼 줄었다(58에서 8번 병합 후 23).
- 새 입력에는 횟수가 아니라 학습 때 얻은 순서대로 병합을 적용한다.
- 0~255번을 바이트로 두면 처음 보는 `é`, `가`, `🍌`도 바이트 수만큼의 토큰으로 인코딩되고 원문으로 돌아온다.
- 바이트 BPE의 토큰은 완성된 글자가 아닐 수 있다. 이 실행에서도 `바`가 두 토큰에 걸쳐 쪼개졌으니 복원은 `join` 뒤 한 번만 `decode`한다.
- 동점 처리 규칙을 고정하지 않으면 입력 순서에 따라 병합 표가 달라진다.
{: .summary}

[컨텍스트 엔지니어링]({{ '/ai/using-ai/context-engineering/' | relative_url }})에서는 실제 모델별 토큰 수를 비교한다. [추측 디코딩]({{ '/ai/using-ai/speculative-decoding/' | relative_url }})에서는 모델이 다음 토큰을 고르는 횟수를 줄이는 방법을 실험한다.

## 실습 소스

[전체 소스 다운로드]({{ '/assets/examples/ai/bpe.zip' | relative_url }})를 풀고 `bpe` 폴더에서 실행한다. 외부 패키지가 필요 없다.

- [bpe.py]({{ '/assets/examples/ai/bpe/bpe.py' | relative_url }}): 첫 예제, 영어 단어 세 개로 세 번 병합
- [bpe_steps.py]({{ '/assets/examples/ai/bpe/bpe_steps.py' | relative_url }}): 한글을 섞은 병합 표, 토큰 번호 왕복, 처음 보는 문자
- [bpe_mistakes.py]({{ '/assets/examples/ai/bpe/bpe_mistakes.py' | relative_url }}): 흔한 실수 네 가지. `bpe_steps.py`와 같은 폴더에 둔다

## 참고

- [Sennrich 외, Neural Machine Translation of Rare Words with Subword Units](https://aclanthology.org/P16-1162/)
- [OpenAI tiktoken의 교육용 BPE 구현](https://github.com/openai/tiktoken/blob/main/tiktoken/_educational.py)
