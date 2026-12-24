---
title: "SwiftUI"
description: "SwiftUI의 상태와 뷰 정체성, 화면 이동과 시트 편집, Combine 검색과 SwiftData 저장, 사용자 레이아웃과 접근성을 실습하는 글 묶음입니다. 막힌 기능별로 읽을 글을 고를 수 있습니다."
nav_order: 5
has_children: true
has_toc: false
permalink: /swiftui/
adsense_exclude: true
redirect_from:
  - /ios/swiftui/
last_modified_at: 2026-12-18
last_modified_date: 2026-12-18
study_groups:
  - id: foundations
    title: "뷰와 상태의 기본"
    description: "뷰가 다시 계산되는 원리, 레이아웃과 상태의 소유권을 먼저 익힌다."
  - id: interaction
    title: "이동과 편집 흐름"
    description: "경로 배열로 이동하고 시트의 저장·취소와 입력 검증을 구현한다."
  - id: async-storage
    title: "비동기 처리와 저장"
    description: "Combine 검색, 작업 취소, SwiftData 저장을 동작하는 화면에 연결한다."
  - id: presentation
    title: "배치와 사용자 경험"
    description: "전환과 줄바꿈, 스크롤, 로딩 화면, 접근성과 UIKit 연동을 실습한다."
---

# SwiftUI

SwiftUI에서는 "버튼을 누르면 글자를 바꿔라"라고 시키지 않는다. 상태가 이럴 때 화면은 이렇다고 적어 두면, 상태가 바뀔 때 SwiftUI가 화면을 맞춘다. 문제가 생기는 곳도 대부분 여기다. 상태를 누가 들고 있는지, 뷰가 언제 새로 만들어지는지 모르면 입력한 글자가 사라지고 취소한 작업의 결과가 나타난다.

그래서 처음 네 글은 순서대로 읽는 것이 좋다.

1. [선언형 UI와 View](/swiftui/declarative-view/): UIKit 카운터와 나란히 놓고 생각의 차이를 본다.
2. [레이아웃](/swiftui/layout/): 부모가 크기를 제안하고 자식이 정하는 규칙을 잰다.
3. [상태와 데이터 흐름](/swiftui/state/): 무엇이 바뀌면 어느 `body`가 다시 계산되는지 로그로 본다.
4. [뷰의 정체성](/swiftui/identity-navigation/): `@State`가 초기화되는 순간을 찾는다.

## 기능별로 고르기

- **화면 사이를 오갈 때**: [경로 배열로 이동하기](/swiftui/navigation-path/), [시트에서 초안 편집하기](/swiftui/sheet-draft/), [입력 검증과 포커스](/swiftui/form-focus/)
- **네트워크나 저장이 끼어들 때**: 화면이 사라지면 작업도 멈추게 하려면 [task(id:)](/swiftui/task-id/), 입력할 때마다 검색한다면 [Combine 검색 화면](/swiftui/combine-search/), 앱을 껐다 켜도 남겨야 한다면 [SwiftData](/swiftui/swiftdata/)
- **기본 부품으로 모자랄 때**: [직접 만드는 Layout](/swiftui/custom-layout/), [자식 크기를 부모에게 올리는 PreferenceKey](/swiftui/preference-key/), [UIKit 입력칸 연결](/swiftui/uikit-preview/)
- **데이터를 기다리는 동안**: 목록이 올 자리를 먼저 그려 두려면 [스켈레톤 UI 적용하기](/swiftui/skeleton-loading/)
- **모두가 쓸 수 있게 할 때**: [글자 크기와 VoiceOver](/swiftui/dynamic-type-accessibility/)

{% include series-list.html heading="학습 경로" %}
