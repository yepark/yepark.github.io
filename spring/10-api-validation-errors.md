---
title: "요청 검증과 오류 응답을 API 계약으로 만들기"
description: "Spring MVC에서 @Valid 요청 DTO와 ProblemDetail을 사용해 잘못된 JSON, 필드 검증 실패, 없는 노트를 구분하고 MockMvc로 응답을 확인한다."
parent: "Spring"
study_group: contract
nav_order: 9
permalink: /spring/api-validation-errors/
date: 2026-12-02
first_written: 2026-12-02
last_modified_at: 2026-12-02
last_modified_date: 2026-12-02
seo:
  type: BlogPosting
tags: [Spring, Spring-Boot, Validation, REST]
---

# 요청 검증과 오류 응답을 API 계약으로 만들기
{: .no_toc }

{% include article-toc.md %}

노트 저장 화면에서 제목을 비워 보냈다. 서버가 `400`만 돌려주면 화면은 어떤 칸을 고칠지 알 수 없다. 제목 오류에는 `errors` 배열을, 읽을 수 없는 JSON에는 별도의 문제 유형을 돌려주자.

**API 계약**은 요청과 응답에서 서버와 호출자가 함께 지킬 규칙이다. 성공 응답뿐 아니라 오류의 상태 코드와 JSON 필드도 계약에 포함한다.

## 완성된 예제를 실행한다

[contract-page 전체 소스 다운로드](/assets/examples/spring/contract-page.zip)에는 이 글과 [페이지 나누기](/spring/pagination/)에서 함께 쓰는 Maven 프로젝트가 들어 있다. 압축을 풀고 `contract-page` 폴더에서 실행한다.

```bash
mvn test package
java -jar target/contract-page-1.0.0.jar
```

Spring Boot 4.2.0, Maven 3.9.12, JDK 27에서 실행했다. `pom.xml`의 Java 대상 버전은 21이다. 실행에는 JDK 21 이상과 Maven이 필요하다. 서버는 `127.0.0.1:8080`에만 연결을 받는다.

필요한 의존성은 `spring-boot-starter-webmvc`, `spring-boot-starter-validation`, `spring-boot-starter-data-jpa`, H2다. 테스트에는 `spring-boot-starter-webmvc-test`를 쓴다. 버전은 Boot 부모 POM이 정한다.

앱이 시작하면 H2 메모리 DB에 노트 다섯 개를 넣는다. 앱을 종료하면 데이터는 사라진다. 검증 실습에 필요한 저장소까지 소스에 포함했다.

## DTO에서 입력 규칙을 선언한다

**DTO**는 요청이나 응답에 필요한 값만 담는 객체다. 요청 DTO에는 제목만 둔다. 클라이언트가 ID나 작성 시각을 정하지 못하게 한다.

실행 소스의 `NoteController` 안에 다음 record가 있다. record는 생성자와 접근자를 자바가 만들어 주는 데이터 타입이다.

```java
public record CreateNote(
	@NotBlank(message = "title must not be blank")
	@Size(max = 80, message = "title must be at most 80 characters")
	String title
) {}
```

`@NotBlank`는 `null`, 빈 문자열, 공백뿐인 문자열을 거부한다. `@Size`는 길이를 검사한다. 이 예제의 80은 자바 문자열 길이 기준이다. 사람이 보는 글자 수나 화면 너비를 뜻하지 않는다.

컨트롤러에서 `@Valid`로 검증을 시작한다. 아래 코드는 전체 프로젝트에 있는 메서드다.

```java
@PostMapping
ResponseEntity<NoteView> create(@Valid @RequestBody CreateNote input) {
	Note note = notes.save(new Note(input.title(), Instant.now()));
	return ResponseEntity.created(URI.create("/notes/" + note.getId()))
		.body(NoteView.of(note));
}
```

`@RequestBody`는 JSON을 DTO로 읽는다. 읽기가 끝나면 `@Valid`가 제약 조건을 검사한다. 이 메서드 구조에서는 검증 실패 시 `MethodArgumentNotValidException`이 발생한다.

```bash
curl -i http://127.0.0.1:8080/notes \
  -H 'Content-Type: application/json' \
  -d '{"title":"hello"}'
```

실행에서 `201`과 `Location: /notes/6`을 받았다. 응답에는 `id`, `title`, `createdAt`이 있다. 작성 시각은 서버에서 정하므로 실행할 때마다 달라진다.

{: .note }
DTO 검증과 DB 제약은 역할이 다르다. DTO는 HTTP 입력을 검사한다. 엔티티의 `nullable=false`, `length=80`은 저장 구조를 정한다. 다른 입력 경로도 DB를 쓴다면 그 경로의 검증도 필요하다.

## ProblemDetail로 오류의 모양을 맞춘다

`ProblemDetail`은 HTTP API의 문제를 표현하는 Spring 타입이다. `type`, `title`, `status`, `detail` 같은 표준 필드를 담는다. Spring MVC는 이 타입을 `application/problem+json`으로 응답한다.

오류 처리기는 `@RestControllerAdvice`에 모은다. 특정 컨트롤러의 정상 처리와 여러 API의 오류 응답을 각각 읽을 수 있다.

실행 소스 `ApiErrors`의 공통 생성 함수다.

```java
static ProblemDetail problem(HttpStatus status, String code, String detail) {
	var problem = ProblemDetail.forStatusAndDetail(status, detail);
	problem.setType(URI.create("urn:problem:" + code));
	problem.setTitle(code);
	return problem;
}
```

`urn:problem:invalid-fields`는 이 예제에서 정한 식별자다. Spring이 정해 준 코드가 아니다. 화면은 바뀔 수 있는 설명 문장보다 `type`으로 오류를 구분한다.

필드 오류는 확장 필드 `errors`에 넣는다. 받은 원문이나 거부된 값은 넣지 않는다.

```java
public record FieldIssue(String field, String message) {}

@ExceptionHandler(MethodArgumentNotValidException.class)
ProblemDetail invalid(MethodArgumentNotValidException ex) {
	var result = problem(HttpStatus.BAD_REQUEST,
		"invalid-fields", "Check the request fields.");
	List<FieldIssue> fields = ex.getBindingResult().getFieldErrors().stream()
		.map(error -> new FieldIssue(error.getField(), error.getDefaultMessage()))
		.sorted(Comparator.comparing(FieldIssue::field)
			.thenComparing(FieldIssue::message)).toList();
	result.setProperty("errors", fields);
	return result;
}
```

Spring의 JSON 지원은 `setProperty`로 추가한 값을 JSON 최상위에 펼친다. `properties.errors`가 아니라 `errors`로 읽는다. 정렬은 필드와 메시지 순서를 일정하게 만든다.

```bash
curl -i http://127.0.0.1:8080/notes \
  -H 'Content-Type: application/json' \
  -d '{"title":" "}'
```

실제로 받은 본문을 보기 좋게 펼치면 다음과 같다. JSON 객체의 필드 순서는 계약에 넣지 않는다.

```json
{
  "detail": "Check the request fields.",
  "status": 400,
  "title": "invalid-fields",
  "type": "urn:problem:invalid-fields",
  "errors": [{"field": "title", "message": "title must not be blank"}]
}
```

## 읽기 실패와 조회 실패를 구분한다

`{"title":" "}`는 JSON 문법이 맞다. 반면 `{`만 보내면 JSON을 DTO로 읽는 단계에서 실패한다. 이 경우에는 제목 검증까지 도달하지 않는다.

```java
@ExceptionHandler(HttpMessageNotReadableException.class)
ProblemDetail unreadable() {
	return problem(HttpStatus.BAD_REQUEST, "unreadable-body",
		"Send a readable JSON body.");
}

@ExceptionHandler(NoteMissing.class)
ProblemDetail missing() {
	return problem(HttpStatus.NOT_FOUND, "note-not-found",
		"The note does not exist.");
}
```

노트가 없다는 사실은 저장소 조회가 결정한다. `findById(id).orElseThrow(NoteMissing::new)`로 전용 예외를 던지고 `404`로 바꾼다.

| 입력 | 상태 | `type`의 끝부분 |
| --- | --- | --- |
| 제목이 공백, 누락 또는 81자 | 400 | `invalid-fields` |
| 깨진 JSON, 빈 본문, JSON `null` | 400 | `unreadable-body` |
| `GET /notes/999999` | 404 | `note-not-found` |
| 잘못된 페이지 번호나 크기 | 400 | `invalid-page` |
{: .compare}

이 네 가지는 소스 테스트와 실제 HTTP 요청에서 확인했다. `GET /notes/abc`처럼 경로의 숫자 변환이 실패하는 요청은 이 글의 사용자 정의 오류 계약 범위 밖이다. 모든 Spring MVC 오류를 같은 형태로 만들려면 `ResponseEntityExceptionHandler`까지 확장해야 한다.

노트 생성 요청 하나가 어느 응답으로 갈리는지 순서대로 보면 이렇다.

1. **요청 도착** `POST /notes`가 JSON 본문을 보낸다
2. **JSON을 DTO로 읽을 수 있나?**
   - 아니오: 깨진 JSON, 빈 본문, JSON `null`이면 `HttpMessageNotReadableException`이 나고 400 `unreadable-body`
   - 예: 다음 단계로
3. **`@Valid` 제약 조건을 통과했나?**
   - 아니오: `MethodArgumentNotValidException`이 나고 400 `invalid-fields`와 `errors` 배열
   - 예: 다음 단계로
4. **저장** 노트를 저장하고 `201`과 `Location`을 돌려준다
{: .logic-flow data-title="노트 생성 요청이 응답으로 갈리는 흐름"}

{: .warning }
`IllegalArgumentException` 전체를 `400`으로 바꾸지 않는다. 내부 코드의 잘못된 인수도 이 예외를 쓴다. 페이지 입력에는 다음 글의 `InvalidPage`처럼 뜻이 좁은 예외를 둔다. 예외의 `getMessage()`를 그대로 외부에 내보내지 않는다.

## MockMvc로 HTTP 계약을 검사한다

MockMvc는 실제 포트를 열지 않고 Spring MVC 요청 처리를 실행한다. JSON의 구조와 상태 코드를 한 번에 검사할 수 있다.

`ContractTest`에서 다음 요청을 실행했다.

```java
mvc.perform(post("/notes")
	.contentType(MediaType.APPLICATION_JSON)
	.content("{\"title\":\" \"}"))
	.andExpect(status().isBadRequest())
	.andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON))
	.andExpect(jsonPath("$.type").value("urn:problem:invalid-fields"))
	.andExpect(jsonPath("$.errors[0].field").value("title"));
```

테스트는 정상 생성, 제목 공백·누락·길이 초과, 깨진 JSON·빈 본문·`null`, 없는 노트, 페이지 경계를 다룬다. `ContractTest`의 테스트 메서드 5개와 다음 글의 `PaginationTest` 2개를 함께 실행한 결과다.

```text
Tests run: 7, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

별도로 실행 JAR을 띄워 `201`, 세 종류의 오류 본문, 페이지 오류 `400`을 HTTP로 확인했다. 본문 예시는 그 실행 결과다.

Spring Framework 7.1은 `ProblemDetail.instance`에 요청 경로를 자동으로 넣지 않는다. 이 예제도 `instance`를 정하지 않아 응답에서 생략된다. 이전 버전 예제의 경로 필드를 그대로 기대하면 테스트가 실패한다.

## 정리

입력 DTO는 허용할 값을 정한다. `@Valid`는 컨트롤러 진입 전에 그 값을 검사한다. `@RestControllerAdvice`는 읽기 실패, 필드 오류, 조회 실패를 서로 다른 문제 유형으로 응답한다.

다음 편에서는 같은 노트 API에 페이지 번호와 크기를 받고, `Page`와 `Slice`가 실행하는 SQL을 비교한다.

## 참고

- [Spring MVC 요청 검증](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-validation.html)
- [Spring MVC Error Responses와 ProblemDetail](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html)
- [Spring Boot 4.2 시스템 요구 사항](https://docs.spring.io/spring-boot/system-requirements.html)
