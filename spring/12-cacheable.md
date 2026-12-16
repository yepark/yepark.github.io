---
title: "Spring Cacheable의 만료·무효화와 동시 캐시 미스 제어"
description: "Caffeine의 적중·만료·자기 호출을 검증하고, 동시 미스의 중복 조회와 sync=true의 같은 키 로딩 병합·오류 재시도를 실행으로 비교합니다."
parent: "Spring"
study_group: operations
nav_order: 12
permalink: /spring/cacheable/
date: 2026-12-02
first_written: 2026-12-02
last_modified_at: 2026-12-04
last_modified_date: 2026-12-04
seo:
  type: BlogPosting
tags: [Spring, Spring-Boot, Cache, Caffeine]
---

# Spring Cacheable의 만료·무효화와 동시 캐시 미스 제어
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

지금까지의 테스트를 `title` 호출 하나의 흐름으로 모으면 이렇다.

1. **호출** `books.title(1)`을 부른다
2. **프록시를 거쳤나?**
   - 아니오: `internalTitle` 같은 자기 호출이면 캐시 처리 없이 매번 `store.load`를 실행한다
   - 예: 다음 단계로
3. **`books` 캐시에 같은 키가 있나?**
   - 예: 저장한 값을 반환한다. `store.load`는 실행하지 않는다
   - 아니오: `store.load`로 원본을 읽고 그 결과를 저장한 뒤 반환한다
4. **무효화** `rename`은 저장 후 `@CacheEvict`로 같은 키를 지운다. 원본만 직접 바꾸면 예전 값이 남는다
{: .logic-flow data-title="@Cacheable 메서드 호출이 처리되는 흐름"}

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
기본 CacheTest: Tests run: 5, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

이 다섯 테스트는 적중, 원본 변경과 삭제, 자기 호출, 실제 설정, 조절 가능한 시계의 만료를 검사한다. 만료된 항목의 내부 메모리 정리 시점과 조회 시 만료 판정은 구분해야 한다. 이 테스트는 조회 시 값을 반환하지 않는 동작을 확인한다.

## 같은 키가 동시에 없으면 원본 조회도 중복될 수 있다

앞의 적중 테스트는 두 번 **순서대로** 조회했다. 두 요청이 동시에 들어와 둘 다 캐시가 없다고 판단하면, 기본 `@Cacheable`은 같은 작업을 중복 실행할 수 있다. 캐시 자체의 thread safety가 “값을 계산하는 메서드를 한 번만 호출한다”는 보장을 뜻하지는 않는다.

압축 파일의 `ConcurrentCacheTest`는 실제 Spring 캐시 프록시와 CaffeineCacheManager를 사용한다. 일반 캐시 테스트는 원본 로더 내부에서 두 스레드를 `CyclicBarrier(2)`로 기다리게 한다. 두 호출이 모두 로더에 도착해야 통과하므로, 첫 호출이 값을 저장한 뒤 두 번째가 읽는 순차 적중과 구분된다. 실행 결과 원본 조회는 두 번이었다.

이렇게 캐시가 비는 순간 같은 키의 원본 조회가 몰리는 현상을 cache stampede라고 부른다. 원본이 느린 DB나 외부 API라면 단순히 만료 시간을 두는 것으로 그 부하가 사라지지는 않는다.

## sync=true로 같은 키의 로딩을 합친다

```java
@Cacheable(cacheNames = "coalesced", key = "#p0", sync = true)
public String coalesced(long id) { return loader.load(id); }
```

위 메서드는 테스트용 `Reader` 빈의 일부다. `#p0`는 첫 번째 인수이며, 매개변수 이름 보존 설정과 관계없이 키를 지정하기 위해 사용했다. 메서드가 속한 클래스와 실행 가능한 테스트 전체는 소스에 있다.

`sync=true`는 캐시 제공자에게 같은 키의 조회와 계산을 동기화하도록 요청한다. 이 예제의 Caffeine에서는 같은 키의 로딩이 합쳐졌다. 8개 작업을 시작시키고 첫 로더가 끝나기 전까지 latch로 제어한 뒤 모든 결과를 확인했다. 모두 같은 값을 받았고 원본 조회 횟수는 1이었다.

```text
CACHE concurrent ordinary: callers=2, loader calls=2
CACHE concurrent sync: callers=8, loader calls=1
CACHE failed load retried: loader calls=2
Tests run: 8, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

기본 테스트 5개에 동시 미스·같은 키 병합·실패 재시도 3개를 추가해 JDK 27과 Maven 3.9.12에서 실행했다. timeout은 교착 시 테스트를 실패시키는 한계이며 속도를 측정한 값이 아니다.

{% include viz/bars.html title="같은 키 동시 미스에서 원본 로더 실행 횟수" data="기본 @Cacheable, 호출 2번:2|sync=true, 호출 8번:1" unit="번" note="ConcurrentCacheTest 실행 결과, 로컬 Caffeine" %}

`sync`에는 제약이 있다. Spring의 이 모드에서는 캐시 하나만 지정할 수 있고 `unless`를 사용할 수 없으며 다른 캐시 연산과 함께 선언할 수 없다. 또한 실제 지원과 동기화 범위는 제공자에 달려 있다. 이 로컬 Caffeine 테스트가 여러 서버의 분산 잠금까지 검증한 것은 아니다.

## 실패는 캐시 값이 아니며, 로딩 병합은 장애 차단기가 아니다

세 번째 테스트는 첫 로딩에서 예외를 던진다. 다음 호출은 원본을 다시 실행해 성공하고, 그 뒤 호출은 성공값에 적중한다. 그래서 세 번의 외부 호출 중 원본 실행은 두 번이었다. 이 경로에서 던진 예외는 캐시 값으로 저장되지 않았다.

원본 장애가 지속되면 후속 호출도 계속 원본에 접근할 수 있다. `sync=true`를 재시도 제한이나 circuit breaker 대신 사용할 수 없다. 반대로 오류를 문자열이나 빈 목록 같은 정상 반환값으로 바꾸면 그 값이 캐시에 저장될 수 있으므로, “없음”과 “조회 실패”를 같은 표현으로 합치지 않아야 한다.

같은 키를 기다리는 요청의 지연도 고려해야 한다. 로딩 병합은 원본 호출 수를 줄이는 대신 여러 호출이 하나의 느린 로딩 결과를 기다리게 한다. 외부 호출 timeout과 상위 요청의 시간 예산을 함께 설계해야 한다. 이 테스트는 취소 전파나 시간 예산을 구현하지 않는다.

## 키와 무효화의 정확성이 먼저다

사용자별 조회 결과를 `id` 하나로 캐시하면 다른 사용자가 같은 키의 값을 읽을 수 있다. 예제의 책 제목은 사용자별 데이터가 아니므로 이 키를 썼다. 테넌트, 사용자 권한, 언어, 조회 옵션이 결과에 영향을 주면 그 조건도 캐시 키와 무효화 규칙에 포함해야 한다. 권한 검사를 캐시된 결과만으로 대체하지 않는다.

쓰기 후 삭제와 조회가 경합하는 상황도 남는다. 조회가 예전 원본을 읽은 상태에서 쓰기와 캐시 삭제가 끝나고, 늦은 조회가 예전 값을 다시 캐시에 넣을 수 있다. 삭제 애너테이션 하나가 최신성의 모든 경쟁을 해결하지는 않는다. 데이터의 허용 stale 시간에 따라 버전이 포함된 키, 커밋 이후 무효화, 원본 변경 이벤트 등을 검토한다. 이 예제는 DB 커밋이나 여러 인스턴스의 경합을 재현하지 않는다.

TTL은 마지막 안전장치로 사용할 수 있지만 변경 직후의 정확성을 약속하지 않는다. 강한 최신성이 필요한 값이라면 캐시를 사용하지 않는 경로를 포함해 원본 시스템의 일관성 요구부터 정해야 한다.

## 정리

`@Cacheable`은 같은 키의 반복 호출에서 원본 조회를 생략한다. Caffeine의 크기와 만료 정책은 보관 한계를 정한다. 원본 변경에는 `@CacheEvict`가 필요하고, 프록시를 거치지 않는 자기 호출에는 캐시가 적용되지 않는다.

다음 편에서는 서버가 요청을 받을 준비가 됐는지 Actuator의 readiness와 liveness로 확인한다.

## 참고

- [Spring Cache 애너테이션과 자기 호출](https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html)
- [Spring Boot Caffeine 설정](https://docs.spring.io/spring-boot/reference/io/caching.html)
- [Caffeine의 크기 제한과 만료 정책](https://github.com/ben-manes/caffeine/wiki/Eviction)
