---
title: "Spring Boot에서 설정을 타입으로 읽고 검증하기"
description: "Spring Boot의 ConfigurationProperties로 YAML을 Java record에 묶고 개발·운영 프로파일, 환경 변수, 시작 시 입력 검증을 재현한다. 오타 키, 0초, 단위 없는 숫자처럼 오류 없이 지나가는 설정 실수를 실행해 보고 막는 방법을 정리한다."
parent: "Spring"
study_group: operations
nav_order: 11
permalink: /spring/configuration-properties/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-23
last_modified_date: 2026-12-23
seo:
  type: BlogPosting
tags: [Spring, Spring-Boot, Configuration, Validation]
---

# Spring Boot에서 설정을 타입으로 읽고 검증하기
{: .no_toc }

{% include article-toc.md %}

개발 환경에서는 노트 서버 응답을 `500ms`, 운영 환경에서는 `2s`까지 기다린다고 하자. 설정 파일에 `2s`라고 쓰면 Spring Boot가 이를 `Duration`으로 바꾼다. 재시도 횟수에 `-1`을 넣으면 애플리케이션은 시작에 실패한다.

여러 설정값을 하나의 객체로 묶는 일을 **바인딩**이라고 한다. `@ConfigurationProperties`로 `notes` 아래 값들을 모아 `NotesSettings`라는 Java `record`로 받는다.

## 설정 파일과 Java 타입을 연결한다

아래 파일을 빈 폴더 안에 만든다. 예제는 Spring Boot 4.2.0, Maven 3.9.11, JDK 21.0.13.1에서 실행했다(2026년 12월 24일 다시 실행해 아래 출력을 확인). 소스와 빌드 결과의 Java 대상 버전도 21이다.

`pom.xml`에 검증 스타터와 실행 가능한 jar를 만드는 플러그인을 넣는다.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.2.0</version>
    <relativePath/>
  </parent>
  <groupId>example</groupId>
  <artifactId>config-demo</artifactId>
  <version>0.0.1</version>
  <properties>
    <java.version>21</java.version>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
```

`src/main/resources/application.yml`에 공통 설정을 적는다.

```yaml
notes:
  timeout: 500ms
  max-retries: 2
```

`src/main/java/example/ConfigDemo.java`에 설정 타입과 실행 코드를 만든다.

```java
package example;

import java.time.Duration;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.validation.annotation.Validated;

@SpringBootApplication
@EnableConfigurationProperties(NotesSettings.class)
public class ConfigDemo {
    public static void main(String[] args) {
        SpringApplication.run(ConfigDemo.class, args);
    }

    @Bean
    ApplicationRunner printSettings(NotesSettings settings) {
        return args -> System.out.printf(
            "timeout-ms=%d, max-retries=%d%n",
            settings.timeout().toMillis(), settings.maxRetries()
        );
    }
}

@Validated
@ConfigurationProperties("notes")
record NotesSettings(@NotNull Duration timeout, @Min(0) int maxRetries) {}
```

`@EnableConfigurationProperties`는 `NotesSettings`를 Spring 컨테이너에 등록한다. `@ConfigurationProperties("notes")`는 `notes`를 설정 키의 접두어로 쓴다. Spring Boot의 **완화된 바인딩** 덕분에 YAML의 `max-retries`가 Java의 `maxRetries`와 연결된다.

`ApplicationRunner`는 애플리케이션이 시작할 때 설정값을 받아 숫자로 출력한다.

```bash
mvn -q package
java -jar target/config-demo-0.0.1.jar
```

```text
timeout-ms=500, max-retries=2
```

## 운영 프로파일과 환경 변수로 값을 바꾼다

**프로파일**은 실행할 때 골라 켤 수 있는 설정 묶음이다. `src/main/resources/application-prod.yml`을 추가한다.

```yaml
notes:
  timeout: 2s
```

같은 jar로 운영 프로파일을 켠 뒤 환경 변수와 명령줄 인자도 넣어 본다.

```bash
mvn -q package
java -jar target/config-demo-0.0.1.jar --spring.profiles.active=prod
NOTES_MAXRETRIES=4 java -jar target/config-demo-0.0.1.jar --spring.profiles.active=prod
NOTES_MAXRETRIES=4 java -jar target/config-demo-0.0.1.jar --spring.profiles.active=prod --notes.max-retries=5
```

```text
timeout-ms=2000, max-retries=2
timeout-ms=2000, max-retries=4
timeout-ms=2000, max-retries=5
```

`prod` 파일에서 지정한 `timeout`만 바뀌고 `max-retries`의 기본값은 이어진다. 그다음 환경 변수가 파일의 값을 덮는다. 같은 키를 명령줄 인자로 주면 명령줄 값이 환경 변수보다 우선한다.

1. **`application.yml`** `timeout: 500ms`, `max-retries: 2`
2. **`application-prod.yml`** `timeout`만 `2s`로 바꾼다
3. **환경 변수** `NOTES_MAXRETRIES=4`가 파일의 값을 덮는다
4. **명령줄 인자** `--notes.max-retries=5`가 환경 변수보다 우선한다
{: .flow}

{: .tip }
설정 키 `notes.max-retries`를 환경 변수 이름으로 바꿀 때 `.`은 `_`로 바꾸고 `-`는 지운다. 대문자로 쓰면 `NOTES_MAXRETRIES`가 된다.

## 잘못된 값은 시작할 때 찾는다

`@Validated`가 붙은 설정 타입은 바인딩할 때 제약 조건을 검사한다. `@NotNull`은 `timeout` 값이 필요한 경우에, `@Min(0)`은 재시도 횟수가 0 이상이어야 하는 경우에 쓴다.

```bash
NOTES_MAXRETRIES=-1 java -jar target/config-demo-0.0.1.jar
```

실제 오류 메시지에서 관련 줄만 뽑았다. 한국어 메시지는 JVM 로케일이 한국어일 때 나온다(`-Duser.language=ko`로도 같은 결과). 기본 로케일이 영어면 `must be greater than or equal to 0`으로 나온다.

```text
Property: notes.maxRetries
Value: "-1"
Reason: 0 이상이어야 합니다
```

단위를 적은 `500ms`나 `2s`를 쓰면 파일만 읽어도 시간의 단위를 알 수 있다. 값 자체에 추가 조건이 있다면 그 조건도 검증한다. 예를 들어 제한 시간을 0보다 크게 유지하려면 `@NotNull`에 양수 검사를 더한다.

애플리케이션이 시작하며 설정을 받는 순서를 모으면 이렇다.

1. **값 모으기** `notes` 접두어의 설정을 파일, 프로파일, 환경 변수, 명령줄에서 모은다
2. **바인딩** `2s`는 `Duration`으로, YAML의 `max-retries`는 `maxRetries`로 연결한다
3. **제약 조건을 지키나?** `@Validated`가 `@NotNull`, `@Min(0)`을 검사한다
   - 예: 애플리케이션이 시작되고 `ApplicationRunner`가 값을 출력한다
   - 아니오: 시작에 실패하고 `Property`, `Value`, `Reason`을 알려 준다
{: .logic-flow data-title="NotesSettings가 시작 시점에 만들어지는 흐름"}

## 오류 없이 지나가는 설정 실수

위 예제는 값이 틀리면 시작에 실패한다. 하지만 **오류 없이 엉뚱한 값으로 시작하는** 경우도 있다. 같은 jar로 실행해 확인했다(Spring Boot 4.2.0, JDK 21.0.13.1).

```bash
java -jar target/config-demo-0.0.1.jar --notes.max-retires=9        # retries를 retires로 잘못 씀
java -jar target/config-demo-0.0.1.jar --notes.timeout=0s
java -jar target/config-demo-0.0.1.jar --notes.timeout=500          # 단위 생략
java -jar target/config-demo-0.0.1.jar --notes.timeout=1.5s
java -jar target/config-demo-0.0.1.jar --spring.config.location=classpath:/only-timeout.yml
```

| 입력 | 결과 | 무엇이 문제인가 |
| --- | --- | --- |
| `--notes.max-retires=9` | `max-retries=2`로 시작 | 오타 키는 조용히 무시되고 파일의 값이 그대로 쓰인다 |
| `--notes.timeout=0s` | `timeout-ms=0`으로 시작 | `@NotNull`은 0초를 막지 않는다 |
| `--notes.timeout=500` | `timeout-ms=500` | 단위가 없으면 밀리초로 본다. 초를 뜻했다면 2,000배 짧아진다 |
| `--notes.timeout=1.5s` | 시작 실패: `'1.5s' is not a valid duration` | 간단한 형식은 정수만 받는다. `1500ms`나 `PT1.5S`로 쓴다 |
| `max-retries`가 빠진 설정 파일 | `max-retries=0`으로 시작 | `int`는 값이 없으면 0이 되고 `@Min(0)`을 통과한다 |
| `NOTES_MAX_RETRIES=4` | `max-retries=4` | 이 경우는 바인딩됐다. 그래도 문서가 권하는 이름은 `NOTES_MAXRETRIES`다 |
{: .compare}

세 군데를 고치면 앞의 네 가지 문제가 모두 시작 시점에 드러난다.

```java
import org.hibernate.validator.constraints.time.DurationMin;

@Validated
@ConfigurationProperties(prefix = "notes", ignoreUnknownFields = false)
record NotesSettings(
    @NotNull @DurationMin(millis = 1) Duration timeout,
    @NotNull @Min(0) Integer maxRetries
) {}
```

- `ignoreUnknownFields = false`: `notes` 아래에 `NotesSettings`가 모르는 키가 있으면 시작에 실패한다.
- `@DurationMin(millis = 1)`: Hibernate Validator가 제공하는 `Duration` 전용 제약이다. 검증 스타터에 들어 있다.
- `int` 대신 `Integer`와 `@NotNull`: 값이 빠졌을 때 0으로 채우지 않고 실패한다.

```text
== 오타 키
    Property: notes.max-retires
    Value: "9"
    Origin: "notes.max-retires" from property source "commandLineArgs"
    Reason: The elements [notes.max-retires] were left unbound.
== 0초
    Property: notes.timeout
    Value: "PT0S"
    Reason: must be longer than or equal to 1 milli
== 값 빠짐
    Property: notes.maxRetries
    Value: "null"
    Reason: must not be null
```

오류에 `Origin`이 함께 나와서 잘못된 값이 명령줄에서 왔는지 파일에서 왔는지 바로 알 수 있다. 앞의 한국어 메시지와 달리 영어로 나온 것은 이 실행의 JVM 로케일이 영어였기 때문이다.

`ignoreUnknownFields = false`는 오래된 키를 남겨 둔 채 배포하면 그 자체로 시작을 막는다. 키 이름을 바꿀 때는 새 키를 먼저 배포하고 옛 키를 지우는 순서로 옮긴다. [전체 예제](/assets/examples/spring/config-properties.zip)에는 이 엄격한 버전과 시험용 설정 파일이 들어 있다.

## 정리

- `@ConfigurationProperties`는 같은 접두어의 설정을 타입이 있는 객체로 묶는다.
- 기본 파일에 공통값을 두고 프로파일 파일에는 환경에 따라 바뀌는 키를 둔다.
- `@Validated`와 제약 조건으로 잘못된 설정을 애플리케이션 시작 시점에 찾는다.
- 오타 키, 0초, 단위 없는 숫자, 빠진 `int` 값은 기본 설정에서 오류 없이 지나간다. `ignoreUnknownFields = false`, `@DurationMin`, `Integer`와 `@NotNull`로 막는다.
{: .summary}

다음 글에서는 설정 파일과 함께 배포하는 SQL을 이용해 데이터베이스 구조를 변경한다. [Flyway로 DB 변경 이력 관리하기]({{ '/spring/flyway/' | relative_url }})

## 참고

- [Spring Boot 외부 설정과 타입 검증](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot 프로파일](https://docs.spring.io/spring-boot/reference/features/profiles.html)
- [Hibernate Validator: @DurationMin](https://docs.hibernate.org/stable/validator/reference/en-US/html_single/)
