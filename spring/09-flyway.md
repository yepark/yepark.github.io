---
title: "Flyway로 DB 변경 이력 관리하기"
description: "Spring Boot와 Flyway로 H2 테이블을 만들고 기존 데이터를 유지하며 열을 추가한다. 같은 DB를 재시작하고 마이그레이션 체크섬 오류도 재현한다."
parent: "Spring"
study_group: data
nav_order: 7
permalink: /spring/flyway/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [Spring, Spring-Boot, Flyway, SQL]
---

# Flyway로 DB 변경 이력 관리하기
{: .no_toc }

{% include article-toc.md %}

노트 테이블에 `archived` 열을 추가한다고 하자. 이미 사용자 노트가 들어 있는 데이터베이스에는 `ALTER TABLE`이 필요하다. 새 환경의 빈 데이터베이스는 테이블을 만드는 `CREATE TABLE`부터 실행해야 한다.

**마이그레이션**은 데이터베이스의 구조나 데이터를 한 단계 바꾸는 작업이다. Flyway에 번호를 붙인 SQL 파일을 맡기면 데이터베이스마다 적용한 버전을 기록하고, 다음에 필요한 파일만 실행한다.

## V1로 첫 테이블을 만든다

Spring Boot 4.2.0, Maven 3.9.12, JDK 27에서 실행했다. 예제의 Java 대상 버전은 21이다. 아래 파일을 빈 폴더에 만든다.

`pom.xml`에 Flyway, JDBC, H2를 넣는다. H2는 개발용 데이터베이스다. 여기서는 프로세스가 종료되어도 행과 변경 이력이 남도록 파일에 저장한다.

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
  <artifactId>flyway-demo</artifactId>
  <version>0.0.1</version>
  <properties>
    <java.version>21</java.version>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-flyway</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
      <groupId>com.h2database</groupId>
      <artifactId>h2</artifactId>
      <scope>runtime</scope>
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

`src/main/resources/application.yml`에 파일형 H2 주소를 지정한다. `./data/notes`는 `java -jar`를 실행하는 폴더를 기준으로 한 경로다.

```yaml
spring:
  datasource:
    url: jdbc:h2:file:./data/notes
    username: sa
```

`src/main/resources/db/migration/V1__create_notes.sql`을 만든다. 두 개의 밑줄 앞은 버전 번호이고 뒤는 변경을 설명하는 이름이다. `INSERT`는 열이 추가된 뒤에도 행이 남는지 확인할 실습 데이터다.

```sql
CREATE TABLE notes (
    id BIGINT PRIMARY KEY,
    title VARCHAR(100) NOT NULL
);

INSERT INTO notes (id, title) VALUES (1, 'First note');
```

`src/main/java/example/FlywayDemo.java`는 현재 버전과 노트 목록을 출력한다.

```java
package example;

import org.flywaydb.core.Flyway;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.simple.JdbcClient;

@SpringBootApplication
public class FlywayDemo {
    public static void main(String[] args) {
        SpringApplication.run(FlywayDemo.class, args);
    }

    @Bean
    ApplicationRunner inspectDatabase(JdbcClient jdbc, Flyway flyway) {
        return args -> {
            System.out.println("schema-version=" + flyway.info().current().getVersion());
            System.out.println("notes=" + jdbc.sql(
                "select * from notes order by id"
            ).query().listOfRows());
        };
    }
}
```

```bash
mvn -q package
java -jar target/flyway-demo-0.0.1.jar
```

```text
schema-version=1
notes=[{ID=1, TITLE=First note}]
```

Spring Boot는 시작 과정에서 Flyway의 `migrate()`를 호출한다. 그래서 `ApplicationRunner`가 조회할 때에는 테이블과 실습 행이 준비되어 있다.

## V2로 열을 추가한다

`src/main/resources/db/migration/V2__add_archived.sql`을 추가한다. 기존 행에는 `FALSE`가 들어가고, 새 열은 `NULL`을 허용하지 않는다.

```sql
ALTER TABLE notes ADD COLUMN archived BOOLEAN DEFAULT FALSE NOT NULL;
```

같은 폴더에서 jar를 다시 만들고 두 번 실행한다. 두 실행 모두 V1을 적용했던 데이터베이스 파일을 사용한다.

```bash
mvn -q package
java -jar target/flyway-demo-0.0.1.jar
java -jar target/flyway-demo-0.0.1.jar
```

첫 실행에서 버전이 2로 올라가고 기존 행에 `ARCHIVED=false`가 붙었다.

```text
schema-version=2
notes=[{ID=1, TITLE=First note, ARCHIVED=false}]
```

두 번째 실행에서 Flyway는 다음과 같이 출력했다.

```text
Schema "PUBLIC" is up to date. No migration necessary.
```

Flyway가 만든 `flyway_schema_history` 테이블에 V1과 V2가 기록되어 있다. 빈 데이터베이스에 같은 jar를 실행하면 아직 적용한 버전이 없으므로 V1과 V2를 순서대로 적용한다.

## 적용한 SQL 파일을 바꾸면 시작에 실패한다

이 실습 데이터베이스에서만 V1의 `VARCHAR(100)`을 `VARCHAR(200)`으로 바꾼 뒤 같은 `mvn -q package`와 `java -jar` 명령을 반복했다. 시작 중 다음 오류가 나왔다.

```text
Migration checksum mismatch for migration version 1
```

**체크섬**은 파일의 내용을 요약한 값이다. Flyway는 마이그레이션을 적용했을 때의 체크섬을 기록하고, 시작할 때 현재 파일의 체크섬과 비교한다. 실습을 마치면 V1을 원래 내용으로 되돌린다. 배포한 뒤 열의 길이를 바꿀 때는 다음 버전의 SQL 파일에 변경을 담는다.

지금까지의 실행을 모으면 애플리케이션이 시작할 때 Flyway가 따르는 순서는 이렇다.

1. **migrate 호출** Spring Boot가 시작 과정에서 Flyway의 `migrate()`를 호출한다
2. **적용한 파일의 체크섬이 기록과 같은가?**
   - 불일치: `Migration checksum mismatch`로 시작에 실패한다
   - 일치: 다음 단계로
3. **아직 적용하지 않은 버전이 있나?**
   - 예: 그 버전의 SQL만 순서대로 실행하고 `flyway_schema_history`에 기록한다
   - 아니오: `No migration necessary.`를 출력한다
4. **애플리케이션 실행** `ApplicationRunner`가 조회할 때 테이블과 행이 준비되어 있다
{: .logic-flow data-title="시작할 때 Flyway가 마이그레이션을 고르는 흐름"}

{: .note }
JPA 프로젝트에서는 Flyway에 테이블 생성과 변경을 맡긴다. `spring.jpa.hibernate.ddl-auto=validate`를 쓰면 Hibernate는 테이블과 엔티티 매핑이 맞는지 검사한다. 위 예제는 JDBC와 H2로 실행했다. 운영 데이터베이스용 SQL은 대상 DB에서 따로 확인한다.

## 정리

- Flyway는 `db/migration`의 `V버전__설명.sql`을 읽고 아직 적용하지 않은 버전만 실행한다.
- 스키마 변경 이력은 SQL 파일과 데이터베이스의 `flyway_schema_history`에 남는다.
- 이미 적용한 파일을 수정하면 체크섬 검증에 걸린다. 새 변경은 다음 번호에 추가한다.
{: .summary}

스키마를 준비한 다음에는 데이터를 읽고 저장할 계층을 붙인다. [Spring Data JPA로 데이터 다루기]({{ '/spring/data-jpa/' | relative_url }})

## 참고

- [Spring Boot에서 Flyway 실행하기](https://docs.spring.io/spring-boot/how-to/data-initialization.html#howto.data-initialization.migration-tool.flyway)
- [Redgate Flyway 버전 마이그레이션](https://documentation.red-gate.com/flyway/flyway-concepts/migrations/versioned-migrations)
- [Redgate Flyway 스키마 이력 테이블](https://documentation.red-gate.com/flyway/flyway-concepts/migrations/flyway-schema-history-table)
