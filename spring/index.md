---
title: "Spring"
description: "앱 개발자가 Spring Boot 4로 할 일 API를 직접 만들어 보는 글 묶음입니다. REST API와 JPA, 트랜잭션, 테스트, 인증, 캐시와 운영 점검을 실행 결과와 함께 다룹니다."
nav_order: 6
has_children: true
has_toc: false
permalink: /spring/
adsense_exclude: true
last_modified_at: 2026-12-23
last_modified_date: 2026-12-23
study_groups:
  - id: foundation
    title: "서버를 만드는 기본"
    description: "컨테이너와 Boot의 구성을 익힌 뒤 REST API와 테스트를 만든다."
  - id: data
    title: "데이터와 트랜잭션"
    description: "JPA 조회와 트랜잭션의 경계를 이해하고 마이그레이션과 페이지 조회를 적용한다."
  - id: contract
    title: "API 계약과 인증"
    description: "잘못된 요청을 검증해 오류를 전달하고, 재시도에 안전한 요청을 만들고, 접근 권한을 검사한다."
  - id: operations
    title: "설정과 운영"
    description: "환경별 설정, 캐시 무효화와 상태 점검을 독립 예제로 확인한다."
---

# Spring

앱 개발자가 자기 앱이 부를 서버를 직접 만들어 보는 묶음이다. 할 일(Todo) API 하나를 놓고 객체를 조립하는 법부터 데이터베이스 저장, 로그인, 운영 점검까지 붙여 간다.

예제는 Spring Boot 4를 기준으로 한다. 글마다 `curl`로 부른 응답이나 테스트 결과가 있어서 코드를 고쳤을 때 무엇이 달라지는지 견줄 수 있다.

## 할 일 API를 따라가는 길

1. [IoC 컨테이너](/spring/ioc-di/)에서 Spring이 객체를 대신 만들어 건네는 까닭을 이해한다.
2. [Spring Boot](/spring/spring-boot/)로 서버를 띄우고 [REST API](/spring/rest-api/)로 할 일을 만들고 조회한다.
3. [Spring Data JPA](/spring/data-jpa/)로 데이터베이스에 저장하고 [트랜잭션](/spring/transaction/)으로 중간에 실패한 저장을 되돌린다.
4. [테스트](/spring/testing/)와 [Security](/spring/security/)로 동작과 권한을 고정한다.

## 하나씩 골라 읽는 글

아홉 편은 저마다 독립된 예제라 순서 없이 읽어도 된다. 앱 화면과 가장 가까운 것은 [오류 응답](/spring/api-validation-errors/)과 [페이지 나누기](/spring/pagination/)다. 여러 기기에서 같은 데이터를 고친다면 [낙관적 락](/spring/optimistic-lock/)을, 응답을 못 받은 주문 요청을 안전하게 다시 보내야 한다면 [멱등 키](/spring/idempotency-key/)를 본다. 저장이 끝난 뒤 알림이나 이벤트를 놓치지 않고 보내야 한다면 [트랜잭셔널 아웃박스](/spring/transactional-outbox/)를 본다. 서버를 운영하기 시작했다면 [설정 검증](/spring/configuration-properties/), [Flyway](/spring/flyway/), [캐시](/spring/cacheable/), [상태 점검](/spring/actuator-health/)이 도움이 된다.

{% include series-list.html heading="학습 경로" %}
