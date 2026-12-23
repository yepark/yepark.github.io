---
title: "Swift 프로퍼티와 초기화"
parent: "Swift"
study_group: language
nav_order: 3
permalink: /swift/swift-property/
last_modified_at: 2026-12-15
seo:
  type: BlogPosting
date: 2026-11-01
description: "Swift 저장·연산·지연 프로퍼티가 언제 만들어지는지, 부모와 자식의 초기화 순서와 willSet·didSet이 불리는 때를 실행해 확인합니다."
first_written: 2026-11-01
last_modified_date: 2026-12-15
tags: [Swift, Property]
---

# Swift 프로퍼티와 초기화
{: .no_toc }

{% include article-toc.md %}

{: .note }
2021년 4월에 처음 쓴 글을 2026년 11월에 새로 썼다. 지금 본문은 2026년에 다시 쓴 내용이다.

Swift의 프로퍼티는 타입이나 인스턴스에 값을 연결한다. 값을 직접 저장하는 저장 프로퍼티뿐 아니라, 값을 계산하는 연산 프로퍼티와 변경을 감지하는 프로퍼티 옵저버도 제공한다.

## 변수와 프로퍼티를 연결해서 이해하기

사람을 표현하는 타입에 `name`과 `age`가 있으면 두 값이 프로퍼티다. 함수 안에서 잠깐 쓰는 지역 변수와 달리, 프로퍼티는 특정 인스턴스나 타입에 연결돼 있다.

본문을 읽을 때는 ‘실제 값을 보관하는가’, ‘접근할 때 계산하는가’, ‘바뀔 때 다른 동작을 하는가’를 나눠 보자. 저장 프로퍼티, 연산 프로퍼티, 옵저버가 각각 이 질문에 대응한다. `lazy`는 이 가운데 저장 값을 처음 만드는 시점을 늦춘다.

## 저장 프로퍼티

저장 프로퍼티는 클래스와 구조체의 인스턴스에 값을 보관한다. `var`는 변경 가능한 값, `let`은 초기화 후 변경할 수 없는 값을 선언한다.

```swift
struct User {
    let id: Int
    var name: String
}

var user = User(id: 1, name: "yep")
user.name = "YEP"
```

구조체는 값 타입이므로 인스턴스를 `let`으로 선언하면 내부의 `var` 프로퍼티도 변경할 수 없다.

```swift
let user = User(id: 1, name: "yep")
// user.name = "YEP" // 컴파일 오류
```

클래스는 참조 타입이다. 클래스 인스턴스를 가리키는 참조가 `let`이어도 인스턴스의 `var` 프로퍼티는 변경할 수 있다.

## 지연 저장 프로퍼티

`lazy` 프로퍼티는 처음 접근할 때 초기값을 만든다. 초기화 비용이 크거나, 인스턴스 초기화가 끝난 뒤에야 필요한 값이 있을 때 유용하다.

```swift
final class DataImporter {
    init() { print("importer 초기화") }
}

final class DataManager {
    lazy var importer = DataImporter()
}
```

`let manager = DataManager()`만 실행하면 위 출력은 없다. `manager.importer`에 처음 접근할 때 `importer 초기화`가 한 번 출력된다. 다음 접근에서는 이미 저장된 인스턴스를 사용한다.

지연 저장 프로퍼티는 초기화 시점이 늦기 때문에 반드시 `var`로 선언한다. 여러 스레드가 초기화되지 않은 `lazy` 프로퍼티에 동시에 접근하면 한 번만 초기화된다는 보장이 없다. 동시 접근 가능성이 있다면 별도의 동기화가 필요하다.

## 연산 프로퍼티

연산 프로퍼티는 값을 저장하지 않고 getter와 선택적 setter를 통해 값을 계산한다. 클래스, 구조체, 열거형에서 사용할 수 있다.

```swift
struct Rectangle {
    var width: Double
    var height: Double

    var area: Double {
        width * height
    }
}
```

setter가 필요한 경우 `newValue`를 사용하거나 이름을 직접 지정한다.

```swift
struct Temperature {
    var celsius: Double

    var fahrenheit: Double {
        get { celsius * 9 / 5 + 32 }
        set { celsius = (newValue - 32) * 5 / 9 }
    }
}
```

## 프로퍼티 옵저버

`willSet`은 새 값이 저장되기 직전에, `didSet`은 저장된 직후에 호출된다.

```swift
final class Progress {
    var value = 0 {
        willSet {
            print("변경 예정: \(newValue)")
        }
        didSet {
            print("변경 완료: \(oldValue) → \(value)")
        }
    }
}
```

자신이 선언한 저장 프로퍼티뿐 아니라 상속받은 프로퍼티에도 옵저버를 추가할 수 있다. 다만 프로퍼티 옵저버는 일반적인 이벤트 시스템을 대신하는 기능이 아니다. 상태 변경의 부수 효과가 커지면 메서드나 별도 타입으로 책임을 분리하는 편이 읽기 쉽다.

### 옵저버가 불리는 때와 불리지 않는 때

`init`에서 1을 넣고, 2로 바꾸고, 다시 2를 넣어 보았다.

```swift
final class Progress {
    var value: Int {
        willSet { print("willSet \(value) → \(newValue)") }
        didSet { print("didSet \(oldValue) → \(value)") }
    }

    init() {
        value = 1
        print("init에서 1을 넣음")
    }
}
```

```text
init에서 1을 넣음
willSet 1 → 2
didSet 1 → 2
-- 같은 값을 다시 넣는다
willSet 2 → 2
didSet 2 → 2
```

- 자기 `init`에서 값을 넣을 때는 불리지 않는다. 처음 값에도 같은 처리가 필요하면 메서드로 빼서 `init`에서 따로 부른다.
- 같은 값을 넣어도 불린다. 바뀔 때만 처리하려면 `didSet` 안에서 `oldValue`와 비교한다.

프로퍼티가 구조체라면 그 안의 값 하나만 바꿔도 옵저버가 불린다. `box.size.width = 5`를 실행한 결과다.

```text
didSet 1x1 → 5x1
```

구조체의 일부를 바꾸는 것은 구조체 전체를 새 값으로 바꾸는 것과 같기 때문이다.

`didSet` 안에서 자기 프로퍼티를 다시 고쳐도 옵저버가 또 불리지는 않는다. 100을 넘으면 100으로 되돌리는 프로퍼티에 150을 넣었다.

```text
didSet 0 → 150
최종 값 100
```

지금까지 본 옵저버의 동작을 한 흐름으로 모으면 이렇다.

1. **값을 넣는 곳이 자기 `init`인가?**
   - 예: 옵저버는 불리지 않는다
   - 아니오: 다음 단계로
2. **`willSet`** 새 값이 저장되기 직전에 불린다. 같은 값을 넣어도 불린다
3. **저장** 구조체라면 값 하나만 바꿔도 구조체 전체를 새 값으로 바꾸는 것과 같다
4. **`didSet`** 저장된 직후에 불린다. 안에서 자기 프로퍼티를 다시 고쳐도 옵저버가 또 불리지는 않는다
{: .logic-flow data-title="프로퍼티 옵저버가 불리는 흐름"}

## 프로퍼티 래퍼

프로퍼티 래퍼는 "값을 저장할 때마다 범위를 검사한다"처럼 여러 프로퍼티에 반복되는 저장 로직을 타입 하나로 만들어 `@이름` 표시로 재사용하게 하는 기능이다. SwiftUI의 `@State`, `@Binding`도 프로퍼티 래퍼다. 래퍼 타입은 `wrappedValue`를 제공해야 한다.

```swift
@propertyWrapper
struct Clamped<Value: Comparable> {
    private var value: Value
    private let range: ClosedRange<Value>

    init(wrappedValue: Value, _ range: ClosedRange<Value>) {
        self.range = range
        self.value = min(max(wrappedValue, range.lowerBound), range.upperBound)
    }

    var wrappedValue: Value {
        get { value }
        set { value = min(max(newValue, range.lowerBound), range.upperBound) }
    }
}

struct AudioSettings {
    @Clamped(0...100) var volume = 50
}
```

래퍼를 선언한 것만으로 출력은 없다. 다음을 이어서 실행하면 setter가 범위를 벗어난 값을 100으로 제한하는 것을 확인할 수 있다.

```swift
var settings = AudioSettings()
settings.volume = 150
print(settings.volume) // 100
```

## 타입 프로퍼티

타입 프로퍼티는 특정 인스턴스가 아니라 타입 자체에 속한다. `static`으로 선언하며, 클래스에서 재정의를 허용하는 연산 타입 프로퍼티는 `class`를 사용할 수 있다.

```swift
import Foundation

enum API {
    static let baseURL = URL(string: "https://example.com")!
}
```

저장 타입 프로퍼티는 처음 접근할 때 한 번만 초기화되며, 여러 스레드가 동시에 접근해도 초기화는 한 번만 수행된다.

## 전역 변수와 지역 변수

전역 변수는 함수·메서드·클로저·타입 바깥에 선언하고, 지역 변수는 그 안에 선언한다. Swift는 전역 변수와 지역 변수에도 연산 기능과 옵저버를 지원한다.

전역 상수와 변수는 별도의 `lazy` 표기 없이 지연 초기화된다. 반면 지역 변수는 지연 초기화되지 않는다. 다만 `main.swift`에 적은 전역 변수는 위에서부터 차례로 실행되는 코드라서, 적힌 자리에서 바로 만들어진다.

## 만들어지는 순서를 찍어 보기

지금까지 나온 프로퍼티가 언제 만들어지는지 한 번에 비교해 보자. 값을 만들 때 이름을 찍는 `make` 함수를 쓴다. 이 글의 출력은 macOS 27.2.1에서 Swift 6.4.2의 Swift 6 모드로 2026년 12월 15일에 실행한 결과다.

```swift
// main.swift가 아닌 파일에 둔다.
let globalValue = make("전역 변수")

final class Report {
    static let shared = make("static let")
    let stored = make("저장 프로퍼티")
    lazy var details = make("lazy var")

    var summary: String {
        make("연산 프로퍼티")
    }

    init() {
        print("init 본문")
    }
}
```

인스턴스를 만든 다음 `details`, `summary`, `shared`, `globalValue`를 두 번씩 읽었다.

```text
만듦: 저장 프로퍼티
init 본문
-- 인스턴스를 만들었다
만듦: lazy var
만듦: 연산 프로퍼티
만듦: 연산 프로퍼티
만듦: static let
만듦: 전역 변수
```

| 종류 | 만들어지는 때 | 두 번 읽으면 |
| --- | --- | --- |
| 저장 프로퍼티 | 인스턴스를 만들 때, `init` 본문보다 먼저 | 저장된 값 |
| `lazy var` | 처음 읽을 때 | 저장된 값 |
| 연산 프로퍼티 | 읽을 때마다 | 다시 계산 |
| `static let`, 전역 변수 | 처음 읽을 때 | 저장된 값 |
{: .compare}

연산 프로퍼티만 두 번 계산됐다. 정렬이나 큰 계산을 연산 프로퍼티에 넣고 반복문에서 읽으면 그때마다 다시 계산한다.

### 부모와 자식의 초기화 순서

상속한 클래스는 자식의 프로퍼티를 모두 채운 뒤에 `super.init()`을 부른다.

```swift
class Base {
    let base = make("부모의 프로퍼티")

    init() {
        print("부모 init 본문")
    }
}

final class Child: Base {
    let child = make("자식의 프로퍼티")
    let given: String

    override init() {
        print("자식 init 시작")
        given = make("자식 init에서 넣는 값")
        super.init()
        print("super.init() 다음")
    }
}
```

```text
만듦: 자식의 프로퍼티
자식 init 시작
만듦: 자식 init에서 넣는 값
만듦: 부모의 프로퍼티
부모 init 본문
super.init() 다음
```

자식의 값이 부모보다 먼저 채워진다. `given`을 넣기 전에 `super.init()`을 부르면 컴파일되지 않는다. 부모의 값이나 자기 메서드를 쓰는 코드는 `super.init()` 다음에 적는다.

1. **자식의 프로퍼티** 선언에 적은 `child`가 먼저 만들어진다
2. **자식 init 시작** `given`에 값을 넣는다. 이 값을 넣기 전에 `super.init()`을 부르면 컴파일되지 않는다
3. **`super.init()`** 부모의 프로퍼티가 만들어지고 부모 init 본문이 실행된다
4. **`super.init()` 다음** 부모의 값이나 자기 메서드를 쓰는 코드를 여기에 적는다
{: .logic-flow data-title="부모와 자식 클래스의 초기화 흐름"}

전체 코드는 [Types.swift](/assets/examples/swift/property-order/Types.swift)와 [main.swift](/assets/examples/swift/property-order/main.swift)에 있다.

```bash
swiftc -swift-version 6 main.swift Types.swift -o property
./property
```

## 정리

- 저장 프로퍼티는 `init` 본문보다 먼저, `lazy`와 `static`, 전역 변수는 처음 읽을 때 만들어진다.
- 연산 프로퍼티는 저장하지 않고 읽을 때마다 계산한다.
- 옵저버는 자기 `init`에서 불리지 않고, 같은 값을 넣어도 불린다.
- 자식 클래스는 자기 프로퍼티를 모두 채운 뒤 `super.init()`을 부른다.
{: .summary}

## 참고 자료

- [The Swift Programming Language: Properties](https://docs.swift.org/swift-book/LanguageGuide/Properties.html)
