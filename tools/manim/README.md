# 글 속 Manim 영상

글의 수식·수치를 움직여 보여 주는 짧은 영상의 소스다. 결과물은 `assets/videos/`에 mp4(H.264, 소리 없음)와 포스터 jpg로 들어가고, 글에서는 `{% include viz/video.html name="..." %}`로 넣는다.

- manim 0.22.1(PyPI), Python 3.13, ffmpeg. LaTeX 없이 `Text`만 쓴다(한글 글꼴 Noto Sans CJK KR).
- 화면의 숫자는 글의 예제 코드나 numpy로 그 자리에서 계산한다. 글에 없는 값은 넣지 않는다.
- 영상의 숫자와 결론은 본문에도 글로 적는다.

```bash
python3 -m venv venv && ./venv/bin/pip install manim
PATH=$PWD/venv/bin:$PATH ./render.sh
```

| 장면 | 글 |
| --- | --- |
| `embedding_cosine.py` | /ai/using-ai/embedding/ |
| `sampling_temperature.py` | /ai/using-ai/sampling-parameters/ |
| `speculative_residual.py` | /ai/using-ai/speculative-decoding/ |
