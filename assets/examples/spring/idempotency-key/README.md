# Idempotency-Key로 재시도에 안전한 POST

글: [Idempotency-Key로 재시도해도 주문이 한 번만 생기는 POST API 만들기](https://yepark.github.io/spring/idempotency-key/)

Spring Boot 4.2.0, Java 대상 21. JDK 21 이상과 Maven이 필요하다.
JDK 21.0.13.1 / Maven 3.9.11에서 2026-12-19 실행했다. Hibernate 7.4.15, H2 2.5.252.

```bash
mvn test package
java -jar target/idempotency-key-1.0.0.jar
```

서버는 127.0.0.1:8084에서 실행된다.

```bash
K='Idempotency-Key: "5b0e7d2a-2f4c-4c71-9a63-0d1f6e0c8b11"'
curl -i -X POST http://127.0.0.1:8084/orders -H 'Content-Type: application/json' -H "$K" \
  -d '{"item":"원두 1kg","quantity":1}'
```

같은 키로 다시 보내면 첫 응답과 `Idempotency-Replayed: true`, 수량을 바꿔 보내면 422, 키 없이 보내면 400이다.
`/plain-orders`는 키를 받지 않는 비교용 API다.

테스트 7개:
- IdempotencyHttpTest: 키 없는 API의 중복 주문, 같은 키 재전송, 다른 내용 422, 키 없음 400
- IdempotencyServiceTest: 동시 요청 409, 실패 후 같은 키 재시도, 보관 기간 정리

H2 메모리 DB를 쓰는 로컬 실습 앱이다. 인증이 없다.
