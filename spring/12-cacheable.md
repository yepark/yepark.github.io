---
title: "@Cacheable로 반복 조회 줄이고 오래된 값 지우기"
description: "Caffeine의 최대 항목 수와 만료 시간을 설정하고 @Cacheable 적중, 오래된 값, @CacheEvict, 자기 호출을 저장소 조회 횟수로 검증한다."
parent: "Spring"
study_group: operations
nav_order: 12
permalink: /spring/cacheable/
date: 2026-12-02
first_written: 2026-12-02
last_modified_at: 2026-12-02
last_modified_date: 2026-12-02
seo:
  type: BlogPosting
tags: [Spring, Spring-Boot, Cache, Caffeine]
---

# @Cacheable로 반복 조회 줄이고 오래된 값 지우기
{: .no_toc }

{% include article-toc.md %}

같은 책 제목을 두 번 조회했는데 저장소는 한 번만 읽게 만들자. `@Cacheable`은 메서드 결과를 저장하고, 같은 키로 다시 요청하면 저장한 값을 반환한다.

**캐시**는 원본에서 다시 읽는 대신 재사용할 값을 보관하는 저장소다. 원본이 바뀐 뒤에도 예전 값을 돌려줄 수 있으므로, 저장하는 규칙과 지우는 규칙을 함께 정해야 한다.

## 조회 횟수를 확인할 예제를 실행한다

[cache 전체 소스 다운로드](/assets/examples/spring/cache.zip)를 풀고 `cache` 폴더에서 실행한다. Spring Boot 4.2.0, Maven 3.9.12, JDK 27에서 검증했다. Java 대상 버전은 21이다.

```bash
mvn test package
java -jar target/cache-1.0.0.jar
```

웹 요청은 `127.0.0.1:8081`에만 연결된다. 책 1의 첫 제목은 `first`다.

```bash
curl http://127.0.0.1:8081/books/1
curl http://127.0.0.1:8081/books/1
```

두 HTTP 요청에서 모두 `200`과 본문 `first`를 확인했다. 응답만 같다고 캐시 적중을 증명할 수는 없다. 아래 테스트에서 원본 저장소의 조회 횟수까지 검사한다.

예제는 DB 대신 `BookStore`의 `ConcurrentHashMap`에 제목을 보관한다. `load`는 호출될 때마다 `AtomicInteger` 조회 횟수를 올린다. `save`는 원본 값을 바꾸고, `reads`는 조회 횟수를 반환한다.

{: .note }
이 예제는 성능 측정이 아니다. 저장소 호출이 생략되는지 확인한다. Map 조회를 캐시했을 때 응답 시간이 얼마나 줄어드는지는 측정하지 않았다.

## 캐시 저장소와 한계를 설정한다

POM에는 `spring-boot-starter-cache`와 `com.github.ben-manes.caffeine:caffeine`을 넣는다. 웹 실행과 테스트 의존성도 압축 파일에 들어 있다.

앱의 `@EnableCaching`이 캐시 애너테이션 처리를 켠다. 이 독립 실습 앱은 전체 컨텍스트 테스트에서도 캐시가 필요하므로 Application에 붙였다.

```java
@SpringBootApplication
@EnableCaching
public class Application {
	public static void main(String[] args) {
		SpringApplication.run(Application.class, args);
	}
}
```

`application.properties`에서 사용할 캐시 이름과 보관 정책을 정한다.

```properties
spring.cache.type=caffeine
spring.cache.cache-names=books
spring.cache.caffeine.spec=maximumSize=1000,expireAfterWrite=60s
```

`maximumSize=1000`은 항목 수의 상한 정책이다. 메모리 바이트 수를 제한하는 값은 아니다. `expireAfterWrite=60s`는 값을 넣거나 교체한 시각부터 60초 뒤 만료시키는 정책이다. 읽을 때마다 수명을 연장하지 않는다.

Spring의 캐시 추상화는 애너테이션과 `CacheManager` 같은 공통 API를 제공한다. 실제 저장과 만료는 여기서 선택한 Caffeine이 맡는다.

{: .warning }
이 Caffeine 캐시는 프로세스 메모리에 있다. 서버를 두 개 띄우면 캐시도 두 개다. 한 서버의 `@CacheEvict`가 다른 서버의 값을 지우지는 않는다. 앱을 재시작하면 캐시 내용은 사라진다.

## 같은 키의 두 번째 호출은 원본을 읽지 않는다

서비스의 `title` 메서드에 캐시 이름과 키를 적는다.

```java
@Service
public class BookService {
	private final BookStore store;
	public BookService(BookStore store) { this.store = store; }

	@Cacheable(cacheNames = "books", key = "#id")
	public String title(long id) {
		return store.load(id);
	}

	@CacheEvict(cacheNames = "books", key = "#id")
	public void rename(long id, String title) {
		store.save(id, title);
	}

	public String internalTitle(long id) {
		return title(id);
	}
}
```

`#id`는 메서드 인수를 참조하는 Spring 표현식이다. 같은 `id`이면 같은 캐시 항목을 찾는다. 기본 키 생성에 의존하지 않고 조회와 삭제에서 같은 키를 적었다.

`CacheTest`는 테스트마다 캐시를 비우고 원본을 `first`로 초기화한다. 다음은 적중을 검사하는 테스트의 핵심이다.

```java
assertThat(books.title(1)).isEqualTo("first");
assertThat(books.title(1)).isEqualTo("first");
assertThat(store.reads()).isEqualTo(1);
```

실제 출력이다.

```text
CACHE hit: two calls, store reads=1
```

첫 호출은 캐시에 값이 없어 `store.load`를 실행한다. 그 결과를 저장한다. 두 번째 호출은 저장한 값을 반환하므로 `store.load`를 실행하지 않는다.

캐시는 같은 이름과 키로 결과를 재사용한다. 이 예제를 사용자별 책 목록으로 바꾼다면 사용자 구분도 키에 반영해야 한다. 현재 예제에는 사용자별 값이 없다.

## 원본만 바꾸면 오래된 값이 남는다

원본 저장소를 직접 바꾸는 테스트를 실행한다. 캐시는 그 변경을 감지하지 못한다.

```java
books.title(1);
store.save(1, "outside");
assertThat(books.title(1)).isEqualTo("first");

books.rename(1, "changed");
assertThat(books.title(1)).isEqualTo("changed");
assertThat(store.reads()).isEqualTo(2);
```

`store.save` 직후 조회는 예전 제목 `first`다. `books.rename`은 저장 후 `@CacheEvict`로 같은 ID의 캐시 항목을 지운다. 다음 조회는 원본의 `changed`를 다시 읽는다.

```text
CACHE stale=first, after eviction=changed, store reads=2
```

`@CacheEvict`의 기본 삭제 시점은 메서드가 정상적으로 끝난 뒤다. 이 예제는 메모리 저장소라 DB 트랜잭션이 없다. DB에 적용할 때는 메서드 반환과 트랜잭션 커밋 시점을 함께 검토해야 한다.

만료 시간도 오래된 값을 줄이는 장치지만, 변경 직후 최신 값을 보장하지는 않는다. 이 예제에서 외부 변경만 일어나면 만료 또는 삭제 전까지 예전 값을 읽을 수 있다.

## 자기 메서드를 부르면 캐시가 적용되지 않는다

기본 캐시 처리는 Spring 프록시를 사용한다. **프록시**는 원래 객체를 호출하기 전에 캐시를 확인하는 대리 객체다. 다른 빈이 `books.title(1)`을 호출할 때 이 대리 객체를 거친다.

같은 객체 안의 `internalTitle`이 `title`을 부르면 프록시를 거치지 않는다. 메서드에 애너테이션이 붙어 있어도 캐시 처리가 실행되지 않는다.

```java
books.internalTitle(1);
books.internalTitle(1);
assertThat(store.reads()).isEqualTo(2);
assertThat(manager.getCache("books").get(1L)).isNull();
```

실제 출력은 다음과 같다.

```text
CACHE self invocation: two calls, store reads=2
```

호출 구조를 바꿔 캐시가 필요한 작업을 별도 서비스 빈으로 분리하면 외부 호출 경로를 만들 수 있다. 여기서는 실패 조건을 보여 주기 위해 자기 호출 메서드를 남겼다. 컨트롤러는 `title`을 외부 호출한다.

직접 `new BookService(store)`로 만든 객체도 Spring 프록시가 아니다. 테스트는 `@Autowired`로 받은 빈을 사용한다.

## 만료는 시간을 기다리지 않고 검사한다

테스트는 실제 캐시 설정에서 최대 크기가 1000이고 쓰기 후 만료가 60초인지 검사한다. 만료 동작 자체는 별도 Caffeine 캐시에 조절 가능한 시계를 넣어 확인한다.

```java
var nanos = new AtomicLong();
var cache = Caffeine.newBuilder()
	.maximumSize(2)
	.expireAfterWrite(Duration.ofSeconds(60))
	.ticker(nanos::get)
	.build();
cache.put(1L, "old");
assertThat(cache.getIfPresent(1L)).isEqualTo("old");
nanos.set(Duration.ofSeconds(61).toNanos());
assertThat(cache.getIfPresent(1L)).isNull();
```

실제 61초를 기다리는 테스트가 아니다. `ticker`가 읽을 나노초 값을 바꾼다. 0초에는 값이 있고, 61초에는 조회되지 않았다.

```text
CACHE expiry: present at 0s, absent at 61s
Tests run: 5, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

이 다섯 테스트는 적중, 원본 변경과 삭제, 자기 호출, 실제 설정, 조절 가능한 시계의 만료를 검사한다. 만료된 항목의 내부 메모리 정리 시점과 조회 시 만료 판정은 구분해야 한다. 이 테스트는 조회 시 값을 반환하지 않는 동작을 확인한다.

## 정리

`@Cacheable`은 같은 키의 반복 호출에서 원본 조회를 생략한다. Caffeine의 크기와 만료 정책은 보관 한계를 정한다. 원본 변경에는 `@CacheEvict`가 필요하고, 프록시를 거치지 않는 자기 호출에는 캐시가 적용되지 않는다.

다음 편에서는 서버가 요청을 받을 준비가 됐는지 Actuator의 readiness와 liveness로 확인한다.

## 참고

- [Spring Cache 애너테이션과 자기 호출](https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html)
- [Spring Boot Caffeine 설정](https://docs.spring.io/spring-boot/reference/io/caching.html)
- [Caffeine의 크기 제한과 만료 정책](https://github.com/ben-manes/caffeine/wiki/Eviction)
