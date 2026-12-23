---
title: "Idempotency-Key로 재시도해도 주문이 한 번만 생기는 POST API 만들기"
description: "응답을 못 받은 클라이언트가 POST를 다시 보내 주문이 두 건 생기는 문제를 재현하고, Idempotency-Key 헤더와 키 기록 테이블로 같은 요청은 첫 응답을 그대로 돌려주고, 다른 내용은 422, 처리 중인 중복은 409로 거절하는 과정을 Spring Boot 테스트와 curl로 확인합니다."
parent: "Spring"
study_group: contract
nav_order: 15
permalink: /spring/idempotency-key/
date: 2026-12-19
first_written: 2026-12-19
last_modified_at: 2026-12-19
last_modified_date: 2026-12-19
seo:
  type: BlogPosting
tags: [Spring, REST, Idempotency, HTTP, JPA]
---

# Idempotency-Key로 재시도해도 주문이 한 번만 생기는 POST API 만들기
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/1c4ee330-50fc-43c7-b97f-6841397b7fcd/artifact/d38887a1-3a02-468a-af5e-a0440c2c25de" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 30분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

앱에서 "주문하기"를 눌렀는데 지하철이 터널에 들어가 응답이 오지 않았다. 앱은 시간 초과를 보고 같은 요청을 한 번 더 보낸다. 그런데 첫 요청은 사실 서버에 도착해 주문을 만들었고, 응답만 돌아오지 못했다. 서버에는 주문이 두 건 생긴다.

클라이언트는 "요청이 서버에 닿지 않았다"와 "처리는 됐는데 응답을 못 받았다"를 구별할 수 없다. 그래서 재시도는 피할 수 없고, 서버가 같은 요청을 두 번 받아도 결과가 한 번만 생기게 만들어야 한다. 이 글은 그 방법으로 `Idempotency-Key` 헤더를 구현한다.

## POST가 위험한 이유

HTTP 명세(RFC 9110)는 같은 요청을 여러 번 보내도 서버에 의도한 효과가 한 번 보낸 것과 같은 메서드를 **멱등(idempotent)**하다고 하고, `PUT`, `DELETE`와 `GET` 같은 안전한 메서드를 여기에 넣는다. `POST`는 빠져 있다.

| 요청 | 두 번 보내면 | 멱등한가 |
| --- | --- | --- |
| `GET /orders/1` | 같은 주문을 두 번 읽는다 | 예 |
| `PUT /orders/1` (전체 교체) | 같은 내용으로 두 번 덮어쓴다. 결과는 한 번과 같다 | 예 |
| `DELETE /orders/1` | 두 번째는 이미 없다. 남은 상태는 같다 | 예 |
| `POST /orders` | 주문이 두 건 생긴다 | 아니오 |
{: .compare}

주문, 결제, 송금처럼 새로 만드는 요청은 대부분 `POST`다. 이 요청을 안전하게 재시도하려면 클라이언트가 "이 요청은 아까 그 요청과 같은 것"이라는 표시를 붙이고, 서버가 그 표시로 이미 처리한 요청인지 판단해야 한다. 그 표시가 멱등 키다.

## 예제를 실행한다

[idempotency-key 전체 소스 다운로드](/assets/examples/spring/idempotency-key.zip)를 풀고 `idempotency-key` 폴더에서 실행한다. Spring Boot 4.2.0(Hibernate 7.4.15, H2 2.5.252), Maven 3.9.11, JDK 21.0.13.1에서 확인했다.

```bash
mvn test package
java -jar target/idempotency-key-1.0.0.jar
```

서버는 `127.0.0.1:8084`에서 뜬다. 데이터베이스는 H2 메모리 DB라 종료하면 사라진다.

| 파일 | 내용 |
| --- | --- |
| `OrderController` | 키 없는 `/plain-orders`, 키를 받는 `/orders`, 오류를 Problem Details로 바꾸는 처리 |
| `OrderService` | 키 선점, 처리, 실패 시 키 해제, 보관 기간 정리 |
| `IdempotencyRecord` | 키, 요청 지문, 상태, 저장한 응답을 담는 엔티티 |
| `ProcessingHook` | 처리 도중 끼어드는 지점. 테스트가 여기서 멈추거나 실패시킨다 |
| `IdempotencyHttpTest`, `IdempotencyServiceTest` | 테스트 7개 |
{: .compare}

## 키가 없으면 재시도가 주문을 늘린다

먼저 문제를 재현한다. `/plain-orders`는 받은 요청을 그대로 저장한다. 같은 본문으로 두 번 보내는 테스트를 돌린 결과다.

```text
[키 없는 API] 같은 요청 2번 → 주문 2건
```

서버 입장에서 두 요청은 내용이 같을 뿐 서로 다른 요청이다. 두 번째가 재시도인지 사용자가 정말 두 번 주문한 것인지 알 수 없다.

## Idempotency-Key 헤더

IETF의 HTTPAPI 워킹 그룹이 이 방식을 `Idempotency-Key` 헤더로 정리하고 있다. 2026년 12월 현재 표준 트랙을 목표로 하는 Internet-Draft(09판) 단계로, 아직 RFC가 아니다. 초안의 요점은 다음과 같다.

- 값은 Structured Field의 String이다. 즉 `Idempotency-Key: "8e03978e-40d5-43e8-bc93-6894a57f9324"`처럼 큰따옴표로 감싼다. 초안의 예시는 UUID 같은 무작위 값을 쓴다.
- 키는 유일해야 하고, 다른 내용의 요청에 다시 쓰면 안 된다.
- 서버는 요청 본문의 지문(fingerprint)을 키와 함께 저장할 수 있다. 지문이 없으면 같은 키로 다른 내용이 온 것을 알아낼 수 없다.
- 서버는 키에 만료 시간을 두고 지울 수 있고, 만료 정책을 공개하는 것이 좋다.

초안이 정한 오류 응답은 세 가지다.

| 상황 | 상태 코드 |
| --- | --- |
| 키가 필요한 요청에 키가 없다 | `400 Bad Request` |
| 이미 쓴 키로 다른 내용의 요청이 왔다 | `422 Unprocessable Content` |
| 같은 키의 첫 요청이 아직 처리 중인데 또 왔다 | `409 Conflict` |
{: .compare}

## 키 기록 테이블

서버는 키마다 한 행을 남긴다. 키를 기본 키로 두면 같은 키로 두 번 `INSERT`할 때 데이터베이스가 두 번째를 거절한다. 이 거절을 "이미 누가 이 키를 잡았다"는 신호로 쓴다.

```java
@Entity
public class IdempotencyRecord implements Persistable<String> {
	public enum Status { IN_PROGRESS, COMPLETED }

	@Id
	@Column(name = "idem_key", length = 255)
	private String key;

	@Column(nullable = false, length = 64)
	private String requestHash;      // 요청 본문의 SHA-256

	@Enumerated(EnumType.STRING)
	@Column(nullable = false)
	private Status status;

	private Integer responseStatus;  // 처리가 끝나면 채운다

	@Lob
	private String responseBody;

	@Column(nullable = false)
	private Instant createdAt;       // 보관 기간 정리에 쓴다

	@Transient
	private boolean isNew = true;
	// ...
}
```

`Persistable`을 구현한 이유가 있다. 키를 직접 정하는 엔티티를 Spring Data의 `save()`에 넘기면, Spring Data는 id가 이미 있으니 기존 엔티티로 보고 `merge`를 한다. `merge`는 먼저 `SELECT`로 행을 찾고, 있으면 `UPDATE`를 한다. 같은 키의 두 번째 요청이 첫 요청의 기록을 덮어써 버리는 것이다. `isNew()`가 `true`를 돌려주면 `persist`, 즉 `INSERT`를 하므로 기본 키 충돌이 그대로 드러난다. 엔티티를 읽거나 저장한 뒤에는 `@PostLoad`, `@PostPersist`에서 `false`로 바꾼다. Spring Data JPA 문서도 식별자를 직접 정하고 version 필드가 없는 엔티티에 이 방식을 일반적인 패턴으로 소개한다.

## 처리 흐름

`OrderService.create()`는 세 단계로 나뉜다.

```mermaid
sequenceDiagram
    participant C as 클라이언트
    participant S as OrderService
    participant DB as 데이터베이스
    C->>S: POST /orders, Idempotency-Key "k1"
    S->>DB: 트랜잭션 1: INSERT 기록(k1, 지문, IN_PROGRESS) 커밋
    alt INSERT 성공 (처음 보는 키)
        S->>DB: 트랜잭션 2: 주문 INSERT + 기록을 COMPLETED와 응답으로 UPDATE
        S-->>C: 201 Created
    else 기본 키 충돌 (이미 있는 키)
        S->>DB: 기록 조회
        S-->>C: 지문이 다르면 422, 처리 중이면 409, 끝났으면 저장한 응답
    end
```

코드로 옮기면 이렇다.

```java
public Outcome create(String key, CreateOrderRequest request) {
	String hash = fingerprint(request);

	// 1. 키 선점: 짧은 트랜잭션으로 IN_PROGRESS 기록을 먼저 커밋한다
	try {
		tx.executeWithoutResult(status ->
			records.saveAndFlush(new IdempotencyRecord(key, hash, clock.instant())));
	} catch (DataIntegrityViolationException alreadyClaimed) {
		return existing(key, hash);
	}

	// 2. 처리: 주문 저장과 응답 기록을 한 트랜잭션에 묶는다
	try {
		return tx.execute(status -> {
			hook.beforeSave(request);
			PurchaseOrder order = orders.save(new PurchaseOrder(request.item(), request.quantity()));
			String body = json.writeValueAsString(toResponse(order));
			records.findById(key).orElseThrow().complete(201, body);
			return new Outcome(201, body, false);
		});
	} catch (RuntimeException failure) {
		// 3. 실패: 기록을 지워 같은 키로 다시 시도할 수 있게 한다
		tx.executeWithoutResult(status -> records.deleteById(key));
		throw failure;
	}
}
```

1. **선점은 따로 커밋한다** 키 기록을 처리 트랜잭션 안에서 넣으면, 처리가 끝나 커밋될 때까지 다른 요청은 이 기록을 볼 수 없다. 먼저 짧은 트랜잭션으로 `IN_PROGRESS`를 커밋해 두어야 뒤에 온 같은 키의 요청이 "처리 중"을 알아챈다
2. **처리와 완료 기록은 함께 커밋한다** 주문 저장과 `COMPLETED` 기록이 한 트랜잭션이라 둘 중 하나만 남는 일이 없다. 주문은 생겼는데 기록은 `IN_PROGRESS`로 남거나, 기록은 끝났는데 주문이 없는 상태가 생기지 않는다
3. **실패하면 키를 푼다** 재고 서버가 응답하지 않아 처리가 실패하면 트랜잭션 2는 롤백되고, 기록을 지워 클라이언트가 같은 키로 다시 시도할 수 있게 한다
4. **이미 있는 키** 지문을 비교해 다르면 `422`, 상태가 `IN_PROGRESS`면 `409`, `COMPLETED`면 저장해 둔 상태 코드와 본문을 그대로 돌려준다
{: .logic-flow data-title="같은 키의 요청이 갈리는 지점"}

지문은 요청 본문의 필드를 정해진 순서로 이은 문자열의 SHA-256이다. JSON 문자열을 그대로 해시하면 필드 순서나 공백만 달라도 다른 요청으로 보이므로, 역직렬화한 값으로 만든다.

```java
static String fingerprint(CreateOrderRequest request) {
	String canonical = request.item() + "\n" + request.quantity();
	byte[] digest = MessageDigest.getInstance("SHA-256")
		.digest(canonical.getBytes(StandardCharsets.UTF_8));
	return HexFormat.of().formatHex(digest);
}
```

컨트롤러는 헤더를 읽고, 초안의 형식대로 감싼 큰따옴표를 벗긴 뒤 서비스에 넘긴다. 저장해 둔 응답을 다시 보낼 때는 `Idempotency-Replayed: true`를 붙인다. 이 헤더는 초안에 없고 이 예제가 정한 것이다. 클라이언트와 로그에서 재전송인지 구별하는 데 쓴다.

## 테스트로 확인한다

`mvn test`를 실행하면 테스트 7개가 모두 통과하고 아래 줄이 찍힌다.

### 같은 키는 첫 응답을 그대로 돌려준다

```text
[같은 키] 1번째 201 {"id":3,"item":"원두 1kg","quantity":1}
[같은 키] 2번째 201 {"id":3,"item":"원두 1kg","quantity":1} Idempotency-Replayed=true
[같은 키] 주문 1건
```

두 번째 응답도 `201`이고 본문의 주문 번호가 같다. 클라이언트는 처음 응답을 받은 것처럼 이어서 진행하면 된다. 두 번째 요청이 "이미 처리됨" 같은 오류를 받으면, 첫 응답을 잃어버린 클라이언트는 주문 번호를 알 방법이 없다. (번호 3은 같은 테스트 클래스의 앞선 테스트가 주문을 만든 뒤라서다.)

### 다른 내용, 키 없음

```text
[다른 내용] 422 {"detail":"이 Idempotency-Key는 다른 내용의 요청에 이미 쓰였습니다.","status":422,"title":"Unprocessable Content"}
[키 없음] 400 {"detail":"Idempotency-Key 헤더가 필요합니다.","status":400,"title":"Bad Request"}
```

수량 1로 쓴 키를 수량 2인 요청에 다시 쓰면 `422`다. 클라이언트가 새 주문을 만들면서 키를 새로 만들지 않은 버그를 잡아 준다. 오류 본문은 Spring의 `ProblemDetail`로 만들었다. 오류 응답 형식은 [요청 검증과 오류 응답](/spring/api-validation-errors/)에서 다뤘다.

### 같은 키가 동시에 오면

첫 요청이 아직 처리 중일 때 같은 키가 오는 경우다. 앱이 시간 초과를 짧게 잡아 첫 요청이 끝나기 전에 재시도하면 생긴다. 테스트는 `ProcessingHook`에서 A를 멈춰 두고 B를 보낸다.

```text
[동시 요청] B: 409 같은 키의 요청을 아직 처리하고 있습니다.
[동시 요청] A: 201 {"id":1,"item":"원두 1kg","quantity":1}
[동시 요청] B 재시도: 201 replayed=true
[동시 요청] 주문 1건
```

B가 `INSERT`할 때 A의 `IN_PROGRESS` 기록은 이미 커밋되어 있으므로 기본 키 충돌이 나고, B는 처리 중임을 보고 `409`를 받는다. A가 끝난 뒤 B가 다시 보내면 A의 응답을 그대로 받는다. 이 테스트를 돌리면 Hibernate가 기본 키 위반을 `WARN`으로 기록하는데, 의도한 충돌이다.

### 처리가 실패하면 같은 키로 다시 시도할 수 있다

```text
[실패 후 재시도] 1번째: 실패, 주문 0건, 키 기록 없음
[실패 후 재시도] 2번째: 201 replayed=false, 주문 1건
```

1번째 요청은 처리 도중 `UpstreamUnavailableException`이 난다. HTTP로 보냈다면 컨트롤러가 이 예외를 `503 Service Unavailable`로 바꾼다. 주문 트랜잭션은 롤백됐고 키 기록도 지워졌다. 같은 키로 다시 보내면 처음 온 요청처럼 처리된다.

어떤 실패에서 키를 풀지는 설계로 정해야 한다. 이 예제는 모든 예외에서 키를 푼다. 결제처럼 바깥 시스템에 이미 돈이 빠져나갔을 수 있는 실패라면, 키를 풀고 다시 처리하는 대신 결제 시스템에 결과를 확인한 뒤 응답을 정해야 한다. 바깥 시스템도 멱등 키를 받는다면 같은 키를 그대로 넘기는 방법도 있다.

### curl로 보기

서버를 띄우고 같은 키로 세 번 보낸 응답이다. 세 번째는 수량만 바꿨다. 날짜와 길이 헤더는 뺐다.

```bash
K='Idempotency-Key: "5b0e7d2a-2f4c-4c71-9a63-0d1f6e0c8b11"'
curl -si -X POST http://127.0.0.1:8084/orders -H 'Content-Type: application/json' -H "$K" \
  -d '{"item":"원두 1kg","quantity":1}'
```

```text
HTTP/1.1 201
Content-Type: application/json

{"id":1,"item":"원두 1kg","quantity":1}

HTTP/1.1 201
Idempotency-Replayed: true
Content-Type: application/json

{"id":1,"item":"원두 1kg","quantity":1}

HTTP/1.1 422
Content-Type: application/problem+json

{"detail":"이 Idempotency-Key는 다른 내용의 요청에 이미 쓰였습니다.","status":422,"title":"Unprocessable Content"}
```

## 키는 언제까지 보관하나

기록을 영원히 둘 수는 없다. 예제는 24시간이 지난 기록을 한 시간마다 지운다.

```java
static final Duration RETENTION = Duration.ofHours(24);

@Scheduled(fixedDelay = 1, timeUnit = TimeUnit.HOURS)
public void purgeExpired() {
	purgeCreatedBefore(clock.instant().minus(RETENTION));
}
```

```text
[보관 기간] 24시간 지난 기록 1건 삭제, 남은 키 [k-new]
```

24시간은 이 예제가 고른 값이다. 기준은 클라이언트가 재시도를 멈추는 시간보다 길어야 한다는 것이다. 앱이 오프라인 동안 요청을 모아 두었다가 다음 날 보낸다면 하루로는 짧다. 초안도 서버가 만료 정책을 공개하라고 권한다.

보관 기간은 처리 중에 서버가 죽은 경우도 정리한다. 트랜잭션 2가 커밋되기 전에 프로세스가 끝나면 기록은 `IN_PROGRESS`로 남고, 그 키로 다시 보내는 요청은 계속 `409`를 받는다. 이 기록도 보관 기간이 지나면 지워진다. 그보다 빨리 풀고 싶다면 `IN_PROGRESS`가 몇 분 이상 지난 기록을 버려진 것으로 보고 지우는 규칙을 더한다.

## 클라이언트가 지킬 것

서버만으로는 완성되지 않는다. 앱 쪽 규칙도 같이 정해야 한다.

- 키는 **사용자의 한 번의 의도**마다 만든다. "주문하기"를 누른 순간 UUID를 만들고, 그 주문을 재시도하는 동안 같은 키를 쓴다. 요청을 보낼 때마다 새로 만들면 재시도가 새 주문이 된다.
- 재시도할 때는 본문을 바꾸지 않는다. 바꾸면 `422`다.
- `409`를 받으면 잠시 뒤 같은 키로 다시 보낸다. 첫 요청이 끝나면 그 응답을 받는다.
- 앱이 종료되었다 다시 켜져도 재시도할 수 있게 하려면, 보내지 못한 요청과 키를 함께 저장해 둔다.

[Alamofire로 GET·POST 요청과 오류 처리하기](/ios/urlsession/)에서는 응답 유실 때문에 재시도를 `GET`으로만 제한했다. 서버가 멱등 키를 받으면 키를 붙인 `POST`도 재시도 대상에 넣을 수 있다.

## 자주 하는 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| 키 기록을 처리 트랜잭션 안에서 넣는다 | 커밋 전까지 다른 요청이 기록을 못 봐서 동시 중복이 둘 다 처리된다 | 선점 기록을 먼저 짧은 트랜잭션으로 커밋한다 |
| 키를 직접 정한 엔티티를 그냥 `save()`한다 | `merge`가 기존 기록을 덮어써 충돌이 드러나지 않는다 | `Persistable.isNew()`로 `persist`가 되게 한다 |
| 키만 비교하고 본문은 보지 않는다 | 키를 잘못 재사용한 요청이 엉뚱한 응답을 받는다 | 본문 지문을 함께 저장해 다르면 `422` |
| 재전송에 "이미 처리됨" 오류를 준다 | 첫 응답을 잃은 클라이언트가 결과를 알 수 없다 | 저장해 둔 첫 응답을 그대로 돌려준다 |
| 주문 저장과 완료 기록을 따로 커밋한다 | 그 사이에 죽으면 주문은 있는데 기록은 처리 중으로 남는다 | 한 트랜잭션으로 묶는다 |
| 클라이언트가 재시도마다 새 키를 만든다 | 서버 입장에서 모두 새 요청이다 | 사용자의 한 번의 동작마다 키 하나 |
| 기록을 지우지 않는다 | 테이블이 계속 커지고, 죽은 `IN_PROGRESS`가 영원히 남는다 | 보관 기간을 정해 정리한다 |
{: .compare}

## 정리

- `POST`는 멱등하지 않아서 응답을 못 받은 재시도가 주문을 하나 더 만든다. 클라이언트는 실패와 응답 유실을 구별할 수 없다.
- 클라이언트가 한 번의 동작마다 `Idempotency-Key`를 만들어 재시도에도 같이 보내고, 서버는 키를 기본 키로 하는 기록 테이블로 처음 보는 요청인지 판단한다.
- 선점 기록은 먼저 커밋하고, 주문 저장과 완료 기록은 한 트랜잭션으로 묶는다. 실패하면 키를 푼다.
- 같은 키의 같은 요청에는 첫 응답을 그대로, 다른 내용에는 `422`, 처리 중이면 `409`를 돌려준다.
- 기록은 보관 기간을 정해 지운다. 기간은 클라이언트가 재시도를 멈추는 시간보다 길게 잡는다.
{: .summary}

## 참고

- [IETF Internet-Draft: The Idempotency-Key HTTP Header Field](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/)
- [RFC 9110: HTTP Semantics, 9.2.2 Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#name-idempotent-methods)
- [RFC 9651: Structured Field Values for HTTP](https://www.rfc-editor.org/rfc/rfc9651.html)
- [Spring Data JPA: Entity State-detection Strategies](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html)
- [Spring Framework: TransactionTemplate](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
