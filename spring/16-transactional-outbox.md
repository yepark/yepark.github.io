---
title: "커밋 뒤에 알림 보내기: @TransactionalEventListener의 함정과 트랜잭셔널 아웃박스"
description: "주문 저장과 알림 전송을 묶을 때 @EventListener는 롤백된 주문에도 알림을 보내고, @TransactionalEventListener는 알림 실패를 조용히 삼키며, 커밋 뒤 리스너의 저장은 반영되지 않는 것을 Spring Boot 테스트로 재현하고, 아웃박스 테이블과 릴레이로 재시도와 중복 처리까지 만드는 과정을 정리합니다."
parent: "Spring"
study_group: data
nav_order: 16
permalink: /spring/transactional-outbox/
date: 2026-12-23
first_written: 2026-12-23
last_modified_at: 2026-12-23
last_modified_date: 2026-12-23
seo:
  type: BlogPosting
tags: [Spring, Transaction, Event, Outbox, JPA]
---

# 커밋 뒤에 알림 보내기: @TransactionalEventListener의 함정과 트랜잭셔널 아웃박스
{: .no_toc }

{% include article-toc.md %}

주문이 저장되면 고객에게 "주문이 접수됐어요" 알림을 보내야 한다. 가장 쉬운 방법은 주문을 저장하는 메서드 끝에서 알림 서버를 부르는 것이다. 그런데 주문 저장은 데이터베이스 트랜잭션 안에 있고, 알림 서버는 그 바깥에 있다. 둘은 함께 성공하거나 함께 실패하지 않는다.

- 알림을 보낸 뒤에 트랜잭션이 롤백되면, 없는 주문에 대한 알림이 이미 나갔다.
- 커밋한 뒤에 알림을 보내다 실패하면, 주문은 있는데 알림은 없다.

이 글은 Spring의 이벤트로 두 문제를 차례로 재현한다. `@EventListener`, `@TransactionalEventListener`가 각각 어디서 깨지는지 테스트로 확인한 뒤, 주문과 "보낼 메시지"를 같은 트랜잭션에 저장하는 **트랜잭셔널 아웃박스**로 재시도와 중복 처리까지 만든다.

## 예제를 실행한다

[outbox 전체 소스 다운로드](/assets/examples/spring/outbox.zip)를 풀고 `outbox` 폴더에서 실행한다. Spring Boot 4.2.0(Hibernate 7.4.15, H2 2.5.252), Maven 3.9.11, JDK 21.0.13.1에서 확인했다.

```bash
mvn test
```

| 파일 | 내용 |
| --- | --- |
| `OrderService` | 방식마다 주문을 저장하고 이벤트를 발행하거나 아웃박스에 쓰는 메서드 |
| `Listeners` | `@EventListener` 하나와 `@TransactionalEventListener` 세 개 |
| `NotificationGateway` | 알림 서버 흉내. 실패를 지시할 수 있고, 이벤트 ID로 중복을 걸러 처리 건수를 센다 |
| `OutboxEvent`, `OutboxRelay` | 아웃박스 테이블과, 쌓인 메시지를 보내고 기록하는 릴레이 |
| `OutboxTest` | 아래 결과를 찍는 테스트 7개 |
{: .compare}

`OrderService`의 메서드는 `failAfterPublish`가 `true`면 이벤트를 발행한 **뒤에** "재고가 부족합니다" 예외를 던진다. 저장과 발행은 끝났지만 트랜잭션은 롤백되는 상황이다.

## @EventListener: 롤백된 주문에도 알림이 나간다

```java
@EventListener
void plain(Events.PlacedForPlainListener e) {
	gateway.send("plain-" + e.orderId(), "주문 " + e.orderId() + " 접수: " + e.item());
}
```

`@EventListener`는 `publishEvent()`를 부른 그 자리에서, 같은 스레드로 바로 실행된다. 트랜잭션이 끝날 때까지 기다리지 않는다.

```text
[@EventListener, 롤백] 주문 0건, 알림 전송 1번
```

주문은 롤백되어 없는데 알림은 나갔다. 고객은 존재하지 않는 주문 번호로 알림을 받는다. 이벤트로 코드를 나눠도, 리스너가 트랜잭션 안에서 바깥 시스템을 부르는 것은 메서드 끝에서 직접 부르는 것과 다르지 않다.

## @TransactionalEventListener: 커밋된 뒤에만 실행된다

```java
@TransactionalEventListener
void afterCommit(Events.PlacedForAfterCommit e) {
	gateway.send("after-" + e.orderId(), "주문 " + e.orderId() + " 접수: " + e.item());
}
```

Spring 문서에 따르면 `@TransactionalEventListener`는 기본으로 트랜잭션의 커밋 단계에 묶인다. 단계는 `BEFORE_COMMIT`, `AFTER_COMMIT`(기본값), `AFTER_ROLLBACK`, 그리고 커밋과 롤백을 모두 포함하는 `AFTER_COMPLETION`이 있다. 진행 중인 트랜잭션이 없으면 리스너는 아예 실행되지 않고, `fallbackExecution = true`로 바꿔야 실행된다.

```text
[AFTER_COMMIT, 롤백] 주문 0건, 알림 전송 0번
[AFTER_COMMIT, 커밋] 주문 1건, 알림 전송 1번
```

롤백된 주문에는 알림이 나가지 않는다. 첫 번째 문제는 풀렸다.

### 커밋 뒤 실패는 조용히 사라진다

이번에는 커밋은 성공하고 알림 서버가 한 번 실패하게 했다.

```text
[AFTER_COMMIT, 알림 서버 실패] 호출한 쪽은 성공으로 받음 / 주문 1건, 알림 전송 0번
```

로그에는 다음 한 줄과 스택 추적이 남는다.

```text
ERROR --- o.s.t.s.TransactionSynchronizationUtils  : TransactionSynchronization.afterCompletion threw exception

java.lang.IllegalStateException: 알림 서버가 응답하지 않습니다
```

`placeWithAfterCommit()`을 부른 쪽은 예외를 받지 않았다. 주문은 저장됐고 API는 성공을 돌려줬지만 알림은 나가지 않았다. 이 실행에서 리스너의 예외는 로그로만 남고 호출한 쪽으로 올라오지 않았다. 다시 보낼 기록도 없다. 서버가 커밋 직후, 리스너가 실행되기 전에 재시작돼도 결과는 같다. 이벤트는 메모리에만 있었으니 함께 사라진다.

### 커밋 뒤 리스너에서 저장해도 반영되지 않는다

알림을 보낸 기록을 남기려고 리스너 안에서 저장하면 어떻게 될까.

```java
@TransactionalEventListener
void logInListener(Events.PlacedForLogInListener e) {
	logs.save(new NotificationLog(e.orderId()));          // 그냥 저장
}

@TransactionalEventListener
void logRequiresNew(Events.PlacedForLogRequiresNew e) {
	writer.write(e.orderId());                             // @Transactional(propagation = REQUIRES_NEW)
}
```

```text
[AFTER_COMMIT에서 저장] 그냥 save: 기록 0건 / REQUIRES_NEW: 기록 1건
```

예외도 없이 저장이 사라졌다. `TransactionSynchronization.afterCommit()`의 Javadoc이 이유를 적고 있다. 이 시점에 트랜잭션은 이미 커밋됐지만 트랜잭션 자원은 아직 활성 상태일 수 있고, 그래서 여기서 실행된 데이터 접근 코드는 원래 트랜잭션에 "참여"한다. 다만 그 뒤에 커밋은 더 없다. Javadoc은 여기서 부르는 트랜잭션 작업에는 `PROPAGATION_REQUIRES_NEW`를 쓰라고 권한다. 위의 `NotificationLogWriter`처럼 별도 빈의 `REQUIRES_NEW` 메서드로 옮기면 새 트랜잭션에서 따로 커밋된다.

{: .note }
`REQUIRES_NEW` 메서드는 반드시 다른 빈에 두고 그 빈을 통해 불러야 한다. 같은 클래스 안에서 `this.write()`로 부르면 프록시를 거치지 않아 `@Transactional`이 적용되지 않는다. 트랜잭션 프록시의 동작은 [트랜잭션](/spring/transaction/)에서 다뤘다.

## 트랜잭셔널 아웃박스

`AFTER_COMMIT` 리스너의 문제는 결국 "보내야 한다"는 사실이 메모리에만 있다는 것이다. 아웃박스는 그 사실을 **주문과 같은 트랜잭션으로 데이터베이스에 저장**한다. 주문이 커밋되면 보낼 메시지도 반드시 커밋되고, 주문이 롤백되면 메시지도 함께 사라진다. 실제 전송은 별도의 릴레이가 맡는다.

```mermaid
sequenceDiagram
    participant S as OrderService
    participant DB as 데이터베이스
    participant R as OutboxRelay
    participant G as 알림 서버
    S->>DB: 트랜잭션: 주문 INSERT + outbox_event INSERT(PENDING)
    Note over S,DB: 함께 커밋되거나 함께 롤백된다
    loop 1초마다
        R->>DB: PENDING 메시지 조회
        R->>G: 이벤트 ID와 함께 전송
        alt 성공
            R->>DB: SENT로 기록
        else 실패
            R->>DB: 시도 횟수 +1, PENDING 유지
        end
    end
```

### 주문과 메시지를 한 트랜잭션에

```java
@Transactional
public long placeWithOutbox(String item, boolean failAfterSave) {
	PurchaseOrder order = orders.save(new PurchaseOrder(item));
	String message = "주문 " + order.getId() + " 접수: " + item;
	outbox.save(new OutboxEvent(UUID.randomUUID().toString(), "OrderPlaced", message, clock.instant()));
	failIf(failAfterSave);
	return order.getId();
}
```

```text
[아웃박스, 롤백] 주문 0건, 아웃박스 0건
```

롤백되면 메시지도 남지 않는다. `@EventListener`에서 본 "없는 주문의 알림"이 생기지 않는다.

### 릴레이: 보내고, 실패하면 다음에 다시

```java
public synchronized int relayOnce() {
	List<OutboxEvent> pending = outbox.findByStatusOrderByCreatedAt(OutboxEvent.Status.PENDING, Limit.of(BATCH));
	int sent = 0;
	for (OutboxEvent event : pending) {
		try {
			gateway.send(event.getId(), event.getPayload());
		} catch (RuntimeException e) {
			tx.executeWithoutResult(s -> outbox.findById(event.getId()).orElseThrow().recordFailure());
			continue;
		}
		fault.afterSendBeforeMark();   // 테스트에서 "보냈는데 기록 전에 죽은" 상황을 만든다
		tx.executeWithoutResult(s -> outbox.findById(event.getId()).orElseThrow().markSent(clock.instant()));
		sent++;
	}
	return sent;
}
```

알림 서버가 두 번 연속 실패하게 하고 릴레이를 세 번 돌렸다.

```text
[아웃박스, 알림 서버 2번 실패] 릴레이 1회차: 보냄 0, 상태 PENDING, 실패 1번
[아웃박스, 알림 서버 2번 실패] 릴레이 2회차: 보냄 0, 상태 PENDING, 실패 2번
[아웃박스, 알림 서버 2번 실패] 릴레이 3회차: 보냄 1, 상태 SENT, 실패 2번
```

`AFTER_COMMIT` 리스너에서는 한 번 실패하면 끝이었지만, 아웃박스에서는 메시지가 `PENDING`으로 남아 있으니 다음 실행에서 다시 보낸다. 서버가 재시작돼도 데이터베이스에 남아 있다. 시도 횟수가 일정 이상이면 재시도를 멈추고 사람에게 알리는 규칙을 두면, 영원히 실패하는 메시지가 매초 같은 오류를 내는 것도 막을 수 있다.

### 적어도 한 번: 같은 메시지가 두 번 갈 수 있다

릴레이가 알림 서버에 보낸 직후, `SENT`로 기록하기 전에 죽으면 어떻게 될까. 메시지는 이미 나갔지만 데이터베이스에는 `PENDING`으로 남아 있다.

```text
[아웃박스, 보낸 뒤 기록 전 중단] 전송 2번, 받는 쪽이 처리한 이벤트 1건, 상태 SENT
```

다음 실행에서 같은 메시지를 한 번 더 보냈다. 전송과 기록은 서로 다른 시스템에 대한 일이라 둘을 한 번에 원자적으로 끝낼 방법이 없다. 그래서 아웃박스는 "정확히 한 번"이 아니라 **적어도 한 번** 전달을 보장한다. 대신 메시지마다 고유한 이벤트 ID를 붙여 보내고, 받는 쪽이 이미 처리한 ID를 건너뛰게 한다. 예제의 `NotificationGateway`는 전송을 두 번 받았지만 처리는 한 번만 했다. 받는 쪽에서 중복 요청을 거르는 방법은 [Idempotency-Key로 재시도에 안전한 POST API](/spring/idempotency-key/)와 같다.

### 릴레이를 여러 대에서 돌릴 때

이 예제는 서버 한 대를 가정하고 `relayOnce()`에 `synchronized`만 걸었다. 서버가 여러 대면 각 서버의 릴레이가 같은 `PENDING` 메시지를 동시에 집어 같은 메시지를 여러 번 보낼 수 있다. 받는 쪽이 중복을 거르니 결과는 맞지만, 불필요한 전송이 늘어난다. 흔히 쓰는 방법은 두 가지다.

- 릴레이를 한 대에서만 돌린다. 스케줄러 잠금 라이브러리나 리더 선출로 한 서버만 실행하게 한다.
- 데이터베이스가 지원하면 `SELECT ... FOR UPDATE SKIP LOCKED`로 서버마다 서로 다른 행을 가져가게 한다.

두 번째 방법은 데이터베이스마다 지원 여부와 문법이 다르고, 이 예제의 H2로는 확인하지 않았다. 쓰려는 데이터베이스의 문서를 먼저 확인한다.

## 어느 방식을 고를까

| 방식 | 롤백 시 | 전송 실패 시 | 서버 재시작 시 | 맞는 경우 |
| --- | --- | --- | --- | --- |
| 메서드 안에서 직접 호출, `@EventListener` | 보내 버린다 | 트랜잭션도 롤백 | 이미 보낸 것은 되돌릴 수 없다 | 바깥 시스템 호출이 없는 처리 |
| `@TransactionalEventListener` | 보내지 않는다 | 로그만 남고 사라진다 | 사라진다 | 놓쳐도 괜찮은 일(캐시 비우기, 지표) |
| 트랜잭셔널 아웃박스 | 보내지 않는다 | 다음 실행에서 재시도 | 남아 있다가 보낸다 | 반드시 전달해야 하는 알림, 다른 서비스로 가는 이벤트 |
{: .compare}

아웃박스는 테이블 하나와 릴레이를 더 운영해야 하고, 메시지가 바로 나가지 않고 릴레이 주기만큼 늦는다. 놓쳐도 괜찮은 일까지 아웃박스로 보낼 필요는 없다.

## 흔한 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| `@EventListener`에서 외부 API를 부른다 | 롤백돼도 이미 보낸 요청은 되돌릴 수 없다 | 커밋 뒤에 보내거나 아웃박스에 쓴다 |
| `AFTER_COMMIT` 리스너의 예외를 호출한 쪽이 받을 거라고 생각한다 | 이 예제에서는 로그만 남고 API는 성공을 돌려줬다 | 실패해도 되는 일만 맡기거나, 반드시 해야 하면 아웃박스로 |
| `AFTER_COMMIT` 리스너에서 그냥 `save()`한다 | 원래 트랜잭션에 참여하지만 다시 커밋되지 않아 저장이 사라진다 | 다른 빈의 `REQUIRES_NEW` 메서드로 저장한다 |
| 트랜잭션 밖에서 이벤트를 발행한다 | `@TransactionalEventListener`가 아예 실행되지 않는다 | 트랜잭션 안에서 발행하거나 `fallbackExecution`을 검토한다 |
| 아웃박스 메시지에 고유 ID를 붙이지 않는다 | 릴레이가 다시 보낸 메시지를 받는 쪽이 구별할 수 없다 | 이벤트 ID를 함께 보내고 받는 쪽에서 거른다 |
| 실패한 메시지를 무한히 재시도한다 | 영원히 실패하는 메시지가 계속 로그와 부하를 만든다 | 시도 횟수 한도를 두고 넘으면 알린다 |
| 보낸 메시지를 지우지 않는다 | 아웃박스 테이블이 계속 커진다 | `SENT`가 된 지 오래된 행을 주기적으로 지운다 |
{: .compare}

## 정리

- `@EventListener`는 발행한 자리에서 바로 실행되므로, 트랜잭션이 롤백돼도 바깥으로 보낸 알림은 되돌릴 수 없다.
- `@TransactionalEventListener`는 기본으로 커밋 뒤에 실행된다. 하지만 이 예제에서 리스너의 실패는 로그로만 남았고, 리스너 안에서 그냥 저장한 데이터는 커밋되지 않았다. 저장이 필요하면 `REQUIRES_NEW`를 쓴다.
- 트랜잭셔널 아웃박스는 주문과 보낼 메시지를 한 트랜잭션에 저장하고, 릴레이가 보내고 기록한다. 실패와 재시작에도 메시지가 남는다.
- 아웃박스는 적어도 한 번 전달한다. 이벤트 ID를 붙이고 받는 쪽에서 중복을 걸러야 결과가 한 번만 반영된다.
{: .summary}

## 참고

- [Spring Framework: Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework Javadoc: TransactionSynchronization](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionSynchronization.html)
- [Spring Framework Javadoc: TransactionalEventListener](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/event/TransactionalEventListener.html)
