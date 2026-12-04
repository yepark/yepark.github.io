import Combine
import Foundation

final class OneAtATime: Subscriber {
    typealias Input = Int
    typealias Failure = Never
    private var subscription: (any Subscription)?
    private(set) var values: [Int] = []

    func receive(subscription: any Subscription) {
        self.subscription = subscription
        subscription.request(.max(1))
    }
    func receive(_ input: Int) -> Subscribers.Demand {
        values.append(input)
        return .none
    }
    func receive(completion: Subscribers.Completion<Never>) {}
    func requestOne() { subscription?.request(.max(1)) }
    func cancel() { subscription?.cancel(); subscription = nil }
}

let subject = PassthroughSubject<Int, Never>()
let controlled = OneAtATime()
subject.subscribe(controlled)
subject.send(1)
subject.send(2)
controlled.requestOne()
subject.send(3)
precondition(controlled.values == [1, 3])
print("demand=\(controlled.values)")
controlled.cancel()
subject.send(4)
precondition(controlled.values == [1, 3])

enum RequestError: Error { case offline }
func request(_ id: Int) -> AnyPublisher<String, RequestError> {
    if id == 1 { return Fail(error: .offline).eraseToAnyPublisher() }
    return Just("ok:\(id)").setFailureType(to: RequestError.self).eraseToAnyPublisher()
}

let inputs = PassthroughSubject<Int, Never>()
var outsideValues: [String] = []
var insideValues: [String] = []
var outsideFinished = false
let outside = inputs
    .flatMap { request($0) }
    .catch { _ in Just("fallback") }
    .sink(receiveCompletion: { _ in outsideFinished = true },
          receiveValue: { outsideValues.append($0) })
let inside = inputs
    .flatMap { id in request(id).catch { _ in Just("fallback") } }
    .sink { insideValues.append($0) }
inputs.send(1)
inputs.send(2)
precondition(outsideValues == ["fallback"] && outsideFinished)
precondition(insideValues == ["fallback", "ok:2"])
print("outside catch=\(outsideValues), finished=\(outsideFinished)")
print("inside catch=\(insideValues)")
outside.cancel()
inside.cancel()

final class Draft: ObservableObject {
    @Published var query = "old"
}
let draft = Draft()
var snapshots: [String] = []
let published = draft.$query.dropFirst().sink { incoming in
    snapshots.append("incoming=\(incoming), stored=\(draft.query)")
}
draft.query = "new"
precondition(snapshots == ["incoming=new, stored=old"])
print(snapshots[0])
published.cancel()

var lifetimeValues: [Int] = []
var token: AnyCancellable? = subject.sink { lifetimeValues.append($0) }
subject.send(5)
withExtendedLifetime(token) {}
token = nil
subject.send(6)
precondition(lifetimeValues == [5])
print("after releasing token=\(lifetimeValues)")
