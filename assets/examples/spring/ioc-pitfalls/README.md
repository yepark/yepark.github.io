# IoC 컨테이너의 함정 네 가지

블로그 글 [IoC 컨테이너와 의존성 주입](https://yepark.github.io/spring/ioc-di/)의 실험이다.
빈 클래스를 직접 등록한 새 컨테이너에서 하나씩 돌리고, 결과(또는 예외)를 그대로 출력한다.

| 번호 | 실험 |
| --- | --- |
| 1 | 생성자 주입끼리 서로를 요구할 때 (`AnnotationConfigApplicationContext`) |
| 2 | 필드 주입끼리 서로를 요구할 때: 순수 Spring 컨테이너, Spring Boot 기본값, `spring.main.allow-circular-references=true` |
| 3 | 싱글턴 빈에 prototype 빈을 주입했을 때와 `ObjectProvider`로 받았을 때 |
| 4 | 같은 타입 빈이 둘일 때 생성자 매개변수 이름이 빈 이름과 같은 경우·다른 경우 |

## 실행

```bash
mvn -q compile exec:java
sh no-parameters.sh   # -parameters 없이 컴파일해서 4번만 다시 본다
```

2026-12-31, Linux, Java 21.0.13.1, Maven 3.9.11, Spring Boot 4.2.0(Spring Framework 7.1.0)에서 실행했다. 출력은 `out.txt`에 있다.
`logback.xml`은 로그를 ERROR만 남기게 해서 Spring Boot의 실패 보고만 보이게 한다.

## 하지 않는 것

- 웹 서버, 데이터베이스, 프록시(`@Transactional` 등)가 낀 순환은 다루지 않는다. 프록시가 끼면 결과가 달라질 수 있다.
- `@Lazy`로 순환을 끊는 방법은 실험하지 않았다.
- 다른 Spring 버전에서의 동작은 확인하지 않았다.
