---
title: MLX
description: "Apple의 배열 계산 라이브러리 MLX 연재입니다. 배열과 지연 평가, 자동 미분과 학습 루프에서 시작해 mlx-lm과 MLX Swift까지 이어서 다룹니다."
parent: iOS
study_group: apple-ai
nav_order: 17
has_children: true
has_toc: false
permalink: /ai/mlx/
adsense_exclude: true
redirect_from:
  - /mlx/
last_modified_at: 2026-12-15
last_modified_date: 2026-12-15
---

# MLX

MLX는 Apple이 만든 배열 계산 라이브러리다. NumPy처럼 배열을 다루면서 Mac의 GPU로 계산하고, 기울기를 자동으로 구해 모델을 학습시킬 수 있다.

같은 숫자 배열도 축을 다르게 해석하면 다른 손실을 만들고, 같은 연산식도 평가 경계를 잘못 잡으면 실행 시간을 잘못 측정한다. 이 연재는 작은 배열의 값과 shape에서 출발해 지연 평가, CPU·GPU 실행 엔진, 자동 미분과 학습 업데이트를 하나의 흐름으로 연결한다.

## 목적에 맞는 길

- **모델 학습이 궁금하다**: [개요](/ai/mlx/what-is-mlx/)와 [배열](/ai/mlx/array/)을 읽고 [학습 루프](/ai/mlx/training-loop/), [작은 신경망](/ai/mlx/neural-network/)으로 간다. Python 기본 문법만 알면 된다.
- **언어 모델이 글을 만드는 과정이 궁금하다**: [작은 신경망](/ai/mlx/neural-network/) 다음에 [mlx-lm](/ai/mlx/mlx-lm/)을 읽는다.
- **속도를 재거나 내부를 보고 싶다**: [지연 평가](/ai/mlx/lazy-evaluation/)를 먼저 읽는다. 계산이 실제로 언제 일어나는지 모르면 시간을 잘못 재게 된다. 그다음이 [실행 엔진 소스](/ai/mlx/source-walkthrough/)다.
- **iOS·macOS 앱에 넣고 싶다**: Python 예제를 Swift로 옮긴 [MLX Swift](/ai/mlx/mlx-swift/)를 본다.

패키지를 실행한 결과와 개발 브랜치의 소스를 분석한 내용은 글마다 기준 버전을 나눠 적었다.

[자동 미분과 학습 루프]({{ '/ai/mlx/training-loop/' | relative_url }})에서는 작은 선형 모델을 실제로 학습한다. 첫 손실과 기울기를 손으로 계산한 뒤 실행 결과와 대조하고, 파라미터 저장·복원까지 연결한다.

{% include series-list.html %}

## 재현 자료

[검증 스크립트]({{ '/assets/examples/mlx/reproduce.py' | relative_url }})는 배열 연산, 자동 미분, CPU/GPU 결과 비교와 측정 구간을 포함한다. 본문에 기록한 숫자는 특정 장치와 실행 조건의 관찰값이며 일반적인 성능 보증이 아니다.
