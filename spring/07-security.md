---
title: "Spring Security 기초"
description: "인증과 인가의 차이, Spring Security의 필터 체인 구조, SecurityFilterChain 설정, 비밀번호 저장(BCrypt), 401과 403, @PreAuthorize 메서드 보안, CSRF와 세션 정책을 작은 예제와 실제 curl 응답·테스트로 설명합니다."
parent: Spring
study_group: contract
nav_order: 10
permalink: /spring/security/
date: 2026-11-27
first_written: 2026-11-27
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [Spring, Spring-Security, Authentication, Authorization]
---

# Spring Security 기초
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/20c6179a-52ce-4cb3-a477-446a24a7f92f/artifact/9ac4549b-5074-4eb5-b51e-27c76a0b4b94" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 25분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

지금까지 만든 할 일 API는 누구나 호출할 수 있다. 실제 서비스라면 "로그인한 사람만 자기 목록을 보고, 관리자만 삭제할 수 있다" 같은 규칙이 필요하다. **Spring Security**는 Spring 애플리케이션에 이런 보안 규칙을 거는 표준 모듈이다.

## 인증과 인가

보안 규칙은 두 질문으로 나뉜다.

| | 질문 | 실패하면 |
| --- | --- | --- |
| **인증(Authentication)** | 너는 누구냐? (로그인) | 401 Unauthorized |
| **인가(Authorization)** | 너는 이걸 해도 되냐? (권한) | 403 Forbidden |
{: .compare}

건물로 비유하면 인증은 출입증 확인, 인가는 "이 층에 들어갈 권한이 있나" 확인이다. 401은 이름과 달리 "인증 안 됨"이고, 403이 "권한 없음"이다.

## 동작 방식: 필터 체인

Spring Security는 컨트롤러 앞에 **필터(filter)** 여러 개를 줄 세워 둔다. 요청은 컨트롤러에 닿기 전에 이 필터들을 차례로 지나며, 인증 정보를 읽고, 규칙을 검사하고, 통과하지 못하면 그 자리에서 401이나 403으로 돌려보낸다.

```text
HTTP 요청
 → [인증 정보 읽기 필터 (Basic, 세션, JWT 등)]
 → [예외를 401/403 응답으로 바꾸는 필터]
 → [주소별 권한 검사 필터]
 → DispatcherServlet → 컨트롤러 (@PreAuthorize 검사)
```

스타터(`spring-boot-starter-security`)를 추가하면 Boot가 기본 접근 규칙과 임시 사용자를 구성한다. `SecurityFilterChain` 빈으로 접근 규칙을 바꾸고 `UserDetailsService` 빈으로 사용자를 바꾼다. 아래 예제에서는 두 빈을 모두 등록한다.

## 설정

예제는 로컬에서 `curl`로 호출하는 API다. 공개 주소 하나, 인증이 필요한 조회 주소 하나, 관리자 전용 삭제 주소 하나를 둔다.

```java
@Configuration
@EnableMethodSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .csrf(csrf -> csrf.disable()) // curl 전용 로컬 실습 설정
            .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS));
        return http.build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }

    @Bean
    UserDetailsService users(PasswordEncoder encoder) {
        var user = User.withUsername("kim").password(encoder.encode("user-pass")).roles("USER").build();
        var admin = User.withUsername("lee").password(encoder.encode("admin-pass")).roles("USER", "ADMIN").build();
        return new InMemoryUserDetailsManager(user, admin);
    }
}
```

| 설정 | 뜻 |
| --- | --- |
| `authorizeHttpRequests` | 주소별 규칙. 위에서부터 처음 맞는 규칙이 적용된다 |
| `permitAll()` / `authenticated()` | 누구나 / 로그인한 사람만 |
| `httpBasic` | `Authorization: Basic base64(아이디:비밀번호)` 헤더로 인증 |
| `csrf.disable()` | `curl`로 호출하는 로컬 실습에서 CSRF 검사를 끈다 |
| `STATELESS` | 서버에 로그인 세션을 만들지 않는다. 요청마다 인증 정보를 보낸다 |
| `UserDetailsService` | 사용자 정보를 찾는 곳. 예제는 메모리, 실제로는 DB |

구체적인 주소 규칙을 먼저 지정하고 나머지 주소를 처리하는 `anyRequest()`를 마지막에 둔다. 그 뒤에 `requestMatchers()`를 호출하면 설정 오류로 애플리케이션 시작에 실패한다.

## 비밀번호는 해시로 저장한다

비밀번호를 DB에 그대로 저장하면, DB가 유출되는 순간 모든 사용자의 비밀번호가 드러난다. 그래서 되돌릴 수 없는 **해시**로 바꿔 저장하고, 로그인할 때 입력값을 같은 방식으로 해시해 비교한다.

`PasswordEncoderFactories.createDelegatingPasswordEncoder()`는 기본으로 **BCrypt**를 쓴다. 저장 문자열은 다음 형식이다. 실제 앱 로그에는 해시나 비밀번호를 남기지 않는다.

```text
{bcrypt}$2a$10$…
```

| 부분 | 뜻 |
| --- | --- |
| `{bcrypt}` | 어떤 알고리즘으로 만들었는지. 나중에 알고리즘을 바꿔도 예전 값을 읽을 수 있다 |
| `$2a$` | BCrypt 버전 |
| `10` | 비용(반복 횟수의 지수). 클수록 계산이 느려져 무차별 대입이 어렵다 |
| 나머지 | salt와 해시 값 |

같은 비밀번호라도 salt가 매번 달라 저장값이 달라진다. 다른 알고리즘으로 저장하고 로그인 때 검증 설정을 갱신하는 예제는 [Argon2id로 비밀번호 저장하기]({{ '/pki/argon2id-password-storage/' | relative_url }})에서 볼 수 있다.

## 실제로 호출해 보기

[아래 예제 프로젝트](#실습-소스) 폴더에서 jar를 만들고 로컬 주소의 8090번 포트에 실행한다.

```bash
mvn -q package
java -jar target/secure-0.0.1.jar --server.address=127.0.0.1 --server.port=8090
```

다른 터미널에서 호출한다.

```text
$ curl -i localhost:8090/api/public/hello
HTTP/1.1 200
{"message":"누구나 볼 수 있음"}

$ curl -i localhost:8090/api/notes
HTTP/1.1 401
WWW-Authenticate: Basic realm="Realm", charset="UTF-8"

$ curl -i -u kim:user-pass localhost:8090/api/notes
HTTP/1.1 200
{"user":"kim","notes":["장보기","운동"]}

$ curl -i -u kim:wrong localhost:8090/api/notes
HTTP/1.1 401

$ curl -i -u kim:user-pass -X DELETE localhost:8090/api/notes/1
HTTP/1.1 403

$ curl -i -u lee:admin-pass -X DELETE localhost:8090/api/notes/1
HTTP/1.1 204
```

- 인증 정보 없이, 또는 비밀번호가 틀리면 401이다. 응답의 `WWW-Authenticate` 헤더가 "Basic 방식으로 인증하라"고 알려 준다.
- `kim`은 로그인에는 성공했지만 관리자가 아니라 삭제에서 403을 받았다.
- 컨트롤러의 `Principal`로 로그인한 사용자 이름(`kim`)을 받았다.

위 호출들이 갈린 지점을 요청 하나의 흐름으로 보면 이렇다.

1. **요청 도착** 컨트롤러에 닿기 전에 필터 체인을 차례로 지난다
2. **`/api/public/**` 주소인가?**
   - 예: `permitAll()`이라 인증 없이 통과한다. 200
   - 아니오: `anyRequest().authenticated()`라 로그인한 사람만 통과한다
3. **Basic 인증 정보가 맞나?**
   - 아니오: 인증 정보가 없거나 비밀번호가 틀리면 401과 `WWW-Authenticate` 헤더
   - 예: 다음 단계로
4. **삭제라면 `hasRole('ADMIN')`을 통과하나?**
   - 아니오: 관리자가 아닌 `kim`은 403
   - 예: 관리자 `lee`의 삭제는 204
5. **컨트롤러 실행** `Principal`로 로그인한 사용자 이름을 받는다
{: .logic-flow data-title="할 일 API 요청이 보안 규칙을 지나는 흐름"}

HTTP Basic은 요청마다 아이디와 비밀번호를 Base64로 인코딩해 보낸다. 위 HTTP 호출은 같은 컴퓨터에서만 하는 실습이다. 네트워크를 거치는 HTTP Basic은 TLS로 보호한다. 다른 인증 수단으로는 서버 세션 쿠키와 OAuth 2.0 액세스 토큰이 있다. JWT는 토큰을 표현하는 형식이다.

## 메서드 보안: @PreAuthorize

주소 규칙 대신 메서드에 직접 권한을 걸 수도 있다. 설정 클래스에 `@EnableMethodSecurity`를 붙이면 동작한다.

```java
@DeleteMapping("/api/notes/{id}")
@PreAuthorize("hasRole('ADMIN')")
public ResponseEntity<Void> delete(@PathVariable Long id) {
    return ResponseEntity.noContent().build();
}
```

`@PreAuthorize`도 [5편]({{ '/spring/transaction/' | relative_url }})의 `@Transactional`과 같은 **프록시** 방식으로 동작한다. 그래서 같은 클래스 안에서 직접 부르면 검사가 무시되는 함정도 똑같다. 서비스 계층에 걸면 컨트롤러 외의 입구(배치, 메시지 처리)에서 호출해도 같은 규칙이 적용된다.

`roles("ADMIN")`으로 만든 사용자는 내부적으로 `ROLE_ADMIN` 권한을 가지며, `hasRole('ADMIN')`은 이 `ROLE_` 접두사를 붙여 비교한다.

## CSRF와 세션 정책

**CSRF(Cross-Site Request Forgery)**는 사용자의 브라우저에 이미 저장된 인증 정보를 이용해 사용자가 의도하지 않은 요청을 보내게 하는 공격이다. 세션 쿠키 외에 브라우저가 기억한 HTTP Basic 자격 증명도 요청에 자동으로 실릴 수 있다.

| 요청에 인증 정보를 넣는 방식 | CSRF 방어 |
| --- | --- |
| 브라우저가 세션 쿠키나 HTTP Basic 자격 증명을 자동으로 보낸다 | CSRF 검사를 켜 둔다 |
| 브라우저 밖 클라이언트가 인증 헤더를 명시적으로 넣고, API는 브라우저가 자동으로 보내는 인증 정보를 받지 않는다 | CSRF 검사를 끌 수 있다 |

예제는 브라우저를 쓰지 않는 로컬 호출만 가정한다. `STATELESS`는 Spring Security가 세션에서 인증 정보를 읽거나 만들지 않는 설정이다. 브라우저가 인증 정보를 보내는 방식은 그대로이므로, CSRF를 별도로 판단한다.

## 테스트

`spring-boot-starter-security-test`를 추가하면 `@WithMockUser`로 로그인한 사용자를 흉내 낼 수 있다.

```java
@SpringBootTest
@AutoConfigureMockMvc
class SecurityTest {

    @Autowired
    MockMvcTester mvc;

    @Test
    void 로그인_안하면_401() {
        assertThat(mvc.get().uri("/api/notes")).hasStatus(401);
    }

    @Test
    @WithMockUser(username = "kim", roles = "USER")
    void 일반_사용자는_삭제_403() {
        assertThat(mvc.delete().uri("/api/notes/1")).hasStatus(403);
    }

    @Test
    @WithMockUser(username = "lee", roles = {"USER", "ADMIN"})
    void 관리자는_삭제_204() {
        assertThat(mvc.delete().uri("/api/notes/1")).hasStatus(204);
    }
}
```

```text
[INFO] Tests run: 5, Failures: 0, Errors: 0, Skipped: 0
[INFO] BUILD SUCCESS
```

보안 규칙은 "허용돼야 하는 경우"보다 **"막혀야 하는 경우"**를 꼭 테스트한다. 규칙 순서를 바꾸다 관리자 전용 주소가 열려도, 허용 케이스 테스트만으로는 알아챌 수 없다.

## 정리

- 인증은 "누구냐"(실패 시 401), 인가는 "해도 되냐"(실패 시 403)다.
- Spring Security는 컨트롤러 앞의 필터 체인으로 동작하고, 규칙은 `SecurityFilterChain` 빈으로 정한다. 규칙은 좁은 것부터 쓴다.
- 비밀번호는 `{bcrypt}` 같은 접두사가 붙은 해시로 저장한다.
- `@PreAuthorize` 메서드 보안도 프록시 방식이라 같은 클래스 내부 호출에서는 동작하지 않는다.
- 브라우저가 인증 정보를 자동으로 실어 보내는 서비스에서는 CSRF 방어를 켜 둔다.
- 막혀야 하는 경우(401, 403)를 테스트한다.
{: .summary}

## 실습 소스

별도 예제 프로젝트다. 파일을 같은 폴더 구조로 내려받고 `mvn test`로 테스트 5개를 실행한다. 서버 실행 인자는 [호출 예제](#실제로-호출해-보기)에 있다.

- [pom.xml]({{ '/assets/examples/spring/secure/pom.xml' | relative_url }})
- [SecurityConfig.java]({{ '/assets/examples/spring/secure/src/main/java/com/example/secure/SecurityConfig.java' | relative_url }})
- [NoteController.java]({{ '/assets/examples/spring/secure/src/main/java/com/example/secure/NoteController.java' | relative_url }})
- [SecureApplication.java]({{ '/assets/examples/spring/secure/src/main/java/com/example/secure/SecureApplication.java' | relative_url }})
- [SecurityTest.java]({{ '/assets/examples/spring/secure/src/test/java/com/example/secure/SecurityTest.java' | relative_url }})

## 참고

- [Spring Security Reference: Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security Reference: Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference: Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html)
- [Spring Security Reference: CSRF](https://docs.spring.io/spring-security/reference/features/exploits/csrf.html)
