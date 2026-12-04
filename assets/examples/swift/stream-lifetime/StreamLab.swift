import Synchronization

final class CallbackSource: Sendable {
    private let state = Mutex<(handler: (@Sendable (Int) -> Void)?, stops: Int)>((nil, 0))

    func start(_ handler: @escaping @Sendable (Int) -> Void) {
        state.withLock { $0.handler = handler }
    }

    func emit(_ value: Int) {
        let handler = state.withLock { $0.handler }
        handler?(value)
    }

    func stop() {
        state.withLock {
            if $0.handler != nil {
                $0.handler = nil
                $0.stops += 1
            }
        }
    }

    var stops: Int { state.withLock { $0.stops } }
}

struct ReadingSubscription: Sendable {
    let stream: AsyncStream<Int>
    let stop: @Sendable () -> Void
}

func subscribe(to source: CallbackSource) -> ReadingSubscription {
    let pair = AsyncStream<Int>.makeStream(bufferingPolicy: .bufferingNewest(1))
    pair.continuation.onTermination = { _ in source.stop() }
    source.start { value in _ = pair.continuation.yield(value) }
    return ReadingSubscription(stream: pair.stream, stop: { pair.continuation.finish() })
}

func probeBuffer(_ policy: AsyncStream<Int>.Continuation.BufferingPolicy) async -> [Int] {
    let pair = AsyncStream<Int>.makeStream(bufferingPolicy: policy)
    for value in 1...3 {
        if case .dropped(let dropped) = pair.continuation.yield(value) {
            print("dropped=\(dropped)")
        }
    }
    pair.continuation.finish()
    var values: [Int] = []
    for await value in pair.stream { values.append(value) }
    if case .terminated = pair.continuation.yield(4) {
        print("yield after finish=terminated")
    } else { preconditionFailure("finished stream accepted a value") }
    return values
}

let newest = await probeBuffer(.bufferingNewest(2))
precondition(newest == [2, 3])
print("newest=\(newest)")
let oldest = await probeBuffer(.bufferingOldest(2))
precondition(oldest == [1, 2])
print("oldest=\(oldest)")
let zero = await probeBuffer(.bufferingNewest(0))
precondition(zero.isEmpty)
print("zero=\(zero)")

let breakSource = CallbackSource()
let subscription = subscribe(to: breakSource)
breakSource.emit(7)
for await value in subscription.stream {
    precondition(value == 7)
    break
}
precondition(breakSource.stops == 0)
print("after break: stops=\(breakSource.stops)")
subscription.stop()
subscription.stop()
precondition(breakSource.stops == 1)
print("after explicit stop: stops=\(breakSource.stops)")

let cancelSource = CallbackSource()
let cancelled = subscribe(to: cancelSource)
let consumer = Task {
    for await _ in cancelled.stream {}
}
consumer.cancel()
await consumer.value
precondition(cancelSource.stops == 1)
cancelled.stop()
precondition(cancelSource.stops == 1)
print("after cancellation: stops=\(cancelSource.stops)")
