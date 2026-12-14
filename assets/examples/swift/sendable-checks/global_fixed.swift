@MainActor
final class Counter {
    static let shared = Counter()
    static var launchCount = 0
    var value = 0
}
