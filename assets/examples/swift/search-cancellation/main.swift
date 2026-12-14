import Foundation

// 실제 서버 대신 쓰는 가짜 검색이다. "스"는 늦게, 나머지는 빨리 답한다.
// 취소돼도 멈추지 않고 끝까지 답하는 서버를 흉내 낸다.
actor FakeServer {
    private(set) var requests: [String] = []
    private let failing: String?

    init(failing: String? = nil) {
        self.failing = failing
    }

    func search(_ text: String) async throws -> [String] {
        requests.append(text)
        let delay = text == "스" ? 1.2 : 0.1
        await withCheckedContinuation { continuation in
            DispatchQueue.global().asyncAfter(deadline: .now() + delay) {
                continuation.resume()
            }
        }
        if text == failing {
            throw URLError(.networkConnectionLost)
        }
        return ["\(text) 결과"]
    }
}

@MainActor
protocol Searching: AnyObject {
    var results: [String] { get }
    func search(text: String)
}

// 이전 Task를 취소하기만 하고, 응답이 온 뒤에는 아무것도 확인하지 않는다.
@MainActor
final class CancelOnlyModel: Searching {
    private var searchTask: Task<Void, Never>?
    private let server: FakeServer
    private(set) var results: [String] = []

    init(server: FakeServer) {
        self.server = server
    }

    func search(text: String) {
        searchTask?.cancel()
        searchTask = Task {
            do {
                try await Task.sleep(for: .milliseconds(300))
                results = try await server.search(text)
            } catch is CancellationError {
            } catch {
                results = []
            }
        }
    }
}

// 본문의 SearchModel이다.
@MainActor
final class SearchModel: Searching {
    private var searchTask: Task<Void, Never>?
    private var latestRequestID = UUID()
    private let requestSearch: @Sendable (String) async throws -> [String]
    private(set) var results: [String] = []

    init(requestSearch: @escaping @Sendable (String) async throws -> [String]) {
        self.requestSearch = requestSearch
    }

    func search(text: String) {
        searchTask?.cancel()
        let requestID = UUID()
        latestRequestID = requestID

        searchTask = Task { [weak self, requestSearch] in
            do {
                try await Task.sleep(for: .milliseconds(300))
                let newResults = try await requestSearch(text)
                try Task.checkCancellation()
                guard let self, self.latestRequestID == requestID else {
                    return
                }
                self.results = newResults
            } catch is CancellationError {
            } catch {
                guard !Task.isCancelled,
                      let self, self.latestRequestID == requestID else {
                    return
                }
                self.results = []
            }
        }
    }
}

// 기다리는 동안의 취소를 try?로 무시한다.
@MainActor
final class IgnoredSleepModel {
    private var searchTask: Task<Void, Never>?
    private let server: FakeServer

    init(server: FakeServer) {
        self.server = server
    }

    func search(text: String) {
        searchTask?.cancel()
        searchTask = Task {
            try? await Task.sleep(for: .milliseconds(300))
            _ = try? await server.search(text)
        }
    }
}

// "스"의 요청이 나간 뒤에 "스위프트"를 검색한다.
@MainActor
func typeLate(_ model: some Searching) async throws {
    model.search(text: "스")
    try await Task.sleep(for: .milliseconds(500))
    model.search(text: "스위프트")
    try await Task.sleep(for: .milliseconds(700))
    print("  B가 끝난 뒤: \(model.results)")
    try await Task.sleep(for: .milliseconds(800))
    print("  A까지 끝난 뒤: \(model.results)")
}

func sumOfSquares(checksCancellation: Bool) async throws -> Int {
    var total = 0
    for index in 0..<400_000_000 {
        if checksCancellation, index.isMultiple(of: 1_000_000) {
            try Task.checkCancellation()
        }
        total &+= index &* index
    }
    return total
}

func seconds(_ duration: Duration) -> String {
    let parts = duration.components
    return String(format: "%.2f초", Double(parts.seconds) + Double(parts.attoseconds) / 1e18)
}

print("[1] 취소만 함, A가 늦게 성공")
try await typeLate(CancelOnlyModel(server: FakeServer()))
print("[2] 취소만 함, A가 늦게 실패")
try await typeLate(CancelOnlyModel(server: FakeServer(failing: "스")))
print("[3] SearchModel, A가 늦게 성공")
let success = FakeServer()
try await typeLate(SearchModel { try await success.search($0) })
print("[4] SearchModel, A가 늦게 실패")
let failure = FakeServer(failing: "스")
try await typeLate(SearchModel { try await failure.search($0) })

print("[5] 0.1초 간격으로 네 번 입력")
let typed = ["스", "스위", "스위프", "스위프트"]
let debounced = FakeServer()
let debouncedModel = SearchModel { try await debounced.search($0) }
for text in typed {
    debouncedModel.search(text: text)
    try await Task.sleep(for: .milliseconds(100))
}
try await Task.sleep(for: .seconds(1))
print("  try로 기다림: \(await debounced.requests)")
let ignored = FakeServer()
let ignoredModel = IgnoredSleepModel(server: ignored)
for text in typed {
    ignoredModel.search(text: text)
    try await Task.sleep(for: .milliseconds(100))
}
try await Task.sleep(for: .seconds(1))
print("  try?로 기다림: \(await ignored.requests)")

print("[6] 긴 계산을 0.05초 뒤에 취소")
let clock = ContinuousClock()
for checks in [false, true] {
    let task = Task.detached { try await sumOfSquares(checksCancellation: checks) }
    let start = clock.now
    try await Task.sleep(for: .milliseconds(50))
    task.cancel()
    let result = await task.result
    let ending = (try? result.get()) == nil ? "취소됨" : "끝까지 계산함"
    print("  확인 \(checks ? "있음" : "없음"): \(ending), \(seconds(clock.now - start))")
}
