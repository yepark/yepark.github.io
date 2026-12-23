# 트랜잭셔널 아웃박스

글: [커밋 뒤에 알림 보내기: @TransactionalEventListener의 함정과 트랜잭셔널 아웃박스](https://yepark.github.io/spring/transactional-outbox/)

Spring Boot 4.2.0, Java 대상 21. JDK 21 이상과 Maven이 필요하다.
JDK 21.0.13.1 / Maven 3.9.11에서 2026-12-23 실행했다. Hibernate 7.4.15, H2 2.5.252.

```bash
mvn test
```

OutboxTest의 테스트 7개:
- @EventListener: 롤백돼도 알림이 나간다
- @TransactionalEventListener: 롤백이면 안 보내고, 커밋이면 보낸다
- @TransactionalEventListener: 알림 서버 실패가 로그로만 남고 호출한 쪽은 성공을 받는다
- 커밋 뒤 리스너에서 그냥 save()하면 반영되지 않고, REQUIRES_NEW면 반영된다
- 아웃박스: 롤백되면 메시지도 남지 않는다
- 아웃박스: 알림 서버가 두 번 실패해도 세 번째 릴레이에서 보낸다
- 아웃박스: 보낸 뒤 기록 전에 멈추면 두 번 보내지고, 받는 쪽이 이벤트 ID로 거른다

`java -jar`로 띄우면 릴레이가 1초마다 돌지만 주문을 만드는 HTTP API는 없다. 동작은 테스트로 확인한다.
H2 메모리 DB를 쓰는 로컬 실습 앱이다.
