package com.example.ioc;

import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.SpringBootVersion;
import org.springframework.boot.WebApplicationType;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Scope;
import org.springframework.core.SpringVersion;
import org.springframework.stereotype.Component;

/** 블로그 글 "IoC 컨테이너와 의존성 주입"의 실험. 각 실험은 빈 클래스를 직접 등록한 새 컨테이너에서 돈다. */
public class Experiments {

    // 1. 생성자 순환
    @Component static class CtorA { CtorA(CtorB b) {} }
    @Component static class CtorB { CtorB(CtorA a) {} }

    // 2. 필드 주입 순환
    @Component static class FieldA { @Autowired FieldB b; }
    @Component static class FieldB { @Autowired FieldA a; }

    // 3. 싱글턴에 넣은 prototype 빈
    static final AtomicInteger CREATED = new AtomicInteger();
    @Component @Scope("prototype") static class Cart { final int no = CREATED.incrementAndGet(); }
    @Component static class CartService {
        final Cart cart;                       // 생성될 때 한 번 주입
        final ObjectProvider<Cart> carts;      // 꺼낼 때마다 컨테이너에 요청
        CartService(Cart cart, ObjectProvider<Cart> carts) { this.cart = cart; this.carts = carts; }
    }

    // 4. 같은 타입 빈 둘
    interface MessageSender { String name(); }
    @Component("emailSender") static class EmailSender implements MessageSender { public String name() { return "email"; } }
    @Component("smsSender") static class SmsSender implements MessageSender { public String name() { return "sms"; } }
    @Component static class ByParamName { final MessageSender s; ByParamName(MessageSender smsSender) { s = smsSender; } }
    @Component static class ByOtherName { final MessageSender s; ByOtherName(MessageSender sender) { s = sender; } }

    static Throwable root(Throwable t) { while (t.getCause() != null) t = t.getCause(); return t; }

    static void plain(String title, Class<?>... classes) {
        System.out.println("-- " + title);
        try (var ctx = new AnnotationConfigApplicationContext(classes)) {
            System.out.println("   시작됨: " + ctx.getBeanDefinitionCount() + "개 빈 정의");
        } catch (Exception e) {
            Throwable r = root(e);
            System.out.println("   " + e.getClass().getSimpleName() + " -> 원인 " + r.getClass().getSimpleName());
            System.out.println("   " + r.getMessage());
        }
    }

    static void boot(String title, String[] args, Class<?>... classes) {
        System.out.println("-- " + title);
        SpringApplication app = new SpringApplication(classes);
        app.setWebApplicationType(WebApplicationType.NONE);
        app.setLogStartupInfo(false);
        try (ConfigurableApplicationContext ctx = app.run(args)) {
            System.out.println("   시작됨");
        } catch (Exception e) {
            Throwable r = root(e);
            System.out.println("   " + e.getClass().getSimpleName() + " -> 원인 " + r.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        System.out.println("Spring Framework " + SpringVersion.getVersion() + ", Spring Boot " + SpringBootVersion.getVersion()
                + ", Java " + System.getProperty("java.version"));
        String[] quiet = {"--spring.main.banner-mode=off", "--logging.level.root=error"};

        System.out.println("\n== 1. 생성자 주입 순환");
        plain("AnnotationConfigApplicationContext", CtorA.class, CtorB.class);

        System.out.println("\n== 2. 필드 주입 순환");
        plain("AnnotationConfigApplicationContext", FieldA.class, FieldB.class);
        boot("SpringApplication (Boot 기본값)", quiet, FieldA.class, FieldB.class);
        String[] allow = {quiet[0], quiet[1], "--spring.main.allow-circular-references=true"};
        boot("SpringApplication + spring.main.allow-circular-references=true", allow, FieldA.class, FieldB.class);

        System.out.println("\n== 3. 싱글턴에 prototype 빈 주입");
        try (var ctx = new AnnotationConfigApplicationContext(Cart.class, CartService.class)) {
            CartService s = ctx.getBean(CartService.class);
            System.out.println("   필드로 받은 cart: " + s.cart.no + ", " + s.cart.no + ", " + ctx.getBean(CartService.class).cart.no);
            System.out.println("   ObjectProvider:   " + s.carts.getObject().no + ", " + s.carts.getObject().no + ", " + s.carts.getObject().no);
            System.out.println("   getBean(Cart):    " + ctx.getBean(Cart.class).no + ", " + ctx.getBean(Cart.class).no);
        }

        System.out.println("\n== 4. MessageSender 빈 2개, @Primary·@Qualifier 없음");
        try (var ctx = new AnnotationConfigApplicationContext(EmailSender.class, SmsSender.class, ByParamName.class)) {
            System.out.println("   매개변수 이름 smsSender -> " + ctx.getBean(ByParamName.class).s.name());
        }
        plain("매개변수 이름 sender", EmailSender.class, SmsSender.class, ByOtherName.class);
    }
}
