---
title: "@Version 낙관적 락으로 동시 수정 덮어쓰기 막기"
description: "두 화면이 같은 할 일을 동시에 고칠 때 먼저 저장한 변경이 사라지는 것을 재현하고, JPA @Version과 ETag·If-Match로 늦게 온 저장을 412로 거절하는 과정을 테스트와 curl로 확인합니다."
parent: "Spring"
study_group: data
nav_order: 14
permalink: /spring/optimistic-lock/
date: 2026-12-17
first_written: 2026-12-17
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
seo:
  type: BlogPosting
tags: [Spring, JPA, Hibernate, Optimistic-Lock, ETag]
---

# @Version 낙관적 락으로 동시 수정 덮어쓰기 막기
{: .no_toc }

{% include article-toc.md %}

휴대폰에서 할 일을 완료로 바꾸고, 같은 순간 태블릿에서 그 할 일의 제목을 고쳤다고 하자. 두 저장이 모두 성공했다는 응답을 받았는데, 다시 열어 보니 완료 표시가 사라져 있다. 오류는 한 번도 나지 않았다.

이 현상을 **갱신 손실(lost update)**이라고 한다. 이 글은 갱신 손실을 테스트로 재현하고, JPA의 `@Version`으로 늦게 온 저장을 실패시킨 뒤, 그 실패를 HTTP `412`로 앱에 알려 주는 데까지 만든다.

## 오류 없이 변경이 사라지는 과정

JPA는 엔티티를 읽어 필드를 고치면 커밋할 때 바뀐 엔티티 전체를 `UPDATE`한다. 이 예제의 Hibernate는 기본으로 모든 열을 `SET`에 넣는다. 그래서 두 트랜잭션이 같은 행을 읽고 각자 다른 필드를 고치면, 나중에 커밋한 쪽이 앞의 변경을 읽기 전 값으로 되돌린다.

| 순서 | A (휴대폰) | B (태블릿) | 데이터베이스 |
| --- | --- | --- | --- |
| 1 | 읽기: 장보기, 미완료 | | 장보기, 미완료 |
| 2 | | 읽기: 장보기, 미완료 | 장보기, 미완료 |
| 3 | 완료로 바꿔 커밋 | | 장보기, **완료** |
| 4 | | 제목을 바꿔 커밋 | 장보기: 우유 추가, **미완료** |
{: .compare}

4단계에서 B가 보낸 `UPDATE`에는 B가 2단계에서 읽은 `done=false`가 그대로 들어 있다. 데이터베이스 입장에서는 정상적인 갱신이라 막을 이유가 없다.

## 예제를 실행한다

[optimistic-lock 전체 소스 다운로드](/assets/examples/spring/optimistic-lock.zip)를 풀고 `optimistic-lock` 폴더에서 실행한다. Spring Boot 4.2.0(Hibernate 7.4.15, H2 2.5.252), Maven 3.9.11, JDK 21.0.13.1에서 확인했다.

```bash
mvn test package
java -jar target/optimistic-lock-1.0.0.jar
```

서버는 `127.0.0.1:8083`에서 뜨고, 시작할 때 할 일 1번을 하나 만든다. 데이터베이스는 H2 메모리 DB라 종료하면 사라진다.

## 갱신 손실을 테스트로 재현한다

먼저 `@Version`이 없는 `PlainTodo`로 위 표를 그대로 재현한다. 두 스레드가 각자 트랜잭션을 열어 같은 행을 읽고, A가 커밋한 다음에 B가 커밋하도록 순서를 고정했다. `CyclicBarrier`는 두 쪽이 모두 읽을 때까지 기다리게 하고, `CountDownLatch`는 B가 A의 커밋을 기다리게 한다.

```java
CompletableFuture<Void> a = CompletableFuture.runAsync(() -> {
	tx.executeWithoutResult(s -> { readA.run(); await(bothRead); writeA.run(); });
	aCommitted.countDown();
});
CompletableFuture<Void> b = CompletableFuture.runAsync(() ->
	tx.executeWithoutResult(s -> {
		readB.run(); await(bothRead); awaitLatch(aCommitted); writeB.run();
	}));
```

A는 `setDone(true)`, B는 `setTitle("장보기: 우유 추가")`만 한다. 실행 결과와 Hibernate가 보낸 SQL이다.

```text
update plain_todo set done=?,title=? where id=?
update plain_todo set done=?,title=? where id=?
[no version] title=장보기: 우유 추가 done=false
```

두 `UPDATE`가 모두 성공했고 A의 완료 표시는 사라졌다. `WHERE`에 `id`만 있으니 B는 자기가 읽은 뒤에 행이 바뀌었는지 알 길이 없다.

## @Version을 붙이면 나중 커밋이 실패한다

엔티티에 숫자 필드 하나를 두고 `@Version`을 붙인다.

```java
@Entity
public class Todo {
	@Id
	@GeneratedValue
	private Long id;

	private String title;

	private boolean done;

	@Version
	private long version;
	// ...
}
```

이제 Hibernate는 `UPDATE`를 이렇게 바꿔 보낸다.

```text
update todo set done=?,title=?,version=? where id=? and version=?
```

`WHERE`의 `version`에는 읽을 때의 값이, `SET`의 `version`에는 그 값에 1을 더한 값이 들어간다. 다른 트랜잭션이 먼저 커밋했다면 version이 이미 올라가 있어 이 `UPDATE`는 0행을 바꾼다. Hibernate는 바뀐 행 수가 0이면 낙관적 락 실패로 보고 예외를 던지고, Spring은 이를 `ObjectOptimisticLockingFailureException`으로 바꿔 전달한다.

같은 경쟁을 `Todo`로 다시 돌린 결과다.

```text
[version] B: ObjectOptimisticLockingFailureException
[version] title=장보기 done=true version=1
```

A의 완료 표시가 남았고, B의 트랜잭션은 롤백됐다. 데이터베이스 행에 잠금을 오래 걸어 두지 않고, 쓸 때만 충돌을 검사한다는 점에서 이 방식을 **낙관적 락**이라고 부른다.

B의 저장이 어떻게 갈렸는지 순서대로 보면 이렇다.

1. **읽기** A와 B가 같은 행을 읽는다. 둘 다 version 0을 들고 있다
2. **A 커밋** `where id=1 and version=0`이 1행을 바꾸고 version은 1이 된다
3. **B 커밋** 같은 조건 `where id=1 and version=0`으로 `UPDATE`를 보낸다
4. **바뀐 행이 있는가?**
   - 1행: 정상 커밋 (먼저 온 쪽)
   - 0행: 낙관적 락 실패, B의 트랜잭션 롤백
5. **결과** 데이터에는 A의 변경만 남고, B는 예외를 받아 다시 읽을지 정한다
{: .logic-flow data-title="@Version이 나중 커밋을 막는 흐름"}

{: .note }
`@Version`은 같은 엔티티를 거쳐 바꿀 때만 지킨다. 이 예제에서 JPQL 대량 `UPDATE`로 제목을 바꿔 보니 SQL에 version이 없었고 값도 0 그대로였다. 직접 실행한 SQL도 마찬가지로 version을 검사하지도 올리지도 않는다. 그런 경로가 있다면 그 쿼리에 version 조건과 증가를 직접 넣어야 한다.

## 앱의 '옛 화면'은 트랜잭션 밖에 있다

위 테스트는 두 트랜잭션이 동시에 열려 있을 때의 이야기다. 실제 앱에서는 더 흔한 경우가 있다. 사용자가 편집 화면을 연 채 몇 분을 보내는 동안 다른 기기에서 수정이 끝난 경우다. 이때 서버 입장에서는 옛 화면의 저장 요청이 새 트랜잭션에서 시작한다.

```java
@Transactional
public Todo update(long id, String title, boolean done) {
	Todo todo = todos.findById(id).orElseThrow();  // 지금 막 읽었으니 최신 version
	todo.setTitle(title);
	todo.setDone(done);
	return todo;
}
```

이 메서드는 방금 읽은 최신 version으로 `UPDATE`를 보내니 충돌이 나지 않는다. `@Version`을 붙여도 옛 화면의 값이 그대로 덮어쓴다. 클라이언트가 **언제 읽은 값을 고쳤는지**를 서버에 알려 줘야 한다.

## version을 ETag로 내려 주고 If-Match로 받는다

HTTP에는 이 용도의 약속이 이미 있다. 조회 응답에 `ETag` 헤더로 현재 버전을 내려 주고, 수정 요청은 `If-Match` 헤더에 그 값을 담아 보낸다. 서버는 값이 다르면 `412 Precondition Failed`로 거절한다. 조건 헤더 없이 온 수정은 `428 Precondition Required`로 거절해, 클라이언트가 실수로 검사를 건너뛰지 못하게 한다.

서비스는 클라이언트가 보낸 version과 방금 읽은 version을 직접 비교한다.

```java
@Transactional
public Todo update(long id, long expectedVersion, String title, boolean done) {
	Todo todo = todos.findById(id).orElseThrow(NoSuchElementException::new);
	if (todo.getVersion() != expectedVersion) {
		throw new StaleVersionException(expectedVersion, todo.getVersion());
	}
	todo.setTitle(title);
	todo.setDone(done);
	todos.flush(); // 커밋 전에 UPDATE를 보내 새 version을 응답에 담는다
	return todo;
}
```

직접 비교는 옛 화면을 잡고, `@Version`은 비교를 통과한 뒤 커밋하기 전 사이에 끼어든 다른 요청을 잡는다. 둘은 서로 다른 틈을 막는다. `flush()`는 `UPDATE`를 미리 보내 증가한 version을 응답의 `ETag`에 담으려고 넣었다.

컨트롤러는 두 예외를 모두 `412`로 바꾼다. 클라이언트 입장에서는 둘 다 "내가 본 값이 더는 최신이 아니다"라는 같은 뜻이다.

```java
@ExceptionHandler({ StaleVersionException.class, ObjectOptimisticLockingFailureException.class })
ResponseEntity<ProblemDetail> stale(RuntimeException e) {
	ProblemDetail problem = ProblemDetail.forStatusAndDetail(
		HttpStatus.PRECONDITION_FAILED, "다른 곳에서 먼저 수정했습니다. 다시 조회한 뒤 수정하세요.");
	return ResponseEntity.status(HttpStatus.PRECONDITION_FAILED).body(problem);
}
```

## curl로 412와 428을 확인한다

서버를 띄운 상태에서 조회, 수정, 같은 ETag로 한 번 더 수정, 헤더 없이 수정을 차례로 보낸다.

```bash
curl -i http://127.0.0.1:8083/todos/1
curl -i -X PUT -H 'Content-Type: application/json' -H 'If-Match: "0"' \
  -d '{"title":"장보기","done":true}' http://127.0.0.1:8083/todos/1
```

실제 실행에서 받은 상태 코드, ETag, 본문이다.

```text
GET  /todos/1              -> 200 ETag: "0"  {"id":1,"title":"장보기","done":false}
PUT  If-Match: "0"         -> 200 ETag: "1"  {"id":1,"title":"장보기","done":true}
PUT  If-Match: "0" (다시)   -> 412 {"detail":"다른 곳에서 먼저 수정했습니다. 다시 조회한 뒤 수정하세요.","status":412,"title":"Precondition Failed"}
PUT  If-Match 없음          -> 428 {"detail":"If-Match header is required","status":428,"title":"Precondition Required"}
```

세 번째 요청이 옛 화면에 해당한다. 앱은 `412`를 받으면 최신 값을 다시 조회해 사용자에게 보여 주고, 덮어쓸지 다시 고칠지 고르게 할 수 있다. 같은 흐름을 `HttpTest`가 MockMvc로 고정한다.

```text
Tests run: 5, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

## 흔한 실수

가장 헷갈리는 실수는 클라이언트가 보낸 version을 엔티티에 넣어 두면 Hibernate가 알아서 비교해 줄 거라고 기대하는 것이다. 예제의 `OverwriteVersionTest`가 이 경우를 실행한다. 다른 수정으로 version이 1이 된 뒤, 옛 화면의 version 0을 방금 읽은 엔티티에 덮어쓰고 저장했다.

```text
[overwrite] version=2 title=옛 화면에서 보낸 제목
```

충돌 없이 저장됐다. 이 실행에서 Hibernate는 `WHERE`에 엔티티를 읽을 때의 version 1을 썼고, 덮어쓴 0은 비교에 쓰이지 않았다. JPA 명세도 애플리케이션이 version 필드를 직접 바꾸지 말라고 한다. version은 읽기 전용으로 두고 비교는 코드로 한다.

| 실수 | 결과 | 대신 할 일 |
| --- | --- | --- |
| 영속 엔티티에 클라이언트 version을 덮어쓴다 | 옛 값이 충돌 없이 저장된다 | 읽은 version과 직접 비교한다 |
| `@Version`만 붙이고 클라이언트 version을 받지 않는다 | 옛 화면의 저장을 못 막는다 | 조회 응답에 version을 주고 수정 요청에서 받는다 |
| 낙관적 락 예외를 `500`으로 둔다 | 앱이 서버 오류와 충돌을 구분하지 못한다 | `412`나 `409`로 바꿔 다시 조회하게 한다 |
| 예외가 나면 같은 요청을 자동 재시도한다 | 옛 값으로 다시 덮어쓰려다 또 실패하거나, version을 새로 받아 덮어쓴다 | 최신 값을 다시 읽고 사용자에게 고르게 한다 |
| JPQL 대량 `UPDATE`로 같은 행을 고친다 | version이 오르지 않아 다른 화면이 충돌을 모른다 | 쿼리에 version 조건과 증가를 넣는다 |
{: .compare}

## 비관적 락이 나은 경우

낙관적 락은 충돌이 드물다고 보고, 충돌하면 한쪽을 실패시킨다. 같은 행을 많은 요청이 한꺼번에 고치는 경우, 예를 들어 재고 하나를 여러 주문이 동시에 줄이는 경우에는 실패와 재시도가 계속 쌓인다. 그때는 `@Lock(LockModeType.PESSIMISTIC_WRITE)`로 읽을 때부터 행을 잠그는 비관적 락이나, `set stock = stock - 1 where stock > 0`처럼 조건을 넣은 원자적 `UPDATE`를 검토한다. 사람이 화면에서 편집하는 데이터처럼 충돌이 드물고 잠금을 오래 잡을 수 없는 경우에는 낙관적 락이 맞다.

## 정리

- `@Version` 없이 두 트랜잭션이 같은 행을 고치면 나중 커밋이 앞의 변경을 오류 없이 지운다.
- `@Version`은 `UPDATE`에 `and version=?`을 붙여, 0행이 바뀌면 `ObjectOptimisticLockingFailureException`을 낸다.
- 트랜잭션 밖에서 오래 열려 있던 화면은 `@Version`만으로 못 막는다. version을 `ETag`로 내려 주고 `If-Match`로 받아 직접 비교한다.
- 영속 엔티티의 version에 클라이언트 값을 덮어써도 비교되지 않는다. 이 실행에서는 옛 값이 그대로 저장됐다.
- 충돌은 `412`로 알리고, 앱은 다시 조회해 사용자에게 고르게 한다.
{: .summary}

## 참고

- [Jakarta Persistence 3.2 명세: 낙관적 락과 Version 속성](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2)
- [Hibernate ORM 7.0 사용자 가이드: Locking](https://docs.hibernate.org/orm/7.0/userguide/html_single/)
- [RFC 9110 13.1.1절 If-Match, 15.5.13절 412 Precondition Failed](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 6585 3절 428 Precondition Required](https://www.rfc-editor.org/rfc/rfc6585)
- [Spring Framework ObjectOptimisticLockingFailureException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/orm/ObjectOptimisticLockingFailureException.html)
