---
title: "Page와 Slice로 목록을 나누고 SQL 확인하기"
description: "Spring Data JPA의 Page와 Slice를 같은 H2 데이터로 비교한다. 안정된 정렬, 페이지 입력 제한, offset 경계와 count SQL을 MockMvc로 검증한다."
parent: "Spring"
study_group: data
nav_order: 8
permalink: /spring/pagination/
date: 2026-12-02
first_written: 2026-12-02
last_modified_at: 2026-12-02
last_modified_date: 2026-12-02
seo:
  type: BlogPosting
tags: [Spring, Spring-Data-JPA, Pagination, SQL]
---

# Page와 Slice로 목록을 나누고 SQL 확인하기
{: .no_toc }

{% include article-toc.md %}

노트 다섯 개를 한 번에 두 개씩 보여 주자. 첫 요청은 두 개를 돌려주고, 다음 요청은 그 뒤의 두 개를 돌려준다. 이때 “전체 몇 페이지인가”와 “다음 묶음이 있는가”는 서로 다른 질문이다.

Spring Data의 `Page`는 전체 개수와 페이지 수를 제공한다. `Slice`는 다음 묶음이 있는지를 제공한다. 같은 목록이라도 화면에 필요한 정보에 따라 반환 타입을 고른다.

## 같은 데이터로 두 API를 실행한다

[contract-page 전체 소스 다운로드](/assets/examples/spring/contract-page.zip)는 [요청 검증 글](/spring/api-validation-errors/)과 공유한다. 새로 압축을 풀어 실행하면 노트가 다섯 개 들어 있다.

```bash
mvn test package
java -jar target/contract-page-1.0.0.jar
```

실행 환경은 Spring Boot 4.2.0, Maven 3.9.12, JDK 27이다. Java 대상 버전은 21이다. H2 메모리 DB를 쓰므로 새 프로세스로 실행하면 초기 데이터부터 시작한다.

두 API의 요청 규칙은 같다. 페이지 번호는 0부터 시작한다.

| 요청 값 | 기본값 | 허용 범위 |
| --- | --- | --- |
| `page` | 0 | 0 이상, int 범위 |
| `size` | 2 | 1 이상 100 이하 |
| `page * size` | 0 | 2,147,483,647 이하 |

```bash
curl 'http://127.0.0.1:8080/notes?page=0&size=2'
curl 'http://127.0.0.1:8080/notes/slice?page=0&size=2'
```

`/notes`는 `totalElements`, `totalPages`를 보낸다. `/notes/slice`는 `hasNext`를 보낸다. 엔티티나 Spring의 `PageImpl`을 직접 JSON으로 내보내지 않고, 응답 record에서 공개할 필드를 정한다.

## 같은 시각에는 ID로 순서를 정한다

초기 노트 다섯 개의 `createdAt`은 모두 `2026-12-02T00:00:00Z`다. 작성 시각만 내림차순으로 정렬하면 같은 시각끼리의 순서는 정해지지 않는다.

예제는 시각 다음에 고유 ID를 내림차순으로 정렬한다. 고유한 열까지 비교해야 동률이 남지 않는다.

```java
public PageRequest request() {
	return PageRequest.of(page, size,
		Sort.by("createdAt").descending()
			.and(Sort.by("id").descending()));
}
```

테스트에서 같은 시각의 노트를 다섯 개 넣고 요청한 결과다.

```text
page=0, size=2: same-5, same-4
page=1, size=2: same-3, same-2
page=2, size=2: same-1
```

`PaginationTest`는 앞의 두 페이지 제목을 MockMvc로 검사한다. Slice의 마지막 페이지에는 한 개가 있고 `hasNext=false`임도 검사한다.

{: .warning }
고유 ID 정렬은 데이터가 그대로일 때 순서를 고정한다. 첫 페이지를 읽은 뒤 앞쪽에 새 노트가 들어오면 offset 기준 다음 페이지가 밀릴 수 있다. 여러 요청을 하나의 스냅샷으로 만드는 기능은 아니다.

## 페이지 입력을 DB에 보내기 전에 제한한다

페이지 크기를 무제한으로 받으면 요청 한 번에 많은 행을 읽는다. 예제는 크기를 100으로 제한한다. 이 숫자는 실습 API가 정한 정책이다.

페이지 입력은 문자열로 받은 뒤 `PageInput.parse`에서 한 번 검사한다. 숫자가 아니거나 범위를 벗어나면 전용 `InvalidPage`를 던진다.

```java
public static PageInput parse(String pageText, String sizeText) {
	long page;
	long size;
	try {
		page = Long.parseLong(pageText);
		size = Long.parseLong(sizeText);
	} catch (NumberFormatException ex) {
		throw new InvalidPage();
	}
	if (page < 0 || page > Integer.MAX_VALUE || size < 1 || size > 100
			|| page * size > Integer.MAX_VALUE) {
		throw new InvalidPage();
	}
	return new PageInput((int) page, (int) size);
}
```

**offset**은 앞에서 건너뛸 행 수다. 페이지 번호에 크기를 곱한다. `page=3`, `size=20`이면 앞의 60행을 건너뛴다.

`PageRequest`의 페이지 번호는 int이지만 offset은 long이다. JPA의 `setFirstResult`는 int를 받으므로 이 예제에서는 offset도 int 최댓값 이하로 제한한다.

위 코드의 곱셈은 long으로 계산한다. `||`는 앞 조건이 참이면 뒤를 계산하지 않는다. 곱셈에 도달할 때는 이미 `page <= Integer.MAX_VALUE`, `size <= 100`이므로 long 곱셈도 넘치지 않는다.

`PageInput.parse`가 입력을 거르는 순서는 이렇다.

1. **문자열 입력** `page`와 `size`를 문자열로 받는다
2. **숫자로 읽을 수 있나?**
   - 아니오: `NumberFormatException`을 잡아 `InvalidPage`를 던진다
   - 예: long으로 바꿔 다음 단계로
3. **범위 안인가?** `page`는 0 이상 int 범위, `size`는 1 이상 100 이하, `page * size`는 int 최댓값 이하
   - 아니오: `InvalidPage`를 던진다. advice가 400 `urn:problem:invalid-page`로 응답한다
   - 예: 다음 단계로
4. **PageInput** int로 바꾼 값으로 `PageInput`을 만들고 DB 조회에 쓴다
{: .logic-flow data-title="페이지 입력을 DB에 보내기 전 검사하는 흐름"}

| 요청 | 결과 |
| --- | --- |
| `page=-1&size=2` | 400 |
| `page=abc&size=2` | 400 |
| `page=0&size=0` | 400 |
| `page=0&size=101` | 400 |
| `page=21474837&size=100` | 400, offset 초과 |
| `page=21474836&size=100` | 200, 빈 목록 |
{: .compare}

이 경계값은 `ContractTest`에서 실제 MVC 요청으로 검사했다. 허용된 큰 offset이 빠르다는 뜻은 아니다. H2의 작은 데이터로 범위 검사와 응답만 확인했다.

`InvalidPage`는 앞 글의 advice가 `urn:problem:invalid-page`로 응답한다. 내부 프로그래밍 오류까지 입력 오류로 취급하지 않도록 `IllegalArgumentException` 전체를 잡지 않는다.

## Page는 전체 개수까지 반환한다

저장소는 `JpaRepository<Note, Long>`을 상속한다. `findAll(Pageable)`로 페이지를 조회한다.

```java
var input = PageInput.parse(page, size);
var result = notes.findAll(input.request());
return new PageView(result.map(NoteView::of).getContent(),
	input.page(), input.size(),
	result.getTotalElements(), result.getTotalPages());
```

응답 record는 다음 모양이다. 각 노트의 `NoteView`에는 `id`, `title`, `createdAt`이 있다.

```java
public record PageView(
	List<NoteView> content,
	int page,
	int size,
	long totalElements,
	int totalPages
) {}
```

다섯 행에서 첫 두 행을 요청하면 전체 5개, 전체 3페이지다. `PaginationTest`는 이 값을 검사하고 Hibernate의 `StatementInspector`로 SQL을 수집한다.

실제로 수집한 첫 페이지 SQL이다.

```sql
select n1_0.id,n1_0.created_at,n1_0.title from note n1_0
order by n1_0.created_at desc,n1_0.id desc
 offset ? rows fetch first ? rows only
select count(n1_0.id) from note n1_0
```

첫 쿼리는 목록을 읽는다. 두 번째 쿼리는 전체 행 수를 센다. 테스트 데이터는 페이지를 가득 채우고도 행이 남도록 만들었다.

`Page`가 언제나 count SQL을 실행한다고 일반화하면 안 된다. Spring Data는 읽은 행 수로 전체 개수를 알 수 있는 경우 count를 생략할 수 있다. 여기서는 이 데이터와 첫 페이지 요청에서 두 SQL이 나온 사실을 확인했다.

## Slice는 다음 묶음 여부만 반환한다

저장소에 Slice 반환 메서드를 선언한다. 양수 ID만 있는 이 예제에서 `id > 0`은 전체 노트를 고르는 조건이다.

```java
public interface NoteRepository extends JpaRepository<Note, Long> {
	Slice<Note> findByIdGreaterThan(long id, Pageable pageable);
}
```

컨트롤러는 같은 정렬과 입력 검사를 쓴다.

```java
var input = PageInput.parse(page, size);
var result = notes.findByIdGreaterThan(0, input.request());
return new SliceView(result.map(NoteView::of).getContent(),
	input.page(), input.size(), result.hasNext());
```

Spring Data는 Slice 조회에서 요청 크기보다 한 행 더 읽어 다음 묶음 여부를 판단한다. 화면에는 요청한 크기만 반환한다. 이 구현의 첫 페이지에서 수집한 SQL은 하나다.

```sql
select n1_0.id,n1_0.created_at,n1_0.title from note n1_0
where n1_0.id>? order by n1_0.created_at desc,n1_0.id desc
fetch first ? rows only
```

테스트는 수집한 SQL이 하나이며 `count(`가 없음을 검사한다. 응답에 `totalElements`가 없고 `hasNext=true`인 것도 확인한다.

{: .note }
Slice도 이 예제에서는 offset 페이지 방식이다. count를 없애도 뒤쪽 페이지까지 건너뛰는 비용은 남는다. 다음 목록을 커서로 읽는 keyset 방식은 별도 설계가 필요하다.

## 실행 결과를 확인한다

공유 프로젝트의 `mvn test package` 결과다. SQL 검사는 `PaginationTest`의 테스트 메서드 두 개에 포함된다.

```text
Tests run: 7, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

실행 JAR에 노트를 하나 추가한 뒤 HTTP로도 확인했다. 이때 Page는 `totalElements=6`, `totalPages=3`, Slice는 `hasNext=true`였다. SQL 비교 테스트는 매번 별도로 다섯 행을 준비하므로 HTTP 실습 데이터와 섞이지 않는다.

## 정리

전체 페이지 수를 표시할 화면은 Page의 개수 정보가 필요하다. 다음 묶음만 이어 붙일 화면은 Slice의 `hasNext`로 충분하다. 두 경우 모두 입력 제한과 고유 ID를 포함한 정렬을 먼저 정한다.

- **Page** `totalElements`, `totalPages`를 보낸다. 이 예제의 첫 페이지에서는 목록 SQL과 count SQL이 함께 나갔다
- **Slice** `hasNext`를 보낸다. 요청 크기보다 한 행 더 읽어 판단하고, 첫 페이지 SQL은 하나였다
{: .card-grid}

다음 편에서는 같은 값을 반복해서 읽을 때 저장소 호출을 줄이는 `@Cacheable`을 실험한다.

## 참고

- [Spring Data JPA의 Page와 Slice 반환 타입](https://docs.spring.io/spring-data/jpa/reference/repositories/query-methods-details.html)
- [PageRequest API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/PageRequest.html)
- [Jakarta Persistence Query.setFirstResult](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/Query.html#setFirstResult(int))
