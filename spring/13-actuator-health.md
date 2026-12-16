---
title: "Actuator로 준비 상태와 생존 상태 나누기"
description: "Spring Boot Actuator의 readiness와 liveness를 나누고 의존 서비스 장애를 503으로 표시한다. health만 노출하고 세부 정보를 숨긴 상태를 MockMvc와 HTTP로 검증한다."
parent: "Spring"
study_group: operations
nav_order: 13
permalink: /spring/actuator-health/
date: 2026-12-02
first_written: 2026-12-02
last_modified_at: 2026-12-02
last_modified_date: 2026-12-02
seo:
  type: BlogPosting
tags: [Spring, Spring-Boot, Actuator, Health]
---

# Actuator로 준비 상태와 생존 상태 나누기
{: .no_toc }

{% include article-toc.md %}

앱 프로세스가 살아 있어도 필수 외부 서비스를 못 쓰면 새 요청을 처리하기 어렵다. 이때 요청 유입을 멈추는 판단과 앱을 재시작하는 판단을 구분하자.

Actuator는 앱 상태를 HTTP로 보여 준다. 이 예제에서는 의존 서비스가 내려간 상태를 만들고, readiness는 `503`, liveness는 `200`을 반환하게 한다.

## 두 상태를 먼저 구분한다

**readiness**는 지금 새 요청을 받을 준비가 되었는지 뜻한다. **liveness**는 앱 자체가 살아 있어 계속 실행할 수 있는지 뜻한다.

| 질문 | 검사 주소 | 이 예제의 장애 응답 |
| --- | --- | --- |
| 새 요청을 보내도 되는가 | `/actuator/health/readiness` | 503 DOWN |
| 앱 자체가 살아 있는가 | `/actuator/health/liveness` | 200 UP |
{: .compare}

외부 의존 서비스 장애를 liveness에 넣으면 외부 장애를 이유로 앱을 다시 시작하게 만들 수 있다. 이 예제는 의존 서비스 상태를 readiness에만 포함한다.

상태 주소가 응답한다고 트래픽이 자동으로 멈추지는 않는다. 로드 밸런서나 실행 플랫폼이 readiness 주소와 실패 기준을 사용하도록 설정해야 한다. 이 글은 그 판단에 쓸 HTTP 응답까지 만든다.

## 예제를 실행한다

[health 전체 소스 다운로드](/assets/examples/spring/health.zip)를 풀고 `health` 폴더에서 실행한다. Spring Boot 4.2.0, Maven 3.9.12, JDK 27에서 확인했다. Java 대상 버전은 21이다.

```bash
mvn test package
java -jar target/health-1.0.0.jar
```

POM은 `spring-boot-starter-webmvc`, `spring-boot-starter-actuator`, 테스트용 `spring-boot-starter-webmvc-test`를 사용한다. 기본 연결 주소는 `127.0.0.1:8082`다.

```bash
curl -i http://127.0.0.1:8082/actuator/health/readiness
curl -i http://127.0.0.1:8082/actuator/health/liveness
```

의존 서비스가 정상인 기본 설정에서는 두 요청 모두 `200`과 `{"status":"UP"}`을 반환했다.

이 소스는 외부 서비스를 실제로 호출하지 않는다. `demo.dependency-up` 값을 시작할 때 읽어 정상과 장애를 재현한다. 상태를 바꾸는 공개 HTTP API도 만들지 않는다.

## health만 HTTP로 노출한다

`application.properties`에서 다음처럼 설정한다.

```properties
server.address=127.0.0.1
server.port=8082
management.endpoints.web.exposure.include=health
management.endpoint.health.show-details=never
management.endpoint.health.show-components=never
management.endpoint.health.probes.enabled=true
management.endpoint.health.group.readiness.include=readinessState,dependency
management.endpoint.health.group.liveness.include=livenessState
```

`exposure.include=health`는 HTTP에 노출할 Actuator 엔드포인트를 정한다. `health` 아래의 그룹 주소는 계속 사용할 수 있다. `env`, `beans`, `configprops`, `metrics`는 이 설정에서 HTTP로 노출하지 않는다.

`show-details=never`는 상세 정보를 숨긴다. `show-components=never`는 개별 검사 이름과 상태도 숨긴다. 둘을 지정해 최상위 `status`만 확인하게 했다.

`probes.enabled=true`는 이 로컬 실행에서도 readiness와 liveness 그룹을 켠다. Kubernetes 환경 감지에 의존하지 않고 실습을 재현한다.

`readinessState`와 `livenessState`는 Spring Boot가 앱의 준비 상태와 생존 상태를 나타내는 검사다. 준비 상태 그룹에는 예제의 `dependency`를 추가하고, 생존 상태 그룹에는 넣지 않는다.

{: .warning }
HTTP 노출 설정은 인증 설정이 아니다. 이 앱에는 Spring Security가 없다. 실습은 loopback 주소에서만 받는다. 운영에서 외부 연결을 허용한다면 접근 경로와 인증 정책도 별도로 정해야 한다.

## 의존 서비스 상태를 readiness에 추가한다

`HealthIndicator`는 한 가지 상태 검사를 구현하는 인터페이스다. `health()`가 `Health.up()` 또는 `Health.down()`을 반환한다.

실행 프로젝트의 전체 구현이다. Spring Boot 4.2에서는 다음 `org.springframework.boot.health.contributor` 패키지를 사용한다.

```java
package example.health;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.health.contributor.Health;
import org.springframework.boot.health.contributor.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("dependency")
public class DependencyHealthIndicator implements HealthIndicator {
	private final boolean available;

	public DependencyHealthIndicator(
		@Value("${demo.dependency-up:true}") boolean available) {
		this.available = available;
	}

	@Override
	public Health health() {
		return available
			? Health.up().build()
			: Health.down()
				.withDetail("reason", "demo dependency unavailable")
				.build();
	}
}
```

빈 이름을 `dependency`로 정했으므로 그룹 설정에도 `dependency`를 적는다. 그룹 이름을 잘못 적어 상태 검사를 누락하지 않도록 이름을 맞춘다.

`withDetail`은 내부 검사 결과에 이유를 넣는다. 앞에서 세부 정보 출력을 막았으므로 HTTP 응답에는 이 문장이 나오지 않는다. 상태 코드와 공개 본문을 테스트로 함께 검사한다.

실제 외부 호출로 바꿀 때는 연결과 응답에 제한 시간을 둬야 한다. 이 Boolean 예제는 네트워크 지연, 재시도, 실제 의존 서비스의 복구를 검증하지 않는다.

## 장애 상태에서 503과 200을 비교한다

기존 앱을 종료한 뒤 장애 옵션으로 다시 실행한다.

```bash
java -jar target/health-1.0.0.jar --demo.dependency-up=false
```

```bash
curl -i http://127.0.0.1:8082/actuator/health/readiness
curl -i http://127.0.0.1:8082/actuator/health/liveness
curl -i http://127.0.0.1:8082/actuator/env
```

실제 HTTP 실행에서 얻은 상태와 본문이다. 포트만 바꾼 독립 프로세스로 정상과 장애를 각각 검증했다.

```text
/actuator/health/readiness -> 503 {"status":"DOWN"}
/actuator/health/liveness  -> 200 {"status":"UP"}
/actuator/env             -> 404
```

`DOWN`과 `OUT_OF_SERVICE`의 기본 HTTP 매핑은 `503`이다. readiness는 `dependency`의 DOWN을 포함하므로 실패한다. liveness는 외부 의존 상태를 포함하지 않아 UP을 유지한다.

이 설정에서 전체 `/actuator/health`도 장애 시 `503`이다. 전체 상태와 readiness 그룹은 주소와 구성 목적이 다르다. 트래픽 유입 판단에 쓸 그룹 주소를 명시한다.

두 그룹 주소가 다른 응답을 낸 과정을 순서대로 보면 이렇다.

1. **의존 상태 검사** `DependencyHealthIndicator`가 `demo.dependency-up` 값에 따라 `Health.up()` 또는 `Health.down()`을 반환한다
2. **어느 그룹 주소인가?**
   - readiness: `readinessState`와 `dependency`를 함께 본다. 다음 단계로
   - liveness: `livenessState`만 본다. 외부 의존 상태와 관계없이 200 UP
3. **`dependency`가 DOWN인가?**
   - 예: readiness는 503 DOWN
   - 아니오: readiness도 200 UP
4. **응답 본문** 세부 정보와 구성 요소를 숨겨 최상위 `status`만 보낸다
{: .logic-flow data-title="readiness와 liveness가 갈리는 흐름"}

## MockMvc로 공개 범위를 고정한다

장애 테스트는 `demo.dependency-up=false`로 Spring 컨텍스트를 시작한다. readiness의 실패와 liveness의 성공을 같은 테스트에서 검사한다.

```java
@SpringBootTest(properties = "demo.dependency-up=false")
@AutoConfigureMockMvc
class HealthTest {
	@Autowired MockMvc mvc;

	@Test
	void downDependencyBlocksReadinessButNotLiveness() throws Exception {
		mvc.perform(get("/actuator/health/readiness"))
			.andExpect(status().isServiceUnavailable())
			.andExpect(content().json("{\"status\":\"DOWN\"}"))
			.andExpect(jsonPath("$.components").doesNotExist())
			.andExpect(jsonPath("$.details").doesNotExist());
		mvc.perform(get("/actuator/health/liveness"))
			.andExpect(status().isOk())
			.andExpect(content().json("{\"status\":\"UP\"}"));
		mvc.perform(get("/actuator/health"))
			.andExpect(status().isServiceUnavailable())
			.andExpect(jsonPath("$.components").doesNotExist());
	}
}
```

별도 테스트는 `env`, `beans`, `configprops`, `metrics` 네 주소가 모두 `404`인지 확인한다. `HealthyTest`는 기본 설정에서 readiness가 `200 UP`인지 검사한다.

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

MockMvc는 MVC 응답을 검증한다. 실행 JAR을 실제로 띄운 HTTP 검증은 포트 연결, 자동 설정, 노출 주소가 함께 작동하는지도 확인했다. 실제 외부 서비스 장애를 만든 실험은 아니다.

## 정리

readiness에는 이 앱이 요청 처리에 필요한 의존 상태를 포함했다. liveness에는 앱 자체 상태만 남겼다. 세부 정보와 구성 요소를 숨기면서 HTTP 상태 코드로 준비 여부를 판단할 수 있다.

후속 실습에서는 Boolean 대신 실제 의존 서비스 호출을 연결할 수 있다. 연결 제한 시간과 실패 판정 기준을 정하고 같은 `503`, `200` 계약이 유지되는지 확인한다.

## 참고

- [Spring Boot Actuator 노출 설정과 상태 그룹](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Actuator health HTTP 응답](https://docs.spring.io/spring-boot/api/rest/actuator/health.html)
- [Spring Boot 4.2 시스템 요구 사항](https://docs.spring.io/spring-boot/system-requirements.html)
