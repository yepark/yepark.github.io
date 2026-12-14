import Dispatch
import Synchronization

// 완료 콜백을 주는 옛 API를 흉내 낸다. 취소하면 콜백을 부르지 않는다.
final class LegacyRequest: Sendable {
    private let cancelled = Mutex(false)

    func start(after seconds: Double, completion: @escaping @Sendable (Result<String, Error>) -> Void) {
        DispatchQueue.global().asyncAfter(deadline: .now() + seconds) {
            if !self.cancelled.withLock({ $0 }) {
                completion(.success("토큰"))
            }
        }
    }

    func cancel() {
        cancelled.withLock { $0 = true }
    }
}

// 완료와 취소 가운데 먼저 온 쪽만 재개한다.
final class OneShot: Sendable {
    private enum State {
        case waiting
        case ready(CheckedContinuation<String, Error>)
        case done(Result<String, Error>)
        case finished
    }

    private let state = Mutex(State.waiting)

    func set(_ continuation: CheckedContinuation<String, Error>) {
        let result: Result<String, Error>? = state.withLock { state in
            if case .done(let result) = state {
                state = .finished
                return result
            }
            state = .ready(continuation)
            return nil
        }
        if let result {
            continuation.resume(with: result)
        }
    }

    func finish(_ result: Result<String, Error>) {
        let continuation: CheckedContinuation<String, Error>? = state.withLock { state in
            switch state {
            case .waiting:
                state = .done(result)
                return nil
            case .ready(let continuation):
                state = .finished
                return continuation
            case .done, .finished:
                return nil
            }
        }
        continuation?.resume(with: result)
    }
}

func requestToken(after seconds: Double) async throws -> String {
    let request = LegacyRequest()
    let once = OneShot()
    return try await withTaskCancellationHandler {
        try await withCheckedThrowingContinuation { continuation in
            once.set(continuation)
            request.start(after: seconds) { once.finish($0) }
        }
    } onCancel: {
        request.cancel()
        once.finish(.failure(CancellationError()))
    }
}

func report(_ name: String, cancelAfter: Duration?) async throws {
    let clock = ContinuousClock()
    let start = clock.now
    let task = Task { try await requestToken(after: 1) }
    if let cancelAfter {
        try await Task.sleep(for: cancelAfter)
        task.cancel()
    }
    let text: String
    switch await task.result {
    case .success(let token): text = "\(token) 받음"
    case .failure(is CancellationError): text = "취소됨"
    case .failure(let error): text = "실패 \(error)"
    }
    let parts = (clock.now - start).components
    let tenths = (Double(parts.seconds) + Double(parts.attoseconds) / 1e18) * 10
    print("\(name): \(text), \(tenths.rounded() / 10)초")
}

try await report("그대로 기다림", cancelAfter: nil)
try await report("0.2초 뒤 취소", cancelAfter: .milliseconds(200))
try await report("시작하자마자 취소", cancelAfter: .zero)

// 완료와 취소를 거의 동시에 일으켜도 두 번 재개하지 않는지 본다.
var received = 0
var cancelled = 0
for _ in 0..<2_000 {
    let task = Task { try await requestToken(after: 0.001) }
    try await Task.sleep(for: .microseconds(900))
    task.cancel()
    switch await task.result {
    case .success: received += 1
    case .failure: cancelled += 1
    }
}
print("거의 동시에 2000번: 받음 \(received), 취소됨 \(cancelled)")
