---
title: RxSwift
description: "RxSwift의 Observable 구독과 해제, 변환·결합 연산자, Subject, Scheduler, 오류 처리를 차례로 익히고 MVVM 검색 화면에 적용하는 연재입니다."
parent: Swift
study_group: concurrency
nav_order: 14
has_children: true
has_toc: false
permalink: /swift/rxswift/
adsense_exclude: true
last_modified_at: 2026-12-15
last_modified_date: 2026-12-15
---

# RxSwift

버튼 탭, 글자 입력, 서버 응답은 모두 시간이 지나면서 하나씩 들어온다. RxSwift는 이것들을 **시간에 따라 흘러오는 값**으로 보고, 걸러 내고 합치는 코드를 이어 붙이게 해 준다. ReactiveX라는 방식을 Swift로 구현한 라이브러리다.

새 앱이라면 Swift에 들어 있는 [Swift Concurrency](/swift/concurrency/)를 먼저 검토한다. 이 연재는 이미 RxSwift로 쓴 코드를 읽고 고쳐야 하는 사람, 여러 입력을 시간에 맞춰 조합하는 원리를 알고 싶은 사람에게 맞다. 여기서 익힌 구독과 연산자의 생각은 [Combine](/swiftui/combine/)에서도 그대로 쓰인다.

## 읽는 순서

[Observable](/swift/rxswift/observable/)의 구독과 해제는 나머지 모든 글의 바탕이므로 먼저 읽는다. 그다음 흐름을 바꾸는 연산자와 합치는 연산자를 익힌다. `debounce`처럼 시간이 얽힌 연산자는 실제로 기다리지 않고 **가상 시계**(`TestScheduler`)로 몇 초에 무엇이 나왔는지 표로 견준다.

이어서 값을 밖에서 넣는 [Subject](/swift/rxswift/subject/), 어느 스레드에서 실행할지 정하는 [Scheduler](/swift/rxswift/scheduler/), 오류가 구독을 끝내는 과정을 본다. 마지막 [MVVM](/swift/rxswift/mvvm/) 글에서 앞의 내용을 모아 검색 화면의 ViewModel을 만들고 테스트한다.

검색창이 한 번 실패한 뒤로 아무 반응이 없는 버그를 찾고 있다면 [오류 처리](/swift/rxswift/error-handling/)부터 읽어도 된다.

{% include series-list.html %}
