# Flyway 실패 재현 실습

Spring Boot 4.2.0(Flyway는 Boot가 관리하는 버전), H2 2.5.252, JDK 21.0.13.1에서 확인했다.
`src/main/resources/db/migration`에는 마지막 상태(V1, V1_5, V2, 고친 V3)가 들어 있다. 글의 순서대로 재현하려면 V1·V2만 두고 시작한 뒤 파일을 하나씩 더한다.

```sh
mvn -q package
java -jar target/flyway-demo-0.0.1.jar                                   # 순서가 어긋난 V1_5가 있으면 검증 실패
java -jar target/flyway-demo-0.0.1.jar --spring.flyway.out-of-order=true # V1_5를 늦게 적용
java -jar target/flyway-demo-0.0.1.jar --spring.flyway.out-of-order=true --demo.repair=true   # 실패 기록을 지우고 다시 migrate
```

`RepairConfig`는 `demo.repair=true`일 때만 `repair()`를 부르는 실습용 설정이다. 운영 시작 경로에 자동 repair를 넣지 않는다.
`data/` 폴더를 지우면 처음부터 다시 할 수 있다.
