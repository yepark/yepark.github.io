import Alamofire
import Foundation

@main
struct Study {
	static func main() async throws {
		guard CommandLine.arguments.count == 2,
		      let baseURL = URL(string: CommandLine.arguments[1]) else {
			fatalError("run with python3 run.py")
		}
		let configuration = URLSessionConfiguration.ephemeral
		configuration.timeoutIntervalForRequest = 5
		configuration.timeoutIntervalForResource = 15
		let session = Session(configuration: configuration)
		let api = TodoAPI(baseURL: baseURL, session: session)

		let todos = try await api.list(done: false, q: "장보기 & 우유")
		precondition(todos.count == 1 && todos[0].title == "장보기 & 우유")
		print("GET query: done=false, q=장보기 & 우유 -> 1 todo")

		let created = try await api.create(title: "Alamofire 공부")
		precondition(created.id == 2 && created.title == "Alamofire 공부")
		print("POST JSON: id=2, title=Alamofire 공부")

		do {
			_ = try await api.create(title: "")
			fatalError("expected HTTP error")
		} catch APIError.http(let status, let problem, _) {
			precondition(status == 400 && problem?.errors?["title"] == "제목을 입력하세요")
			print("HTTP 400: \(problem!.detail!) / title=\(problem!.errors!["title"]!)")
		}

		let htmlAPI = TodoAPI(baseURL: baseURL.appendingPathComponent("html"), session: session)
		do {
			_ = try await htmlAPI.list()
			fatalError("expected HTTP error")
		} catch APIError.http(let status, let problem, let body) {
			precondition(status == 502 && problem == nil && !body.isEmpty)
			print("HTTP 502: non-JSON body preserved")
		}

		let malformedAPI = TodoAPI(baseURL: baseURL.appendingPathComponent("malformed"), session: session)
		do {
			_ = try await malformedAPI.list()
			fatalError("expected serialization error")
		} catch APIError.serialization {
			print("HTTP 200 malformed JSON: serialization")
		}

		let droppedAPI = TodoAPI(baseURL: baseURL.appendingPathComponent("drop"), session: session)
		do {
			_ = try await droppedAPI.list()
			fatalError("expected transport error")
		} catch APIError.transport {
			print("Connection closed without response: transport")
		}

		let slowAPI = TodoAPI(baseURL: baseURL.appendingPathComponent("slow"), session: session)
		let started = DispatchTime.now().uptimeNanoseconds
		let pending = Task { try await slowAPI.list() }
		try await Task.sleep(nanoseconds: 150_000_000)
		pending.cancel()
		do {
			_ = try await pending.value
			fatalError("expected cancellation")
		} catch is CancellationError {
			let elapsed = DispatchTime.now().uptimeNanoseconds - started
			precondition(elapsed < 1_500_000_000, "request waited for slow response")
			print("Task.cancel(): CancellationError")
		}

		let retry = RetryPolicy(
			retryLimit: 2,
			exponentialBackoffBase: 2,
			exponentialBackoffScale: 0.1,
			retryableHTTPMethods: [.get],
			retryableHTTPStatusCodes: [503],
			retryableURLErrorCodes: [.timedOut]
		)
		let retrySession = Session(configuration: configuration, interceptor: retry)
		let retryAPI = TodoAPI(baseURL: baseURL.appendingPathComponent("flaky"), session: retrySession)
		let retried = try await retryAPI.list()
		precondition(retried.first?.id == 3)
		print("GET 503 -> 503 -> 200: 3 attempts")

		do {
			_ = try await retryAPI.create(title: "재시도 금지")
			fatalError("expected HTTP 503")
		} catch APIError.http(let status, _, _) {
			precondition(status == 503)
		}
		print("POST 503: 1 attempt, no automatic retry")
		print("All checks passed")
	}
}
