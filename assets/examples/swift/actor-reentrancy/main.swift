import Foundation

// 실제 서버 대신, 0.2초 뒤에 응답하고 호출 횟수를 세는 가짜 서버다.
actor FakeServer {
    private(set) var calls = 0
    private var failuresLeft: Int

    init(failures: Int = 0) {
        failuresLeft = failures
    }

    func download(_ url: String, for name: String) async throws -> String {
        calls += 1
        print("  서버: \(calls)번째 호출 (\(name))")
        try await Task.sleep(for: .milliseconds(200))
        if failuresLeft > 0 {
            failuresLeft -= 1
            throw URLError(.timedOut)
        }
        return "\(url)의 데이터"
    }
}

protocol Cache: Actor {
    func image(for url: String, name: String) async throws -> String
}

// 끝난 데이터만 저장한다.
actor ResultCache: Cache {
    private let server: FakeServer
    private var images: [String: String] = [:]

    init(server: FakeServer) {
        self.server = server
    }

    func image(for url: String, name: String) async throws -> String {
        if let cached = images[url] {
            return cached
        }
        let downloaded = try await server.download(url, for: name)
        if let cached = images[url] {
            return cached
        }
        images[url] = downloaded
        return downloaded
    }
}

// 진행 중인 Task도 저장한다.
actor SharedTaskCache: Cache {
    private let server: FakeServer
    private var images: [String: String] = [:]
    private var running: [String: Task<String, Error>] = [:]

    init(server: FakeServer) {
        self.server = server
    }

    func image(for url: String, name: String) async throws -> String {
        if let cached = images[url] {
            return cached
        }
        if let task = running[url] {
            return try await task.value
        }

        let task = Task { try await server.download(url, for: name) }
        running[url] = task
        defer { running[url] = nil }

        let downloaded = try await task.value
        images[url] = downloaded
        return downloaded
    }
}

func report(_ name: String, _ cache: any Cache) async {
    do {
        _ = try await cache.image(for: "cat.png", name: name)
        print("  \(name): 받음")
    } catch is CancellationError {
        print("  \(name): 취소됨")
    } catch {
        print("  \(name): 실패")
    }
}

func requestTwice(_ cache: any Cache) async {
    async let a: Void = report("A", cache)
    async let b: Void = report("B", cache)
    _ = await (a, b)
}

print("[1] 끝난 데이터만 저장")
let server1 = FakeServer()
await requestTwice(ResultCache(server: server1))
print("  호출 횟수: \(await server1.calls)")

print("[2] 진행 중인 Task도 저장")
let server2 = FakeServer()
let shared = SharedTaskCache(server: server2)
await requestTwice(shared)
await report("C", shared)
print("  호출 횟수: \(await server2.calls)")

print("[3] 첫 요청이 실패한 뒤 다시 요청")
let server3 = FakeServer(failures: 1)
let retry = SharedTaskCache(server: server3)
await requestTwice(retry)
await report("C", retry)
print("  호출 횟수: \(await server3.calls)")

print("[4] A를 취소")
let server4 = FakeServer()
let cancelled = SharedTaskCache(server: server4)
let a = Task { await report("A", cancelled) }
try await Task.sleep(for: .milliseconds(50))
let b = Task { await report("B", cancelled) }
try await Task.sleep(for: .milliseconds(50))
a.cancel()
await a.value
await b.value
print("  호출 횟수: \(await server4.calls)")

print("[5] A를 취소, 끝난 데이터만 저장")
let server5 = FakeServer()
let plain = ResultCache(server: server5)
let c = Task { await report("A", plain) }
try await Task.sleep(for: .milliseconds(50))
c.cancel()
await c.value
