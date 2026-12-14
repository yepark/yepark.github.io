import Foundation

final class Counter: @unchecked Sendable {
    var value = 0
}

final class LockedCounter: @unchecked Sendable {
    private let lock = NSLock()
    private var value = 0

    func add() { lock.withLock { value += 1 } }
    func current() -> Int { lock.withLock { value } }
}

actor SafeCounter {
    private(set) var value = 0

    func add() { value += 1 }
}

@main
struct Main {
    static func main() async {
        for round in 1...3 {
            let unsafe = Counter()
            let locked = LockedCounter()
            let safe = SafeCounter()
            await withTaskGroup(of: Void.self) { group in
                for _ in 0..<8 {
                    group.addTask {
                        for _ in 0..<100_000 { unsafe.value += 1 }
                    }
                    group.addTask {
                        for _ in 0..<100_000 { locked.add() }
                    }
                    group.addTask {
                        for _ in 0..<100_000 { await safe.add() }
                    }
                }
            }
            print("\(round)번째: 보호 없음 \(unsafe.value), 락 \(locked.current()), actor \(await safe.value)")
        }
    }
}
