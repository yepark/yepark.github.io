---
title: "IoC 컨테이너와 의존성 주입: 직접 조립한 코드와 비교하기"
description: "Spring의 출발점인 IoC 컨테이너와 의존성 주입(DI)을 직접 조립하는 코드와 비교해 설명합니다. 빈, @Configuration과 @Bean, 컴포넌트 스캔, 생성자 주입, 싱글턴 스코프를 실행 결과로 확인합니다."
parent: Spring
study_group: foundation
nav_order: 1
permalink: /spring/ioc-di/
date: 2026-11-27
first_written: 2026-11-27
last_modified_at: 2026-12-31
last_modified_date: 2026-12-31
seo:
  type: BlogPosting
tags: [Spring, IoC, DI, Bean]
---

# IoC 컨테이너와 의존성 주입: 직접 조립한 코드와 비교하기
{: .no_toc }

{% include article-toc.md %}

할 일 앱에 "마감 전에 알림을 보낸다"는 기능을 넣는다고 하자. 지금은 이메일로 보내지만, 나중에는 문자나 앱 푸시로 바꿀 수도 있다. 알림 기능이 이메일 발송 코드를 직접 만들어 쓰면, 발송 방법을 바꿀 때마다 알림 기능 코드도 고쳐야 한다.

Spring의 가장 기본이 되는 생각은 이 문제에서 출발한다. **객체가 필요한 다른 객체를 직접 만들지 말고, 밖에서 넣어 받자.** 이것을 **의존성 주입(DI, Dependency Injection)**이라고 하고, 객체를 만들고 연결하는 일을 대신 맡아 주는 것을 **IoC 컨테이너**라고 한다.

## 의존성이란

`ReminderService`가 알림을 보내려면 메시지를 보내는 객체가 필요하다. 이때 "`ReminderService`는 `MessageSender`에 **의존**한다"고 말한다.

```java
public interface MessageSender {
    String send(String to, String text);
}

public class EmailSender implements MessageSender {
    @Override
    public String send(String to, String text) {
        return "email to " + to + ": " + text;
    }
}

public class SmsSender implements MessageSender {
    @Override
    public String send(String to, String text) {
        return "sms to " + to + ": " + text;
    }
}
```

### 직접 만들면 생기는 문제

```java
public class ReminderService {
    private final MessageSender sender = new EmailSender(); // 직접 생성

    public String remind(String user, String task) {
        return sender.send(user, "잊지 마세요: " + task);
    }
}
```

이 코드는 `EmailSender`에 묶여 있다. 문자로 바꾸려면 `ReminderService`를 고쳐야 하고, 테스트할 때 진짜 이메일 대신 가짜 발송기를 넣을 방법도 없다.

### 생성자로 받기

```java
public class ReminderService {
    private final MessageSender sender;

    // 필요한 객체를 직접 만들지 않고 생성자로 받는다
    public ReminderService(MessageSender sender) {
        this.sender = sender;
    }

    public String remind(String user, String task) {
        return sender.send(user, "잊지 마세요: " + task);
    }
}
```

이제 `ReminderService`는 `MessageSender`라는 **약속(인터페이스)**만 안다. 어떤 구현을 쓸지는 이 객체를 만드는 쪽이 정한다. 이것이 의존성 주입이다. 프레임워크가 없어도 할 수 있다.

```java
ReminderService service = new ReminderService(new SmsSender());
service.remind("kim", "보고서");   // "sms to kim: 잊지 마세요: 보고서"
```

## 컨테이너가 조립하게 하기

객체가 수십, 수백 개가 되면 "누가 누구를 만들어 어디에 넣는지"를 `main` 함수에서 손으로 관리하기 어려워진다. **IoC(Inversion of Control, 제어의 역전) 컨테이너**는 이 조립을 대신한다. 원래는 내 코드가 객체를 만들고 연결했는데, 그 제어권이 컨테이너로 넘어갔다고 해서 "제어의 역전"이라고 부른다.

컨테이너가 만들고 관리하는 객체를 **빈(bean)**이라고 한다. 어떤 빈을 어떻게 만들지는 설정 클래스에 적는다.

```java
@Configuration
public class AppConfig {
    @Bean
    public MessageSender messageSender() {
        return new EmailSender();
    }

    @Bean
    public ReminderService reminderService(MessageSender messageSender) {
        return new ReminderService(messageSender);
    }
}
```

- `@Configuration`: 빈 설정을 담은 클래스라는 표시
- `@Bean`: 이 메서드가 돌려주는 객체를 빈으로 등록한다. 메서드 이름이 빈 이름이 된다
- `reminderService(MessageSender messageSender)`: 매개변수에 필요한 빈을 적으면 컨테이너가 찾아서 넣어 준다

컨테이너를 만들어 빈을 꺼내 보자.

```java
try (var context = new AnnotationConfigApplicationContext(AppConfig.class)) {
    ReminderService service = context.getBean(ReminderService.class);
    System.out.println(service.remind("kim", "보고서"));
    System.out.println(Arrays.stream(context.getBeanDefinitionNames())
            .filter(n -> !n.startsWith("org.springframework")).toList());
    System.out.println(context.getBean(ReminderService.class) == service);
}
```

```text
email to kim: 잊지 마세요: 보고서
[appConfig, messageSender, reminderService]
true
```

컨테이너는 `AppConfig`를 읽어 `messageSender`와 `reminderService` 빈을 만들고, `reminderService`를 만들 때 `messageSender`를 넣어 주었다. 발송 방법을 문자로 바꾸려면 `AppConfig`의 한 줄만 고치면 된다. `ReminderService`는 그대로다.

## 싱글턴 스코프

마지막 줄이 `true`다. 같은 빈을 두 번 꺼냈는데 같은 객체였다. Spring 빈은 기본적으로 컨테이너당 **하나만** 만들어진다(싱글턴 스코프). 웹 서버에서 요청이 수천 개 들어와도 `TodoService` 객체는 하나이고, 모든 요청이 그 하나를 함께 쓴다.

그래서 빈에는 **요청마다 달라지는 값을 필드에 저장하면 안 된다.** 여러 요청이 동시에 같은 필드를 고치면 값이 섞인다([데이터 경쟁]({{ '/swift/concurrency/actor/' | relative_url }})과 같은 문제). 빈은 보통 다른 빈에 대한 참조만 필드로 두고, 요청별 데이터는 메서드의 매개변수와 지역 변수로 다룬다.

필요하면 다른 스코프를 쓸 수 있다.

| 스코프 | 객체 개수 |
| --- | --- |
| singleton (기본) | 컨테이너에 하나 |
| prototype | 꺼낼 때마다 새로 |
| request | HTTP 요청마다 하나 |
| session | HTTP 세션마다 하나 |

## 컴포넌트 스캔: 설정 클래스 없이 등록하기

빈마다 `@Bean` 메서드를 쓰는 것은 번거롭다. 클래스에 표시만 해 두면 컨테이너가 패키지를 뒤져(스캔해) 자동으로 등록하게 할 수 있다.

| 어노테이션 | 쓰는 곳 |
| --- | --- |
| `@Component` | 일반 빈 |
| `@Service` | 비즈니스 로직 |
| `@Repository` | 데이터 접근 |
| `@Controller` / `@RestController` | 웹 요청 처리 |
| `@Configuration` | 설정 클래스 |

`@Service`, `@Repository` 등은 모두 `@Component`의 다른 이름이다. 기능 차이보다는 역할을 드러내는 표시라고 보면 된다(`@Repository`는 데이터베이스 예외를 Spring 예외로 바꿔 주는 기능이 더 있다).

연재의 할 일 서비스는 이렇게 등록된다.

```java
@Service
public class TodoService {

    private final TodoRepository repository;

    public TodoService(TodoRepository repository) {
        this.repository = repository;
    }
    ...
}
```

생성자가 하나뿐이면 `@Autowired`를 붙이지 않아도 컨테이너가 그 생성자로 의존성을 넣어 준다.

## 주입 방법은 생성자로

의존성을 넣는 방법은 세 가지다.

| 방법 | 예 | 권장 |
| --- | --- | --- |
| 생성자 주입 | 생성자 매개변수 | **권장** |
| 세터 주입 | `@Autowired setX(...)` | 선택적 의존성에만 |
| 필드 주입 | `@Autowired private X x;` | 피함 |
{: .compare}

생성자 주입을 쓰면 필드를 `final`로 만들 수 있어 객체가 만들어진 뒤 바뀌지 않고, 필요한 의존성이 빠지면 객체 자체를 만들 수 없어 실수가 바로 드러난다. 무엇보다 Spring 없이 `new`로 만들어 테스트할 수 있다. 앞의 `new ReminderService(new SmsSender())`가 그 예다.

## 같은 타입의 빈이 여럿이면

`EmailSender`와 `SmsSender`를 둘 다 빈으로 등록하면, `MessageSender`를 원하는 곳에서 컨테이너는 무엇을 넣어야 할지 모른다. 시작할 때 "`MessageSender` 타입 빈이 2개"라는 오류가 난다. 단, 받는 쪽 매개변수 이름이 빈 이름과 같으면(`MessageSender smsSender`) 컨테이너가 그 빈을 고른다. 이 동작은 아래 실험 4에서 확인한다. 어느 쪽에서 정하느냐에 따라 방법이 셋으로 나뉜다.

- **`@Primary`** 기본으로 쓸 빈에 붙인다.
- **`@Qualifier("smsSender")`** 받는 쪽에서 이름을 지정한다.
- **`List<MessageSender>`** 로 받아 전부 쓴다(여러 채널로 동시에 알림 보내기 등).
{: .card-grid}

## 실험: 순환 의존, prototype, 같은 타입 빈 둘

위에서 말한 규칙은 Spring 문서에 있는 내용이다. 규칙을 어기면 실제로 무엇이 출력되는지, 그리고 같은 코드가 순수 Spring 컨테이너와 Spring Boot에서 다르게 동작하는지 직접 돌려 봤다. 실험마다 빈 클래스를 직접 등록한 새 컨테이너를 만들고, 성공하면 결과를, 실패하면 예외와 그 원인(가장 안쪽 예외)을 출력한다.

| 번호 | 만든 상황 |
| --- | --- |
| 1 | `CtorA(CtorB)`, `CtorB(CtorA)`: 생성자 주입끼리 서로를 요구 |
| 2 | `FieldA`의 `@Autowired FieldB b`, `FieldB`의 `@Autowired FieldA a`: 필드 주입끼리 서로를 요구 |
| 3 | prototype 빈 `Cart`를 싱글턴 `CartService`의 생성자로 받기, 그리고 `ObjectProvider<Cart>`로 받기 |
| 4 | `MessageSender` 빈 두 개(`emailSender`, `smsSender`)에 `@Primary`·`@Qualifier` 없이 생성자 매개변수 하나로 받기 |

**실행 환경.** 2026-12-31, Linux, Java 21.0.13.1, Maven 3.9.11, Spring Boot 4.2.0(Spring Framework 7.1.0). 로그는 ERROR만 남겼다.

```text
$ mvn -q compile exec:java
Spring Framework 7.1.0, Spring Boot 4.2.0, Java 21.0.13.1

== 1. 생성자 주입 순환
-- AnnotationConfigApplicationContext
   UnsatisfiedDependencyException -> 원인 BeanCurrentlyInCreationException
   Error creating bean with name 'experiments.CtorA': Requested bean is currently in creation: Is there an unresolvable circular reference or an asynchronous initialization dependency?

== 2. 필드 주입 순환
-- AnnotationConfigApplicationContext
   시작됨: 7개 빈 정의
-- SpringApplication (Boot 기본값)
[log] 

***************************
APPLICATION FAILED TO START
***************************

Description:

The dependencies of some of the beans in the application context form a cycle:

┌─────┐
|  experiments.FieldA (field com.example.ioc.Experiments$FieldB com.example.ioc.Experiments$FieldA.b)
↑     ↓
|  experiments.FieldB (field com.example.ioc.Experiments$FieldA com.example.ioc.Experiments$FieldB.a)
└─────┘


Action:

Relying upon circular references is discouraged and they are prohibited by default. Update your application to remove the dependency cycle between beans. As a last resort, it may be possible to break the cycle automatically by setting spring.main.allow-circular-references to true.

   UnsatisfiedDependencyException -> 원인 BeanCurrentlyInCreationException
-- SpringApplication + spring.main.allow-circular-references=true
   시작됨

== 3. 싱글턴에 prototype 빈 주입
   필드로 받은 cart: 1, 1, 1
   ObjectProvider:   2, 3, 4
   getBean(Cart):    5, 6

== 4. MessageSender 빈 2개, @Primary·@Qualifier 없음
   매개변수 이름 smsSender -> sms
-- 매개변수 이름 sender
   UnsatisfiedDependencyException -> 원인 NoUniqueBeanDefinitionException
   No qualifying bean of type 'com.example.ioc.Experiments$MessageSender' available: expected single matching bean but found 2: emailSender,smsSender
```

결과에서 읽을 수 있는 것은 이렇다.

- **생성자 주입의 순환은 어디서든 실패한다.** `CtorA`를 만들려면 `CtorB`가, `CtorB`를 만들려면 다시 `CtorA`가 필요하다. 컨테이너는 아직 만들고 있는 `CtorA`를 다시 요청받은 순간 `BeanCurrentlyInCreationException`을 던진다. 생성자가 끝나기 전에는 넘겨줄 객체가 없으니 피할 방법이 없다.
- **필드 주입의 순환은 컨테이너에 따라 갈린다.** 같은 `FieldA`·`FieldB`가 순수 `AnnotationConfigApplicationContext`에서는 오류 없이 시작됐다. 객체를 먼저 만들고 필드를 나중에 채우기 때문에, 덜 채운 객체를 서로에게 넘길 수 있다. 그런데 Spring Boot의 `SpringApplication`으로 띄우면 실패하고, 실패 보고에 순환 경로가 그림으로 나온다. Boot가 순환 참조를 기본으로 금지하기 때문이다(보고의 "prohibited by default"). `spring.main.allow-circular-references=true`를 주자 다시 시작됐다. 즉 "필드 주입이면 순환이 돌아간다"는 말은 순수 Spring 기준이고, Spring Boot 애플리케이션에서는 설정을 바꾸지 않는 한 맞지 않는다. 앞에서 생성자 주입을 권한 이유가 하나 더 생긴다. 순환을 처음부터 드러내 주기 때문이다.
- **싱글턴에 넣은 prototype은 한 번만 만들어진다.** `CartService`가 생성자로 받은 `cart`는 몇 번을 읽어도, `CartService`를 다시 꺼내도 1번이다. prototype이 "꺼낼 때마다 새로"인 것은 컨테이너에 요청할 때 이야기이고, 싱글턴은 생성될 때 한 번만 요청한다. 매번 새 객체가 필요하면 `ObjectProvider<Cart>`를 받아 `getObject()`를 부른다. 2, 3, 4처럼 부를 때마다 새로 만들어졌다.
- **같은 타입 빈이 둘이어도 매개변수 이름이 빈 이름과 같으면 오류가 나지 않는다.** `ByParamName(MessageSender smsSender)`는 `@Qualifier` 없이 `smsSender` 빈을 받았다. 매개변수 이름이 `sender`인 쪽만 `NoUniqueBeanDefinitionException`으로 실패했다. 이 이름 맞추기는 컴파일된 클래스에 매개변수 이름이 남아 있어야 동작한다. `spring-boot-starter-parent`는 `javac`에 `-parameters`를 켜 둔다. 같은 소스를 `-parameters` 없이 `javac`로 컴파일해 돌리면(`no-parameters.sh`), `smsSender`라는 이름을 쓴 쪽도 똑같이 실패했다.

```text
$ sh no-parameters.sh
== 4. MessageSender 빈 2개, @Primary·@Qualifier 없음
Exception in thread "main" org.springframework.beans.factory.UnsatisfiedDependencyException: Error creating bean with name 'experiments.ByParamName': Unsatisfied dependency expressed through constructor parameter 0: No qualifying bean of type 'com.example.ioc.Experiments$MessageSender' available: expected single matching bean but found 2: emailSender,smsSender
```

빌드 설정 하나에 따라 같은 코드가 시작되기도, 실패하기도 하는 셈이다. 어느 빈을 쓸지는 이름에 기대지 말고 `@Qualifier`나 `@Primary`로 드러내는 편이 안전하다.

이 실험이 보여 주지 않는 것도 있다. 웹 서버·데이터베이스·`@Transactional` 같은 프록시가 끼어 있는 빈의 순환은 다루지 않았고, `@Lazy`로 순환을 끊는 방법도 실험하지 않았다. 결과는 위 버전에서만 확인했다.

예제 전체는 [ioc-pitfalls.zip]({{ '/assets/examples/spring/ioc-pitfalls.zip' | relative_url }})으로 받을 수 있다. 파일별로는 [Experiments.java]({{ '/assets/examples/spring/ioc-pitfalls/src/main/java/com/example/ioc/Experiments.java' | relative_url }}), [pom.xml]({{ '/assets/examples/spring/ioc-pitfalls/pom.xml' | relative_url }}), [no-parameters.sh]({{ '/assets/examples/spring/ioc-pitfalls/no-parameters.sh' | relative_url }}), [README.md]({{ '/assets/examples/spring/ioc-pitfalls/README.md' | relative_url }}), 전체 출력 [out.txt]({{ '/assets/examples/spring/ioc-pitfalls/out.txt' | relative_url }})다.

## 실습 소스

- [MessageSender.java]({{ '/assets/examples/spring/todo/src/main/java/com/example/todo/core/MessageSender.java' | relative_url }}), [EmailSender.java]({{ '/assets/examples/spring/todo/src/main/java/com/example/todo/core/EmailSender.java' | relative_url }}), [SmsSender.java]({{ '/assets/examples/spring/todo/src/main/java/com/example/todo/core/SmsSender.java' | relative_url }})
- [ReminderService.java]({{ '/assets/examples/spring/todo/src/main/java/com/example/todo/core/ReminderService.java' | relative_url }}), [AppConfig.java]({{ '/assets/examples/spring/todo/src/main/java/com/example/todo/core/AppConfig.java' | relative_url }})
- [ContainerTest.java]({{ '/assets/examples/spring/todo/src/test/java/com/example/todo/core/ContainerTest.java' | relative_url }}): 위 실행 결과를 확인하는 테스트

## 참고

- [Spring Framework: The IoC Container](https://docs.spring.io/spring-framework/reference/core/beans.html)
- [Spring Framework: Dependency Injection](https://docs.spring.io/spring-framework/reference/core/beans/dependencies/factory-collaborators.html)
