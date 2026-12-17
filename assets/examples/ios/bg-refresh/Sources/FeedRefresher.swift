import Foundation

enum RefreshOutcome: Equatable, Sendable {
    case finished
    case cancelled
    case failed(String)
}

/// 블로그 RSS 피드를 받아 글 개수를 센다. 백그라운드와 앱 안 버튼이 같은 코드를 쓴다.
@MainActor
final class FeedRefresher {
    typealias Fetch = @Sendable (URL) async throws -> Data

    static let shared = FeedRefresher()
    static let feedURL = URL(string: "https://yepark.github.io/feed.xml")!

    private let log: LogStore
    private let fetch: Fetch
    private(set) var lastItemCount: Int?

    init(log: LogStore = .shared, fetch: @escaping Fetch = { try await FeedRefresher.download($0) }) {
        self.log = log
        self.fetch = fetch
    }

    /// 만료 처리를 시험할 때 쓰는 추가 대기 시간(초).
    /// Xcode 스킴의 실행 인자에 `-extraDelay 25`를 넣으면 UserDefaults로 읽힌다.
    static var configuredExtraDelay: Double {
        UserDefaults.standard.double(forKey: "extraDelay")
    }

    func refresh(trigger: String, extraDelay: Double = FeedRefresher.configuredExtraDelay) async -> RefreshOutcome {
        log.append("\(trigger): 시작")
        do {
            let data = try await fetch(Self.feedURL)
            let text = String(decoding: data, as: UTF8.self)
            let count = text.components(separatedBy: "<item>").count - 1
            if extraDelay > 0 {
                log.append("\(trigger): \(Int(extraDelay))초 더 기다린다")
                try await Task.sleep(for: .seconds(extraDelay))
            }
            try Task.checkCancellation()
            lastItemCount = count
            log.append("\(trigger): 완료, 피드 글 \(count)개")
            return .finished
        } catch is CancellationError {
            log.append("\(trigger): 취소됨")
            return .cancelled
        } catch let error as URLError where error.code == .cancelled {
            log.append("\(trigger): 취소됨")
            return .cancelled
        } catch {
            log.append("\(trigger): 실패 \(error.localizedDescription)")
            return .failed(error.localizedDescription)
        }
    }

    nonisolated static func download(_ url: URL) async throws -> Data {
        let (data, response) = try await URLSession.shared.data(from: url)
        if let http = response as? HTTPURLResponse, !(200..<300).contains(http.statusCode) {
            throw URLError(.badServerResponse)
        }
        return data
    }
}
