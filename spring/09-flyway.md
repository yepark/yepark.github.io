---
title: "Flyway로 DB 변경 이력 관리하기"
description: "Spring Boot와 Flyway로 H2 테이블을 만들고 기존 데이터를 유지하며 열을 추가한다. 같은 DB를 재시작하고 마이그레이션 체크섬 오류, 순서가 어긋난 버전, 중간에 실패한 마이그레이션과 repair까지 재현한다."
parent: "Spring"
study_group: data
nav_order: 7
permalink: /spring/flyway/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-23
last_modified_date: 2026-12-23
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

Spring Boot 4.2.0, Maven 3.9.11, JDK 21.0.13.1에서 실행했다(2026년 12월 24일 다시 실행해 아래 출력을 확인). 예제의 Java 대상 버전도 21이다. 아래 파일을 빈 폴더에 만든다.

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

## 운영에서 만나는 두 가지 실패

체크섬 말고도 배포 중에 자주 만나는 실패가 두 가지 있다. 같은 프로젝트로 재현했다(Spring Boot 4.2.0, H2 2.5.252, JDK 21.0.13.1). 출력에는 `flyway_schema_history`의 버전과 성공 여부도 찍도록 했다. [전체 예제](/assets/examples/spring/flyway.zip)

### 순서가 어긋난 버전: V2 뒤에 V1_5가 들어올 때

두 사람이 각자 브랜치에서 마이그레이션을 만들면, V2가 이미 적용된 데이터베이스에 더 낮은 번호인 `V1_5__index_title.sql`이 뒤늦게 도착할 수 있다.

```sql
CREATE INDEX idx_notes_title ON notes(title);
```

기본 설정으로 시작하면 검증 단계에서 멈춘다.

```text
Detected resolved migration not applied to database: 1.5.
Validate failed: Migrations have failed validation
```

Flyway는 "파일은 있는데 기록에 없는, 현재 버전보다 낮은 버전"을 실수로 본다. 정말 늦게 적용해도 되는 변경이라면 `spring.flyway.out-of-order=true`로 허용한다.

```text
Migrating schema "PUBLIC" to version "1.5 - index title" [out of order]
history=[... {version=2, ..., success=true}, {version=1.5, description=index title, success=true}]
```

기록 순서가 1, 2, 1.5가 됐다. 같은 파일을 빈 데이터베이스에 적용하면 1, 1.5, 2 순서로 실행된다. 즉 환경마다 실행 순서가 달라진다. V1_5가 V2의 결과에 기대지 않는 독립된 변경일 때만 허용하고, 그렇지 않으면 파일 번호를 V3으로 바꿔 다시 만든다.

### 중간에 실패한 마이그레이션

두 문장 중 두 번째가 틀린 V3을 넣었다. 열 이름 `title`을 `titel`로 잘못 썼다.

```sql
ALTER TABLE notes ADD COLUMN pinned BOOLEAN DEFAULT FALSE NOT NULL;
UPDATE notes SET pinned = TRUE WHERE titel = 'First note';
```

```text
Migrating schema "PUBLIC" to version "3 - add pinned"
Migration of schema "PUBLIC" to version "3 - add pinned" failed! Please restore backups and roll back database and code!
Message    : Column "TITEL" not found; SQL statement:
```

실패 뒤의 데이터베이스를 H2 콘솔 도구로 직접 열어 봤다.

```text
COLUMN_NAME
ID
TITLE
ARCHIVED
PINNED
(4 rows, 30 ms)
version | success
null    | TRUE
1       | TRUE
2       | TRUE
1.5     | TRUE
3       | FALSE
(5 rows, 1 ms)
```

첫 문장(`ADD COLUMN pinned`)은 이미 반영돼 `PINNED` 열이 남았고, 이력에는 V3이 실패(`FALSE`)로 기록됐다. 이 데이터베이스에서는 실패한 마이그레이션이 통째로 되돌아가지 않았다는 뜻이다. Flyway 문서는 DDL을 트랜잭션 안에서 깨끗하게 지원하는 DB에서는 실패한 마이그레이션이 되돌려지고, MySQL·Oracle처럼 DDL 앞뒤로 암묵적 커밋을 하는 DB에서는 이렇게 일부가 남을 수 있다고 설명한다. 운영 DB가 어느 쪽인지 먼저 확인한다.

이제 SQL만 고쳐서는 시작할 수 없다.

| 순서 | 한 일 | 결과 |
| --- | --- | --- |
| 1 | 그대로 다시 시작 | `Detected failed migration to version 3 (add pinned).` |
| 2 | `titel`을 `title`로 고치고 시작 | 같은 오류. 실패 기록이 남아 있다 |
| 3 | 고친 뒤 `repair()`하고 시작 | `Removed failed migrations` 후 V3을 다시 실행, `Duplicate column name "PINNED"`로 또 실패 |
| 4 | 첫 문장을 `ADD COLUMN IF NOT EXISTS`로 바꾸고 `repair()` | V3 성공, `schema-version=3`, `PINNED=true` |
| 5 | 평소처럼 다시 시작 | `No migration necessary.` |
{: .compare}

`repair`는 실패 기록을 지우고 체크섬을 현재 파일에 맞출 뿐, 이미 반영된 열을 지워 주지 않는다. Flyway 문서도 남은 객체는 직접 정리해야 한다고 밝힌다. 그래서 3번에서 같은 열을 또 만들다 실패했다. 남은 열을 손으로 지우거나, 이 예제처럼 다시 실행해도 안전한 SQL로 바꾼 뒤 repair한다.

예제에서는 `demo.repair=true`일 때만 `FlywayMigrationStrategy`로 `repair()`를 부르게 했다. 운영 시작 경로에 repair를 자동으로 넣으면 체크섬 불일치 같은 경고까지 조용히 덮으므로, repair는 원인을 확인한 사람이 한 번 실행한다.

```java
@Configuration
@ConditionalOnProperty(name = "demo.repair", havingValue = "true")
class RepairConfig {
    @Bean
    FlywayMigrationStrategy repairThenMigrate() {
        return flyway -> {
            System.out.println("repair=" + flyway.repair().repairActions);
            flyway.migrate();
        };
    }
}
```

## 정리

- Flyway는 `db/migration`의 `V버전__설명.sql`을 읽고 아직 적용하지 않은 버전만 실행한다.
- 스키마 변경 이력은 SQL 파일과 데이터베이스의 `flyway_schema_history`에 남는다.
- 이미 적용한 파일을 수정하면 체크섬 검증에 걸린다. 새 변경은 다음 번호에 추가한다.
- 현재보다 낮은 번호가 늦게 오면 검증에 실패한다. `out-of-order`는 환경마다 실행 순서를 바꾸므로 독립된 변경에만 쓴다.
- DDL을 트랜잭션으로 되돌리지 못하는 DB에서는 실패한 마이그레이션의 일부가 남는다. `repair`는 기록만 고치므로 남은 객체를 정리하거나 다시 실행해도 안전한 SQL로 바꾼다.
{: .summary}

스키마를 준비한 다음에는 데이터를 읽고 저장할 계층을 붙인다. [Spring Data JPA로 데이터 다루기]({{ '/spring/data-jpa/' | relative_url }})

## 참고

- [Spring Boot에서 Flyway 실행하기](https://docs.spring.io/spring-boot/how-to/data-initialization.html#howto.data-initialization.migration-tool.flyway)
- [Redgate Flyway 버전 마이그레이션](https://documentation.red-gate.com/flyway/flyway-concepts/migrations/versioned-migrations)
- [Redgate Flyway 스키마 이력 테이블](https://documentation.red-gate.com/flyway/flyway-concepts/migrations/flyway-schema-history-table)
- [Redgate Flyway: repair 명령](https://documentation.red-gate.com/flyway/reference/commands/repair)
- [Redgate Flyway: 마이그레이션 트랜잭션 처리](https://documentation.red-gate.com/fd/migration-transaction-handling-273973399.html)
