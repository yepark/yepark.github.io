#!/bin/sh
# -parameters 없이 컴파일하면 4번 실험의 "매개변수 이름으로 고르기"가 어떻게 되는지 본다.
set -e
mvn -q dependency:build-classpath -Dmdep.outputFile=target/cp.txt
mkdir -p target/no-params
javac -encoding UTF-8 -d target/no-params -cp "$(cat target/cp.txt)" src/main/java/com/example/ioc/Experiments.java
cp src/main/resources/logback.xml target/no-params/
java -Dstdout.encoding=UTF-8 -cp "target/no-params:$(cat target/cp.txt)" com.example.ioc.Experiments 2>&1 | sed -n '/== 4/,/^Caused by/p' | grep -v '^\s*at '
