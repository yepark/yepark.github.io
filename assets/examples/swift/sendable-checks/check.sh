#!/bin/sh
# 사용법: sh check.sh capture.swift
# 같은 파일을 세 가지 설정으로 컴파일해 경고와 오류를 비교한다.
for mode in "-swift-version 5" "-swift-version 5 -strict-concurrency=complete" "-swift-version 6"; do
    echo "== $mode"
    # shellcheck disable=SC2086
    swiftc $mode -parse-as-library -c "$1" -o /dev/null
    echo "종료 코드 $?"
done
