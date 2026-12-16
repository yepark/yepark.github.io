# @Version 낙관적 락

Spring Boot 4.2.0, Java 대상 21. JDK 21 이상과 Maven이 필요하다.
JDK 21.0.13.1 / Maven 3.9.11에서 2026-12-17 실행했다. Hibernate 7.4.15, H2 2.5.252.

```bash
mvn test package
java -jar target/optimistic-lock-1.0.0.jar
```

서버는 127.0.0.1:8083에서 실행되고, 시작할 때 할 일 1번을 만든다.

```bash
curl -i http://127.0.0.1:8083/todos/1
curl -i -X PUT -H 'Content-Type: application/json' -H 'If-Match: "0"' \
  -d '{"title":"장보기","done":true}' http://127.0.0.1:8083/todos/1
```

같은 If-Match "0"으로 다시 보내면 412, If-Match 없이 보내면 428이다.

테스트 5개:
- RaceTest: @Version이 없으면 먼저 커밋한 수정이 사라지고, 있으면 나중 커밋이 실패한다.
- OverwriteVersionTest: 영속 엔티티에 클라이언트 version을 덮어써도 충돌을 못 잡는다. 직접 비교하면 잡는다.
- HttpTest: ETag와 If-Match로 200, 412, 428을 확인한다.

H2 메모리 DB를 쓰는 로컬 실습 앱이다. 인증이 없다.
