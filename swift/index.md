---
title: "Swift"
description: "구조체와 클래스, Optional, 오류 처리, 프로토콜 같은 Swift 언어 규칙부터 MVVM 설계, Swift Concurrency와 RxSwift 연재까지 짧은 코드를 실행하며 익히는 글 묶음입니다."
nav_order: 4
has_children: true
permalink: /swift/
adsense_exclude: true
has_toc: false
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
study_groups:
  - id: language
    title: "언어와 값의 기본"
    description: "값의 수명과 변경을 이해하고 오류, 문자열, 컬렉션 키를 정확하게 다룬다."
  - id: design
    title: "화면을 위한 설계와 상태 전달"
    description: "MVVM의 책임을 나누고 클로저 바인딩으로 전달 과정을 확인한다."
  - id: concurrency
    title: "비동기 실행과 스트림"
    description: "동시성 연재를 읽은 뒤 AsyncStream과 RxSwift의 값 전달을 비교한다."
---

# Swift

변수를 대입했더니 원본까지 바뀌었다. 옵셔널을 풀다가 앱이 꺼졌다. 늦게 온 응답이 새 화면을 덮었다. Swift를 배우면서 만나는 이런 일에는 저마다 언어 규칙이 하나씩 있다. 이 묶음은 짧은 코드를 실행해 그 규칙을 하나씩 확인한다.

앞부분은 Swift를 처음 배우는 사람이 순서대로 읽을 수 있게 썼다. 뒤의 동시성과 RxSwift는 각각 따로 이어지는 연재다.

## 처음이라면 이 순서로

1. [구조체와 클래스](/swift/struct-class/)에서 값을 복사하는 타입과 함께 쓰는 타입을 구분한다. 뒤의 거의 모든 글이 이 차이를 쓴다.
2. [Optional](/swift/swift-optional/)과 [오류 처리](/swift/error-handling/)로 값이 없을 때와 실패했을 때를 나눠 다룬다.
3. [클로저](/swift/swift-closure/)에서 캡처와 순환 참조를 본다. 비동기 코드로 넘어가기 전에 꼭 필요하다.
4. [프로토콜과 제네릭](/swift/protocol-generic/)까지 읽으면 [MVVM](/swift/mvvm-swift/)의 코드를 따라갈 수 있다.

## 이미 쓰고 있다면

- 이모지가 들어간 글자 수가 서버와 다르다면 [문자열과 인덱스](/swift/string-unicode/)를 본다.
- 목록에서 수정한 값이 옛날 값으로 보인다면 [같은 값과 같은 ID](/swift/hashable-identity/)를 구분했는지 확인한다.
- 화면을 닫아도 `deinit`이 찍히지 않는다면 [ARC와 순환 참조](/swift/arc-retain-cycle/)에서 누가 객체를 붙잡고 있는지 찾는다.
- 비동기 코드를 새로 쓴다면 [Swift Concurrency](/swift/concurrency/)를, 이미 RxSwift로 된 코드를 고쳐야 한다면 [RxSwift](/swift/rxswift/)를 고른다.

{% include series-list.html heading="학습 경로" %}
