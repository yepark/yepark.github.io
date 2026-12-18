#!/usr/bin/env bash
# 업로드 키를 만들어 지문을 읽고, assetlinks.json을 만들어 네 가지 호스팅 상태를 검사한다.
set -euo pipefail
cd "$(dirname "$0")"
WORK=build
rm -rf "$WORK" && mkdir -p "$WORK"

echo "== 1. 업로드 키 만들기 (keytool)"
keytool -genkeypair -keystore "$WORK/upload.jks" -alias upload -keyalg RSA -keysize 2048 \
  -validity 10000 -storepass demo-pass -keypass demo-pass \
  -dname "CN=Demo, O=Example, C=KR" -noprompt 2>/dev/null
UPLOAD=$(keytool -list -v -keystore "$WORK/upload.jks" -alias upload -storepass demo-pass 2>/dev/null \
  | awk '/SHA256:/ {print $2}')
echo "업로드 키 SHA-256: $UPLOAD"

echo "== 2. Play가 앱 서명에 쓰는 키를 흉내 내는 두 번째 키"
keytool -genkeypair -keystore "$WORK/play.jks" -alias play -keyalg RSA -keysize 2048 \
  -validity 10000 -storepass demo-pass -keypass demo-pass \
  -dname "CN=Play Signing Demo, O=Example, C=KR" -noprompt 2>/dev/null
PLAY=$(keytool -list -v -keystore "$WORK/play.jks" -alias play -storepass demo-pass 2>/dev/null \
  | awk '/SHA256:/ {print $2}')
echo "앱 서명 키 SHA-256: $PLAY"

echo "== 3. 업로드 키 지문만 넣은 assetlinks.json"
node assetlinks.mjs generate com.example.notes "$UPLOAD" | tee "$WORK/assetlinks.json"

node assetlinks.mjs generate com.example.notes "$UPLOAD" "$PLAY" > "$WORK/assetlinks-both.json"

echo "== 4. 호스팅 상태별 검사"
node demo-server.mjs "$WORK/assetlinks.json" "$WORK/assetlinks-both.json" "$UPLOAD" "$PLAY"
