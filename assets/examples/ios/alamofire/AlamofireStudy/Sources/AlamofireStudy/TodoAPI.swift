import Alamofire
import Foundation

struct Todo: Codable, Sendable {
	let id: Int
	let title: String
	let done: Bool
}

struct TodoQuery: Encodable, Sendable {
	let done: Bool
	let q: String
}

struct CreateTodo: Encodable, Sendable {
	let title: String
}

struct Problem: Decodable, Sendable {
	let title: String?
	let detail: String?
	let errors: [String: String]?
}

enum APIError: Error {
	case http(status: Int, problem: Problem?, body: Data)
	case transport(URLError)
	case serialization(AFError)
	case request(AFError)
}

struct TodoAPI: Sendable {
	let baseURL: URL
	let session: Session

	func list(done: Bool = false, q: String = "") async throws -> [Todo] {
		let encoder = URLEncodedFormParameterEncoder(
			encoder: URLEncodedFormEncoder(boolEncoding: .literal),
			destination: .queryString
		)
		let request = session.request(
			baseURL.appendingPathComponent("api/todos"),
			method: .get,
			parameters: TodoQuery(done: done, q: q),
			encoder: encoder
		)
		return try await send(request, as: [Todo].self)
	}

	func create(title: String) async throws -> Todo {
		let request = session.request(
			baseURL.appendingPathComponent("api/todos"),
			method: .post,
			parameters: CreateTodo(title: title),
			encoder: JSONParameterEncoder.default
		)
		return try await send(request, as: Todo.self)
	}

	private func send<T: Decodable & Sendable>(
		_ request: DataRequest, as type: T.Type
	) async throws -> T {
		let response = await request
			.validate(statusCode: 200..<300)
			.serializingDecodable(type, automaticallyCancelling: true)
			.response

		try Task.checkCancellation()
		switch response.result {
		case .success(let value):
			return value
		case .failure(let error):
			if error.isExplicitlyCancelledError {
				throw CancellationError()
			}
			if case .sessionTaskFailed(let underlying) = error,
			   let urlError = underlying as? URLError {
				if urlError.code == .cancelled { throw CancellationError() }
				throw APIError.transport(urlError)
			}
			if let status = response.response?.statusCode,
			   !(200..<300).contains(status), error.isResponseValidationError {
				let body = response.data ?? Data()
				let problem = try? JSONDecoder().decode(Problem.self, from: body)
				throw APIError.http(status: status, problem: problem, body: body)
			}
			if error.isResponseSerializationError {
				throw APIError.serialization(error)
			}
			throw APIError.request(error)
		}
	}
}
