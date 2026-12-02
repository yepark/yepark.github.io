# Actuator readiness와 liveness

Spring Boot 4.2.0, Java 대상 21. JDK 21 이상과 Maven이 필요하다.
JDK 27.0.1.1 / Maven 3.9.12에서 2026-12-02 실행했다.

```bash
mvn test package
java -jar target/health-1.0.0.jar
```

서버는 127.0.0.1:8082에서 실행된다. 정상 상태의 readiness/liveness는 200 UP이다.

```bash
curl -i http://127.0.0.1:8082/actuator/health/readiness
curl -i http://127.0.0.1:8082/actuator/health/liveness
```

종료 후 장애 옵션으로 실행한다.

```bash
java -jar target/health-1.0.0.jar --demo.dependency-up=false
```

readiness는 503 DOWN, liveness는 200 UP이다.
HTTP health만 노출하고 details/components를 숨긴다. env/beans/configprops/metrics는 404다.
테스트 3개가 정상/장애 컨텍스트와 공개 범위를 검사한다.
실행 JAR의 loopback HTTP로도 정상/장애를 확인했다.

의존 상태는 시작할 때 Boolean으로 고정하는 시뮬레이션이다.
실제 외부 호출, 제한 시간, 복구 처리는 구현하지 않았다.
상태를 변경하는 공개 HTTP API는 없다. 인증이 없는 로컬 실습 앱이다.
로드 밸런서의 트래픽 차단이나 자동 재시작 설정은 포함하지 않는다.
