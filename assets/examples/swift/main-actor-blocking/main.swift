import Foundation

// 0.5초 남짓 걸리는 동기 계산이다.
nonisolated func heavySum() -> Int {
    let clock = ContinuousClock()
    let end = clock.now + .milliseconds(500)
    var total = 0
    while clock.now < end {
        total &+= 1
    }
    return total
}

// 격리를 적지 않은 async 함수다.
nonisolated func plainAsyncSum() async -> Int {
    heavySum()
}

// 호출한 쪽과 상관없이 동시 실행기에서 돈다.
@concurrent
nonisolated func concurrentSum() async -> Int {
    heavySum()
}

// 10밀리초마다 깨어나 메인 액터가 얼마나 오래 막혔는지 잰다.
@MainActor
final class Heartbeat {
    private var longest = Duration.zero
    private var task: Task<Void, Never>?

    func start() {
        task = Task {
            let clock = ContinuousClock()
            var last = clock.now
            while !Task.isCancelled {
                try? await Task.sleep(for: .milliseconds(10))
                let now = clock.now
                longest = max(longest, now - last)
                last = now
            }
        }
    }

    func stop() -> Int {
        task?.cancel()
        let parts = longest.components
        return Int((Double(parts.seconds) * 1000 + Double(parts.attoseconds) / 1e15).rounded())
    }
}

@MainActor
func measure(_ name: String, _ work: @escaping @MainActor () async -> Void) async throws {
    let heartbeat = Heartbeat()
    heartbeat.start()
    try await Task.sleep(for: .milliseconds(100))
    await Task { await work() }.value
    try await Task.sleep(for: .milliseconds(100))
    print("\(name): 가장 길게 막힌 시간 \(heartbeat.stop())ms")
}

try await measure("0.5초 기다리기(Task.sleep)") { try? await Task.sleep(for: .milliseconds(500)) }
try await measure("Task 안에서 바로 계산") { _ = heavySum() }
try await measure("격리를 적지 않은 async 함수") { _ = await plainAsyncSum() }
try await measure("@concurrent 함수") { _ = await concurrentSum() }
