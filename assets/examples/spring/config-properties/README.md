# 설정 바인딩 실습

Spring Boot 4.2.0, Maven 3.9.11, JDK 21.0.13.1에서 확인했다.

```sh
mvn -q package
java -jar target/config-demo-0.0.1.jar
java -jar target/config-demo-0.0.1.jar --notes.max-retires=9                        # 오타 키 → 시작 실패
java -jar target/config-demo-0.0.1.jar --notes.timeout=0s                           # 0초 → 시작 실패
java -jar target/config-demo-0.0.1.jar --spring.config.location=classpath:/only-timeout.yml   # 값 빠짐 → 시작 실패
```

`ConfigDemo.java`는 글 끝의 엄격한 버전(ignoreUnknownFields = false, @DurationMin, Integer)이다.
검증 메시지의 언어는 JVM 기본 로케일을 따른다.
