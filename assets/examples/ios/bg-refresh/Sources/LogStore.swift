import Foundation
import Observation

/// 백그라운드 실행은 화면에 보이지 않으므로, 일어난 일을 UserDefaults에 남겨 다음에 앱을 열었을 때 본다.
@MainActor
@Observable
final class LogStore {
    static let shared = LogStore()
    static let limit = 50
    private static let key = "backgroundLog"

    private let defaults: UserDefaults
    private(set) var entries: [String]

    init(defaults: UserDefaults = .standard) {
        self.defaults = defaults
        self.entries = defaults.stringArray(forKey: Self.key) ?? []
    }

    func append(_ message: String, at date: Date = .now) {
        let stamp = date.formatted(date: .numeric, time: .standard)
        entries.insert("\(stamp)  \(message)", at: 0)
        if entries.count > Self.limit {
            entries.removeLast(entries.count - Self.limit)
        }
        defaults.set(entries, forKey: Self.key)
    }

    func clear() {
        entries = []
        defaults.removeObject(forKey: Self.key)
    }
}
