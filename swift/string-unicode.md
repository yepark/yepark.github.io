---
title: "Swift 문자열의 글자 수와 인덱스 제대로 다루기"
description: "이모지와 조합 문자가 들어 있는 String을 잘라 보고 Character·UTF-8·UTF-16과 NSRange 사이의 차이를 실제 출력으로 확인합니다."
parent: Swift
study_group: language
nav_order: 7
permalink: /swift/string-unicode/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [Swift]
---

# Swift 문자열의 글자 수와 인덱스 제대로 다루기
{: .no_toc }

{% include article-toc.md %}

메모 앞 두 글자를 미리보기로 보여 주려는데 가족 이모지가 들어왔다고 하자. 화면에서는 이모지 하나여도 저장된 유니코드 값과 바이트는 여러 개다. 자를 단위를 먼저 정해야 문자열을 온전히 유지할 수 있다.

Swift의 `Character`는 여러 유니코드 값을 묶어 한 글자로 다루는 단위다. `String.count`는 이 단위의 개수를 센다. 파일과 네트워크 본문 크기는 바이트로 센다.

## 네 가지 단위로 세고 잘라 보기

전체 코드를 `string.swift`로 저장하고 `swift -swift-version 6 string.swift`를 실행한다. `Foundation`은 마지막의 범위 변환에 필요하다.

```swift
import Foundation

let note = "A👨‍👩‍👧‍👦한e\u{301}"
print("Character:", note.count)
print("Unicode scalar:", note.unicodeScalars.count)
print("UTF-8:", note.utf8.count)
print("UTF-16:", note.utf16.count)

for (offset, character) in note.enumerated() {
	print(offset, character)
}

let family = note.index(after: note.startIndex)
print("두 번째 글자:", note[family])
let end = note.index(family, offsetBy: 2)
let excerpt = String(note[family..<end])
print("잘라낸 문자열:", excerpt)

let composed = "\u{00E9}"
let decomposed = "e\u{0301}"
print("문자열 비교:", composed == decomposed)
print("UTF-8 비교:", Array(composed.utf8) == Array(decomposed.utf8))

let range = note.range(of: "한e\u{301}")!
let nsRange = NSRange(range, in: note)
print("NSRange:", nsRange.location, nsRange.length)
let restored = Range(nsRange, in: note)!
print("범위 복원:", note[restored])

precondition(note.count == 4)
precondition(excerpt == "👨‍👩‍👧‍👦한")
precondition(composed == decomposed)
precondition(note[restored] == "한e\u{301}")
```

macOS 27.2.1과 Swift 6.4.2에서 실행했다.

```text
Character: 4
Unicode scalar: 11
UTF-8: 32
UTF-16: 15
0 A
1 👨‍👩‍👧‍👦
2 한
3 é
두 번째 글자: 👨‍👩‍👧‍👦
잘라낸 문자열: 👨‍👩‍👧‍👦한
문자열 비교: true
UTF-8 비교: false
NSRange: 12 3
범위 복원: 한é
```

가족 이모지는 사람 이모지 네 개를 연결 문자 세 개로 이어 놓았다. 마지막 글자는 `e`와 결합 악센트를 합쳤다.

| 단위 | 개수 | 필요한 곳 |
| --- | ---: | --- |
| Character | 4 | 사용자에게 보여 줄 글자 단위 순회 |
| Unicode scalar | 11 | 유니코드 구성 값 분석 |
| UTF-8 바이트 | 32 | UTF-8 파일과 요청 본문의 크기 |
| UTF-16 코드 단위 | 15 | Foundation의 문자열 범위와 교환 |
{: .compare}

서버가 바이트 길이로 제한하면 `count`만 확인해서 요청 크기를 판단할 수 없다. UTF-16 기준으로 길이를 세는 API도 해당 단위에 맞춰야 한다.

## String.Index가 가리키는 위치

배열은 `array[1]`로 두 번째 원소를 읽는다. Swift 문자열의 첨자는 `String.Index`를 받는다. 문자마다 바이트 수와 코드 단위 수가 다르므로 위치를 해당 문자열에서 구한다.

`family`는 `startIndex`에서 한 글자 이동한 위치다. 거기서 두 글자 더 이동한 `end`까지 반열린 범위를 만들면 가족 이모지와 한글이 들어간다. 범위 끝 위치 자체는 결과에 포함되지 않는다.

1. **`startIndex`** 첫 글자 `A`의 위치
2. **`family`** `index(after:)`로 한 글자 이동한 가족 이모지 위치
3. **`end`** `index(family, offsetBy: 2)`로 두 글자 더 이동한 위치
4. **`excerpt`** `family..<end`는 끝 위치를 빼고 `👨‍👩‍👧‍👦한`을 담는다
{: .flow}

{: .warning }
`endIndex`는 마지막 글자 바로 뒤 위치다. 빈 문자열에서는 `startIndex`와 `endIndex`가 같다. 두 경우 모두 그 위치를 첨자로 글자를 읽을 수 없다. 문자열 변경 후에는 변경 전 인덱스를 계속 사용하지 말고 필요한 범위를 다시 구한다.

`index(_:offsetBy:)`는 글자 수만큼 이동하며 순회가 필요하다. 긴 문자열에서 정수 위치마다 처음부터 인덱스를 다시 계산하면 앞부분을 반복해서 지난다. 전체 읽기에는 예제의 `enumerated()`처럼 한 번의 순회를 쓴다.

처음 몇 글자가 필요하면 `prefix(2)`로 의도를 표현할 수 있다. 결과인 `Substring`은 원본 저장 공간을 공유할 수 있다. 작은 조각을 장기간 보관할 때는 `String(...)`으로 독립된 문자열을 만든다.

## 문자열 비교와 바이트 비교의 결과가 다른 이유

`composed`는 악센트를 포함하는 값 하나로 `é`를 만든다. `decomposed`는 `e` 뒤에 결합 악센트를 붙인다.

Swift 문자열 비교는 정규적으로 동등한 표현을 같은 글자로 판단한다. 그래서 `==`는 참이고 UTF-8 배열 비교는 거짓이다.

파일 해시나 전자서명은 실제 바이트를 처리한다. 서명할 데이터를 양쪽이 같은 바이트로 만드는 규칙은 프로토콜에서 정해야 한다. 이미 서명된 데이터를 표시 방식에 맞춰 정규화하면 검증할 바이트도 바뀐다.

{: .note }
문자열의 정규 동등성은 대소문자 무시나 시각적으로 비슷한 모든 문자의 동등성까지 제공하지 않는다. 사용자 이름과 검색어의 비교 정책은 별도로 정한다.

## NSRange와 Swift 범위 연결하기

Foundation 문자열 API의 `NSRange`는 UTF-16 코드 단위로 해석한다. 예제의 마지막 `한é`는 두 Character이고 세 UTF-16 코드 단위다. 앞의 `A`와 가족 이모지가 UTF-16에서 합계 12개를 차지하므로 `NSRange`는 위치 12, 길이 3이다.

`NSRange(range, in: note)`는 Swift 범위를 그 문자열의 UTF-16 범위로 바꾼다. 반대 방향은 `Range(nsRange, in: note)`다. 변환에 넘기는 문자열은 범위를 계산했던 문자열과 같아야 한다.

외부에서 받은 범위는 변환 결과가 없을 수 있다. 예제는 같은 문자열에서 만든 범위를 곧바로 되돌리므로 강제 추출했다. 정규식 결과나 편집기 입력을 연결할 때는 옵셔널 결과를 확인하고 유효한 범위만 처리한다.

1. **Swift 범위** `note.range(of:)`로 `한é`의 범위를 구한다
2. **UTF-16 범위로 변환** `NSRange(range, in: note)`가 위치 12, 길이 3을 만든다
3. **Swift 범위로 복원** `Range(nsRange, in: note)`에는 범위를 계산했던 문자열과 같은 문자열을 넘긴다
4. **변환 결과가 있나?**
   - 있다: 유효한 범위이므로 처리한다. 예제는 같은 문자열에서 만든 범위라 강제 추출했다
   - 없다: 외부에서 받은 범위는 변환 결과가 없을 수 있으니 처리하지 않는다
5. **결과** `note[restored]`가 `한é`를 돌려준다
{: .logic-flow data-title="NSRange와 Swift 범위를 오가는 흐름"}

## 정리

화면 글자 수, 유니코드 구성 값, 저장 바이트 수를 따로 확인했다. 인덱스는 해당 문자열에서 계산하고, Foundation과 범위를 교환할 때 같은 문자열을 사용했다.

다음 글에서는 값이 같다는 판단이 컬렉션에 미치는 영향을 본다. [Hashable과 식별자](/swift/hashable-identity/)

## 참고

- [Swift 언어 안내의 문자열과 문자](https://docs.swift.org/swift-book/LanguageGuide/StringsAndCharacters.html)
- [Apple String](https://developer.apple.com/documentation/swift/string)
- [Apple NSRange](https://developer.apple.com/documentation/foundation/nsrange)
