# LLM 샘플링 파라미터

글: [top-k, top-p, min-p, 반복 페널티: LLM 샘플링 파라미터를 직접 구현해 비교하기](https://yepark.github.io/ai/using-ai/sampling-parameters/)

Python 3.13.18에서 2026-12-20 실행했다. 표준 라이브러리만 쓴다.

```bash
python3 demo.py
python3 -m unittest -v
```

| 파일 | 내용 |
| --- | --- |
| `sampling.py` | softmax, 반복·빈도·존재 페널티, 온도, top-k, top-p, min-p, 적용 순서, 뽑기 |
| `demo.py` | 가짜 분포 네 가지(확신/고른 분포, 높은 온도, 반복 루프, JSON 따옴표)에 적용해 출력 |
| `test_sampling.py` | 테스트 11개 |

점수표는 손으로 정한 가짜 값이다. 실제 모델의 확률이 아니다.
`demo.py`의 무작위 뽑기 결과는 Python의 `random` 구현에 따라 버전마다 달라질 수 있다.
