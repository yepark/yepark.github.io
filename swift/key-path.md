---
robots: noindex
adsense_exclude: true
sitemap: false
nav_exclude: true
search_exclude: true
title: "Swift KeyPath로 정렬 기준 전달하기"
description: "KeyPath로 구조체의 프로퍼티를 정렬 기준으로 넘기고 WritableKeyPath로 값을 고치는 예제를 Swift 6에서 실행합니다."
parent: Swift
study_group: language
nav_order: 9
permalink: /swift/key-path/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [Swift, KeyPath, Generics]
---

# Swift KeyPath로 정렬 기준 전달하기
{: .no_toc }

{% include article-toc.md %}

제목으로 정렬하는 함수와 점수로 정렬하는 함수에는 같은 비교 로직이 들어간다. 호출하는 곳에서 비교할 프로퍼티를 넘기면 정렬 함수 하나로 두 경우를 처리할 수 있다. Swift에서 타입과 프로퍼티를 값으로 묶어 넘기는 문법이 **키 경로**다. 예를 들어 `\Score.points`는 `Score`에서 `points`를 찾아가는 키 경로다.

## 점수와 제목으로 같은 배열 정렬하기

아래 코드를 `key-path.swift`로 저장하고 `swift -swift-version 6 key-path.swift`를 실행한다.

```swift
struct Score {
	let title: String
	var points: Int
}

func ranked<Root, Value: Comparable>(
	_ items: [Root],
	by keyPath: KeyPath<Root, Value>
) -> [Root] {
	items.sorted { $0[keyPath: keyPath] < $1[keyPath: keyPath] }
}

func update<Root, Value>(
	_ item: inout Root,
	at keyPath: WritableKeyPath<Root, Value>,
	to value: Value
) {
	item[keyPath: keyPath] = value
}

var notes = [
	Score(title: "오류 처리", points: 30),
	Score(title: "옵셔널", points: 10),
	Score(title: "클로저", points: 20)
]

let pointsPath = \Score.points
print("점수 순서:", ranked(notes, by: pointsPath).map(\.points))

update(&notes[1], at: pointsPath, to: 40)
print("수정 후 순서:", ranked(notes, by: pointsPath).map(\.points))
print("제목 순서:", ranked(notes, by: \Score.title).map(\.title))
```

Swift 6.4.2에서 확인한 출력이다.

```text
점수 순서: [10, 20, 30]
수정 후 순서: [20, 30, 40]
제목 순서: ["오류 처리", "옵셔널", "클로저"]
```

`ranked(notes, by: pointsPath)`에서는 점수의 타입인 `Int`로 비교한다. `ranked(notes, by: \Score.title)`에서는 제목의 타입인 `String`으로 비교한다. 두 호출 모두 같은 `ranked`를 쓴다.

위 코드가 따라가는 순서는 이렇다.

1. **경로 준비** `let pointsPath = \Score.points`로 점수의 위치를 값으로 만든다
2. **점수 순서** `ranked(notes, by: pointsPath)`가 `Int`로 비교해 `[10, 20, 30]`을 낸다
3. **값 수정** `update(&notes[1], at: pointsPath, to: 40)`이 같은 경로로 점수를 쓴다
4. **다시 정렬** 같은 `ranked`가 `[20, 30, 40]`을 낸다
5. **제목 순서** `\Score.title`을 넘기면 같은 `ranked`가 `String`으로 비교한다
{: .logic-flow data-title="키 경로 하나로 읽고 쓰는 흐름"}

## KeyPath의 두 타입 읽기

`KeyPath<Root, Value>`의 `Root`는 어디에서 출발하는지, `Value`는 도착한 프로퍼티의 타입이 무엇인지 나타낸다. `\Score.title`에는 `Score`와 `String`이라는 정보가 함께 들어 있다. `item[keyPath: keyPath]`는 받은 경로를 `item`에 적용해 값을 읽는 문법이다.

`ranked`는 프로퍼티를 읽고 `<`로 비교한다. 그래서 `Value: Comparable`을 요구한다. 선언을 읽으면 배열 원소와 정렬 기준 사이의 관계가 보인다. `[Score]`를 넘겼다면 첫 타입이 `Score`인 경로를 넘겨야 한다.

{: .tip }
`map(\.points)`에서 `Score`는 생략돼 있다. 컴파일러가 배열 원소의 타입을 알기 때문에 `\Score.points`로 해석할 수 있다. 이 자리에서는 키 경로 표현식이 각 원소에서 `points`를 읽는 함수로 쓰인다.

## 바꿀 수 있는 프로퍼티 고르기

`update`는 읽기와 쓰기가 가능한 `WritableKeyPath`를 받는다. `points`는 `var`이고 구조체 원소를 바꿀 수 있도록 `&notes[1]`을 넘겼다. 반면 `title`은 `let`이다. `\Score.title`은 정렬에 쓸 수 있고, `update`의 쓰기 인자로는 타입 검사를 통과하지 못한다.

| 타입 | 사용할 때 |
| --- | --- |
| `KeyPath<Root, Value>` | 읽기만 필요한 함수에 경로를 전달할 때 |
| `WritableKeyPath<Root, Value>` | 변경 가능한 원본에 값을 쓸 때 |
| `ReferenceWritableKeyPath<Root, Value>` | 경로가 가리키는 참조의 프로퍼티를 바꿀 때 |
{: .compare}

프로퍼티 이름으로 값을 찾는 Objective-C의 KVC와 비교할 때는 경로의 타입을 보면 된다. KVC의 `valueForKeyPath:`는 문자열을 받는다. Swift의 `\Score.title`에는 출발 타입과 도착 타입이 있어서 함수가 받을 수 있는 경로를 컴파일러가 검사한다.

## 정리

- `\Score.points`로 점수의 위치를 값처럼 전달한다.
- 프로퍼티 읽기는 `KeyPath`, 쓰기까지 요구하는 함수는 `WritableKeyPath`를 받는다.
- 고정된 필드를 한 번 읽는다면 `note.points`로 충분하다. 정렬 기준처럼 호출하는 쪽에서 프로퍼티를 골라야 할 때 키 경로를 사용한다.
{: .summary}

이어 [SwiftData로 데이터 저장하기]({{ '/swiftui/swiftdata/' | relative_url }})에서 `@Query`가 키 경로를 정렬 기준으로 받는 예를 볼 수 있다.

## 참고

- [Swift Evolution · SE-0161 Smart KeyPaths](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0161-key-paths.md)
- [Swift Evolution · SE-0249 Key Path Expressions as Functions](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0249-key-path-literal-function-expressions.md)
- [Apple · WritableKeyPath](https://developer.apple.com/documentation/swift/writablekeypath)
- [Apple · ReferenceWritableKeyPath](https://developer.apple.com/documentation/swift/referencewritablekeypath)
