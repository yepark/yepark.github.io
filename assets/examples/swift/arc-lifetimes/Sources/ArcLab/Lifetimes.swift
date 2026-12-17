// ARC 실험에 쓰는 타입들. 모든 클래스는 init과 deinit에서 이름을 찍는다.

// MARK: 1. 참조 개수와 해제 시점

final class Room {
    let name: String

    init(_ name: String) {
        self.name = name
        print("  init Room(\(name))")
    }

    deinit {
        print("  deinit Room(\(name))")
    }
}

// MARK: 2. 소멸 순서: deinit 본문이 끝난 뒤 저장 프로퍼티가 놓인다

final class Lamp {
    init() { print("  init Lamp") }
    deinit { print("  deinit Lamp") }
}

final class House {
    let lamp = Lamp()

    init() { print("  init House") }

    deinit {
        // 이 줄이 실행될 때 lamp는 아직 살아 있다.
        print("  deinit House (lamp에 아직 접근할 수 있다: \(type(of: lamp)))")
    }
}

// MARK: 3. 두 객체가 서로를 강하게 잡는 순환

final class LeakyFolder {
    let name: String
    var files: [LeakyFile] = []

    init(_ name: String) {
        self.name = name
        print("  init LeakyFolder(\(name))")
    }

    deinit { print("  deinit LeakyFolder(\(name))") }
}

final class LeakyFile {
    let name: String
    var folder: LeakyFolder?          // 강한 역참조: 순환을 만든다

    init(_ name: String) {
        self.name = name
        print("  init LeakyFile(\(name))")
    }

    deinit { print("  deinit LeakyFile(\(name))") }
}

final class Folder {
    let name: String
    var files: [File] = []

    init(_ name: String) {
        self.name = name
        print("  init Folder(\(name))")
    }

    deinit { print("  deinit Folder(\(name))") }
}

final class File {
    let name: String
    weak var folder: Folder?          // 약한 역참조: 개수를 올리지 않는다

    init(_ name: String) {
        self.name = name
        print("  init File(\(name))")
    }

    deinit { print("  deinit File(\(name))") }
}

// MARK: 4. 클로저가 만드는 순환

final class Downloader {
    let name: String
    var onFinish: (() -> Void)?
    private(set) var finishedCount = 0

    init(_ name: String) {
        self.name = name
        print("  init Downloader(\(name))")
    }

    deinit { print("  deinit Downloader(\(name))") }

    /// self가 onFinish를 갖고, onFinish가 self를 갖는다.
    func prepareStrong() {
        onFinish = {
            self.finishedCount += 1
            print("  \(self.name) 완료 \(self.finishedCount)회")
        }
    }

    /// 클로저는 self를 약하게 잡고, 실행하는 동안에만 강한 참조로 바꾼다.
    func prepareWeak() {
        onFinish = { [weak self] in
            guard let self else {
                print("  이미 해제된 Downloader라 아무것도 하지 않는다")
                return
            }
            self.finishedCount += 1
            print("  \(self.name) 완료 \(self.finishedCount)회")
        }
    }

    func finish() {
        onFinish?()
    }
}

// MARK: 5. unowned: 상대가 반드시 더 오래 산다고 약속할 때

final class Order {
    let number: Int
    var receipt: Receipt?

    init(number: Int) {
        self.number = number
        print("  init Order(\(number))")
    }

    deinit { print("  deinit Order(\(number))") }
}

final class Receipt {
    unowned let order: Order          // 주문 없이 영수증만 남는 일은 없다는 약속

    init(order: Order) {
        self.order = order
        print("  init Receipt(주문 \(order.number))")
    }

    var summary: String { "주문 \(order.number)의 영수증" }

    deinit { print("  deinit Receipt") }
}

// MARK: 6. 끝나지 않는 Task와 self

@MainActor
final class PriceBoard {
    let name: String
    private var task: Task<Void, Never>?
    private(set) var lastPrice = 0

    init(name: String) {
        self.name = name
        print("  init PriceBoard(\(name))")
    }

    deinit {
        print("  deinit PriceBoard(\(name))")
        task?.cancel()
    }

    /// 반복문 앞에서 self를 꺼낸다. 스트림이 끝날 때까지 self를 강하게 잡는다.
    func startHoldingSelf(_ prices: AsyncStream<Int>) {
        task = Task { [weak self] in
            guard let self else { return }
            for await price in prices {
                self.lastPrice = price
            }
            print("  \(name): 반복 종료")
        }
    }

    /// 값이 올 때마다 self를 꺼낸다. 기다리는 동안에는 약한 참조만 남는다.
    func startWeakPerValue(_ prices: AsyncStream<Int>) {
        task = Task { [weak self] in
            for await price in prices {
                guard let self else { break }
                self.lastPrice = price
            }
            print("  약한 참조 반복 종료")
        }
    }
}

// MARK: 도우미

func report(_ label: String, alive: Bool) {
    print("  → \(label): \(alive ? "살아 있음" : "해제됨")")
}

func section(_ title: String) {
    print("\n== \(title)")
}
