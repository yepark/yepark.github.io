#!/usr/bin/env bash
# 장면을 렌더해 assets/videos/ 에 mp4와 포스터 jpg를 둔다. manim 0.22 (PyPI), ffmpeg 필요.
set -eu
cd "$(dirname "$0")"
out=../../assets/videos
mkdir -p "$out"
render() { # 파일 장면 결과이름 포스터시각(초)
  manim render -r 960,540 --fps 30 --disable_caching -o "$3" "$1" "$2" >/dev/null
  src=$(find media/videos -name "$3.mp4" | head -1)
  ffmpeg -y -loglevel error -i "$src" -c:v libx264 -preset slow -crf 30 -pix_fmt yuv420p \
    -movflags +faststart -an "$out/$3.mp4"
  ffmpeg -y -loglevel error -ss "$4" -i "$out/$3.mp4" -frames:v 1 -update 1 -q:v 4 "$out/$3.jpg"
}
render embedding_cosine.py CosineVsLength embedding-cosine 7.5
render sampling_temperature.py TemperatureTopPMinP sampling-temperature 8.0
render speculative_residual.py SpeculativeResidual speculative-residual 8.5
ls -l "$out"
