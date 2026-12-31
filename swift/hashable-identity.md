---
robots: noindex
adsense_exclude: true
sitemap: false
nav_exclude: true
search_exclude: true
title: "Swift Hashable에서 같은 값과 같은 ID 구분하기"
description: "수정된 글을 Dictionary에서 갱신하는 예제로 Equatable·Hashable·Identifiable의 역할과 해시 충돌, 키 설계 조건을 확인합니다."
parent: Swift
study_group: language
nav_order: 8
permalink: /swift/hashable-identity/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [Swift]
---

# Swift Hashable에서 같은 값과 같은 ID 구분하기
{: .no_toc }

{% include article-toc.md %}

서버에서 42번 글을 받았다. 잠시 뒤 같은 글의 수정된 제목이 다시 왔다. 캐시에는 항목 하나가 남고 제목은 새 값이어야 한다. 선택 목록에서도 같은 글을 두 번 선택할 필요가 없다.

이때 같은 글을 가리키는 ID와 글의 전체 내용이 같은지 판단하는 기준을 정해야 한다. Swift의 `Identifiable`, `Equatable`, `Hashable`이 각각 그 판단에 필요한 인터페이스를 제공한다.

## 글 ID로 캐시와 선택 목록 만들기

전체를 `hashable.swift`로 저장하고 `swift -swift-version 6 hashable.swift`를 실행한다. ID는 서버가 부여한 정수라고 가정한다.

```swift
struct ArticleID: Hashable {
	let rawValue: Int
}

struct Article: Identifiable, Equatable {
	let id: ArticleID
	var title: String
}

let id = ArticleID(rawValue: 42)
let first = Article(id: id, title: "초안")
let edited = Article(id: id, title: "수정본")

print("식별자 일치:", first.id == edited.id)
print("전체 값 일치:", first == edited)

var titles: [ArticleID: String] = [:]
titles[first.id] = first.title
titles[edited.id] = edited.title
print("딕셔너리 항목:", titles.count)
print("저장된 제목:", titles[id]!)

var selected: Set<ArticleID> = []
print("첫 삽입:", selected.insert(id).inserted)
print("중복 삽입:", selected.insert(id).inserted)

struct FoldedName: Hashable {
	private let normalized: String

	init(_ text: String) {
		normalized = text.lowercased()
	}

	static func == (lhs: Self, rhs: Self) -> Bool {
		lhs.normalized == rhs.normalized
	}

	func hash(into hasher: inout Hasher) {
		hasher.combine(normalized)
	}
}

let names: Set<FoldedName> = [FoldedName("Swift"), FoldedName("SWIFT")]
print("이름 개수:", names.count)

struct CollisionKey: Hashable {
	let id: Int

	func hash(into hasher: inout Hasher) {
		hasher.combine(0)
	}
}

let collisions: Set<CollisionKey> = [CollisionKey(id: 1), CollisionKey(id: 2)]
print("충돌 실험 원소:", collisions.count)
precondition(titles.count == 1 && titles[id] == "수정본")
precondition(selected.count == 1)
precondition(names.count == 1)
precondition(collisions.count == 2)
```

macOS 27.2.1과 Swift 6.4.2에서 확인한 출력이다.

```text
식별자 일치: true
전체 값 일치: false
딕셔너리 항목: 1
저장된 제목: 수정본
첫 삽입: true
중복 삽입: false
이름 개수: 1
충돌 실험 원소: 2
```

`ArticleID`는 Hashable을 선언했고 저장 프로퍼티인 Int도 Hashable이다. 컴파일러가 동등성과 해시 구현을 합성한다. Article의 합성된 Equatable은 id와 title을 모두 비교한다.

두 글의 ID는 같고 전체 값은 다르다. 딕셔너리는 ID를 키로 썼으므로 두 번째 대입에서 기존 항목의 제목을 갱신했다.

## 세 프로토콜이 묻는 것

| 프로토콜 | 예제에서의 질문 |
| --- | --- |
| Identifiable | 이 글을 계속 가리킬 ID가 무엇인가 |
| Equatable | 두 글 값의 ID와 제목이 모두 같은가 |
| Hashable | 같은 키를 찾는 데 어떤 값을 해시에 넣는가 |
{: .compare}

Identifiable은 두 Article의 전체 값 비교를 정의하지 않는다. 같은 ID를 가지고도 제목이 달라질 수 있다.

SwiftUI 목록에서 제목 변경 이후에도 같은 행의 상태를 유지하려면 안정된 ID를 제공한다. 전체 글 값이 변경되었다는 이유로 행의 식별자가 바뀌면 행이 보관하던 상태의 수명에도 영향을 준다. [뷰 정체성](/swiftui/identity-navigation/)

## 해시 충돌이 있어도 서로 다른 값은 남는다

해시는 많은 값을 정수로 대응시키므로 서로 다른 값에 같은 해시가 생길 수 있다. 이를 충돌이라고 한다. 컬렉션은 해시와 동등성 비교를 함께 사용한다.

CollisionKey는 모든 키에 같은 해시 입력 0을 준다. 그래도 ID가 1인 키와 2인 키가 모두 남아 count는 2다. 합성된 동등성 비교가 두 키를 다르게 판단하기 때문이다.

1. **해시 입력** `CollisionKey`는 ID가 1인 키와 2인 키 모두에 0을 넣는다
2. **충돌** 서로 다른 값에 같은 해시가 생긴다
3. **동등성 비교에서 같은가?**
   - 같음: 같은 값으로 판단해 하나만 남는다
   - 다름: 합성된 동등성 비교가 두 키를 다르게 판단해 둘 다 남는다
4. **결과** `collisions.count`는 2다
{: .logic-flow data-title="해시 충돌 뒤 동등성으로 가르는 흐름"}

이는 충돌 후 동등성 검사를 관찰하는 실험이다. 실제 구현에는 동등성을 결정하는 값을 해시에 넣는다. 모든 키를 같은 해시로 모으면 조회할 때 비교해야 할 후보가 늘어난다.

{: .warning }
같은 값은 같은 해시 입력을 같은 순서로 제공해야 한다. 해시가 같다는 사실만으로 두 값이 같다고 판단할 수는 없다.

## 직접 구현할 때 같은 기준 유지하기

FoldedName은 문자열을 소문자로 바꿔 보관한다. 이 예제에서 Swift와 SWIFT를 같은 이름으로 취급하려는 정책이다.

동등성 비교에 쓰는 normalized를 해시에도 넣는다. 비교에는 소문자 값을 쓰고 해시에는 원래 값을 넣으면 Hashable 계약을 어긴다.

실제 사용자 이름에는 허용 문자, 공백, 언어별 대소문자, 유니코드 정규화 규칙이 더 필요할 수 있다. 이 실행은 영어 이름 두 개만 확인했다. 서비스의 계정 정책에 맞게 비교 규칙을 먼저 정한다.

직접 구현할 필요가 없으면 컴파일러 합성을 사용한다. 프로퍼티를 바꿀 때 동등성과 해시를 함께 맞추기 쉽다.

## 키를 넣은 뒤 기준을 바꾸지 않기

ArticleID의 rawValue는 let이다. 컬렉션에 삽입한 키의 해시 기준이 이후에 바뀌지 않게 한다.

클래스 인스턴스를 키로 쓰면서 해시에 사용한 프로퍼티를 수정하면 삽입 때의 해시와 조회 때의 해시가 달라질 수 있다. 수정 가능한 내용과 식별용 키를 나누면 캐시를 갱신할 때 이 문제를 피하기 쉽다.

Swift의 hashValue는 실행을 넘어 저장할 ID로 사용할 수 없다. 다음 실행에서도 같다는 보장이 없기 때문이다. 디스크와 서버에는 ArticleID.rawValue처럼 원래 식별자를 저장한다.

## 중복 삽입의 결과 확인하기

Set.insert의 반환값은 inserted를 제공한다. 처음은 참이고 중복 삽입은 거짓이다. contains를 먼저 호출하지 않아도 삽입 결과에서 중복 여부를 알 수 있다.

Set과 Dictionary의 순회를 표시 순서로 의존하지 않는다. 정렬할 화면에서는 별도의 정렬 기준을 적용한다. 예제 출력도 순서에 의존하지 않는 개수와 한 키의 조회만 사용했다.

## 정리

캐시의 키는 안정된 ID로 두고 전체 값의 변경은 Equatable로 확인했다. 해시는 동등성과 같은 기준을 사용하고, 충돌했을 때도 서로 다른 값이 남는 것을 실행으로 확인했다.

다음으로 ID를 화면 이동 경로에 담는 사례를 볼 수 있다. [NavigationStack 경로 관리](/swiftui/navigation-path/)

## 참고

- [Apple Hashable](https://developer.apple.com/documentation/swift/hashable)
- [Apple Equatable](https://developer.apple.com/documentation/swift/equatable)
- [Apple Identifiable](https://developer.apple.com/documentation/swift/identifiable)
- [Apple Hasher](https://developer.apple.com/documentation/swift/hasher)
- [Swift 언어 안내의 컬렉션](https://docs.swift.org/latest/documentation/the-swift-programming-language/collectiontypes/)
