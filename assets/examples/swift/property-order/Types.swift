import Foundation

func make(_ name: String) -> String {
    print("  만듦: \(name)")
    return name
}

// 전역 변수. main.swift가 아닌 파일에 둔다.
let globalValue = make("전역 변수")

final class Report {
    static let shared = make("static let")
    let stored = make("저장 프로퍼티")
    lazy var details = make("lazy var")

    var summary: String {
        make("연산 프로퍼티")
    }

    init() {
        print("  init 본문")
    }
}

class Base {
    let base = make("부모의 프로퍼티")

    init() {
        print("  부모 init 본문")
    }
}

final class Child: Base {
    let child = make("자식의 프로퍼티")
    let given: String

    override init() {
        print("  자식 init 시작")
        given = make("자식 init에서 넣는 값")
        super.init()
        print("  super.init() 다음")
    }
}

final class Progress {
    var value: Int {
        willSet { print("  willSet \(value) → \(newValue)") }
        didSet { print("  didSet \(oldValue) → \(value)") }
    }

    init() {
        value = 1
        print("  init에서 1을 넣음")
    }
}

struct Size {
    var width = 1
    var height = 1
}

final class Box {
    var size = Size() {
        didSet { print("  didSet \(oldValue.width)x\(oldValue.height) → \(size.width)x\(size.height)") }
    }
}

final class Limited {
    var percent = 0 {
        didSet {
            print("  didSet \(oldValue) → \(percent)")
            if percent > 100 {
                percent = 100
            }
        }
    }
}
