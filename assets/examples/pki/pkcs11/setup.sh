#!/bin/sh
# SoftHSM 토큰을 이 폴더 안에 만든다. 학습용 PIN이며 실제 토큰에 쓰지 않는다.
set -e
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$here/tokens"
cat > "$here/softhsm2.conf" <<CONF
directories.tokendir = $here/tokens
objectstore.backend = file
log.level = ERROR
CONF
export SOFTHSM2_CONF="$here/softhsm2.conf"
softhsm2-util --init-token --free --label demo --so-pin 1111 --pin 2222
softhsm2-util --show-slots | grep -E 'Slot [0-9]|Label:|Initialized:' | head -6
