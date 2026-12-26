---
title: "Alamofire로 GET·POST 요청과 오류 처리하기"
description: "Alamofire 5.12.2를 Swift Package Manager로 설치하고 Session 주입, Codable GET 쿼리와 POST JSON, HTTP 오류 본문 디코딩, async 취소, 안전한 재시도를 구현합니다. 직접 실행한 SwiftPM 예제와 로컬 테스트 서버를 제공합니다."
parent: iOS
study_group: storage-network
nav_order: 7
permalink: /ios/urlsession/
redirect_from:
  - /ios/alamofire/
date: 2026-11-27
first_written: 2026-11-27
last_modified_at: 2026-12-02
last_modified_date: 2026-12-02
seo:
  type: BlogPosting
tags: [iOS, Swift, Alamofire, Networking, Codable, async-await]
---

# Alamofire로 GET·POST 요청과 오류 처리하기
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/afb89c72-6a89-4bac-9088-1c038c363783/artifact/24218fc3-8fe2-4ef8-ac8f-b3fe2ac0b2ed" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 23분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

할 일 목록을 가져오고, 새 할 일을 서버에 저장해 보자. Alamofire는 요청의 쿼리와 JSON 본문을 만들고, 응답을 Swift 타입으로 바꾸는 HTTP 네트워킹 라이브러리다. 아래 두 호출이 이 글에서 만들 결과다.

```swift
let todos = try await api.list(done: false, q: "장보기 & 우유")
let created = try await api.create(title: "Alamofire 공부")
```

첫 호출은 `GET /api/todos`의 쿼리에 `done=false`와 검색어를 넣는다. 두 번째 호출은 `POST /api/todos`의 본문에 `{"title":"Alamofire 공부"}`를 JSON으로 보낸다. 응답은 각각 `[Todo]`와 `Todo`로 받는다.

Alamofire는 Foundation의 URLSession 위에서 동작한다. URLSession도 현재 사용할 수 있는 기본 도구다. 이 글에서는 인코딩, 응답 검증, 오류 처리, 재시도를 Alamofire API로 모아 구현한다. [Alamofire 공식 사용 안내](https://github.com/Alamofire/Alamofire/blob/5.12.2/Documentation/Usage.md#introduction)

## 설치하고 예제를 먼저 실행하기

이 글의 코드는 **Alamofire 5.12.2, Swift 6.4.2, macOS 27.2.1**에서 2026년 12월 2일 실행했다. Alamofire 5.12.2의 패키지는 Swift 도구 6.4를 요구하며, iOS 최소 버전은 15다. Swift 도구 버전과 앱의 최소 iOS 버전은 서로 다른 조건이다. [5.12.2의 Package.swift](https://github.com/Alamofire/Alamofire/blob/5.12.2/Package.swift)

Xcode 앱에서는 **File → Add Package Dependencies**에서 `https://github.com/Alamofire/Alamofire.git`을 넣는다. 의존성 규칙을 **Exact Version**, 버전을 **5.12.2**로 지정하고 앱 타깃에 `Alamofire` 제품을 추가한다. 사용 파일에는 `import Alamofire`를 쓴다. [공식 Swift Package Manager 설치 안내](https://github.com/Alamofire/Alamofire/tree/5.12.2#swift-package-manager)

아래는 실제 실행한 Swift 패키지의 전체 설정이다.

```swift
// swift-tools-version: 6.4
import PackageDescription

let package = Package(
	name: "AlamofireStudy",
	platforms: [.macOS(.v12), .iOS(.v15)],
	dependencies: [
		.package(url: "https://github.com/Alamofire/Alamofire.git", exact: "5.12.2")
	],
	targets: [
		.executableTarget(
			name: "AlamofireStudy",
			dependencies: [.product(name: "Alamofire", package: "Alamofire")]
		)
	]
)
```

[전체 실행 예제 내려받기]({{ '/assets/examples/ios/alamofire/alamofire-study.zip' | relative_url }})

압축을 풀고 `run.py`가 있는 폴더에서 실행한다. Swift 6.4 이상과 Python 3가 필요하다. 첫 실행에는 Alamofire를 내려받을 인터넷 연결이 필요하다.

```bash
python3 run.py
```

`run.py`는 임의의 빈 로컬 포트에서 HTTP 서버를 열고 Swift 클라이언트를 실행한다. 실행이 끝나면 서버를 닫는다. 별도의 Spring 서버나 API 키는 필요 없다. Swift 코드는 `AlamofireStudy/Sources/AlamofireStudy/`에 있다.

{: .note }
실행 결과는 macOS 명령행 프로그램에서 확인했다. iOS 앱 화면, 실제 기기, 배포 서버에 연결한 결과는 아니다. 앱에 옮길 때는 `TodoAPI.swift`를 사용하고, 테스트 실행용 `Study.swift`와 Python 서버는 앱에 넣지 않는다.

## 서버의 JSON과 Swift 타입 맞추기

목록 응답은 다음 모양이다.

```json
[{"id":1,"title":"장보기 & 우유","done":false}]
```

성공 응답, GET 쿼리, POST 본문을 각각 타입으로 만든다.

```swift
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
```

`Codable`은 `Encodable`과 `Decodable`을 합친 이름이다. `Encodable`은 Swift 값을 전송할 데이터로 바꿀 때, `Decodable`은 받은 데이터를 Swift 값으로 읽을 때 쓴다. `Sendable`은 Swift 동시성에서 전달할 수 있는 타입임을 나타낸다. Alamofire의 비동기 디코딩도 응답 타입에 `Decodable & Sendable`을 요구한다. [5.12.2의 비동기 응답 API](https://github.com/Alamofire/Alamofire/blob/5.12.2/Source/Features/Concurrency.swift)

이 모델은 `id`, `title`, `done`만 사용한다. 서버가 `createdAt` 같은 필드를 더 보내도 이 타입의 디코딩에는 필요하지 않다. 날짜를 모델에 추가한다면 서버의 날짜 형식에 맞는 `JSONDecoder.dateDecodingStrategy`도 지정해야 한다. [Codable의 기본 사용법]({{ '/ios/nscoding-codable/' | relative_url }})

## Session을 만들어 클라이언트에 넣기

`Session`은 Alamofire의 요청 관리 객체다. `AF.request(...)`의 `AF`는 기본 `Session`을 가리킨다. 여러 요청에 공통 설정을 쓰려면 직접 만든 세션을 보관하고 API 클라이언트에 전달할 수 있다. [공식 Session 설명](https://github.com/Alamofire/Alamofire/blob/5.12.2/Documentation/AdvancedUsage.md#session)

```swift
let configuration = URLSessionConfiguration.ephemeral
configuration.timeoutIntervalForRequest = 5
configuration.timeoutIntervalForResource = 15
let session = Session(configuration: configuration)
let api = TodoAPI(baseURL: baseURL, session: session)
```

`ephemeral`은 디스크에 캐시나 쿠키를 저장하지 않는 구성이다. 예제 실행마다 남은 데이터가 끼어들지 않도록 선택했다. 요청 타임아웃은 5초, 리소스 타임아웃은 15초로 설정했다. 전자는 추가 데이터가 오기를 기다리는 시간이고, 후자는 전송 전체에 허용하는 시간이다. [Apple의 URLSessionConfiguration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration)

세션을 매번 새로 만들지 않고 `TodoAPI`의 프로퍼티로 유지한다. 이처럼 외부에서 세션을 받으면 앱에서는 실제 세션을, 테스트에서는 별도 설정의 세션을 전달할 수 있다.

```swift
struct TodoAPI: Sendable {
	let baseURL: URL
	let session: Session
	// 아래 list, create, send 메서드를 이 타입 안에 넣는다.
}
```

{: .warning }
`Session(configuration: ...)`은 구성 객체를 바탕으로 URLSession을 만든다. 세션을 만든 뒤 원래 `configuration`을 수정해서 기존 세션의 동작을 바꾸려 하지 않는다. [Alamofire의 Session 생성자](https://alamofire.github.io/Alamofire/Classes/Session.html)

## GET 쿼리와 POST JSON 보내기

`TodoAPI` 안에 다음 두 메서드를 넣는다. 두 메서드는 아래에서 만들 `send`를 통해 응답을 받는다.

```swift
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
```

인코더는 Swift 값을 HTTP 요청의 어느 부분에 어떤 형식으로 넣을지 결정한다.

| 요청 | 매개변수 타입 | 인코더 | 실제로 보내는 곳 |
| --- | --- | --- | --- |
| 목록 GET | `TodoQuery` | `URLEncodedFormParameterEncoder` | URL 쿼리 |
| 생성 POST | `CreateTodo` | `JSONParameterEncoder` | JSON 본문 |
{: .compare}

쿼리의 `&`는 매개변수를 나누는 기호다. 검색어에 들어 있는 `&`까지 문자열로 이어 붙이면 서버가 다른 매개변수로 해석할 수 있다. 인코더에 검색어 원문을 넘기면 필요한 이스케이프를 처리한다. 이미 퍼센트 인코딩한 문자열을 다시 넘기지 않는다.

`boolEncoding: .literal`은 `false`를 문자열 `false`로 보낸다는 뜻이다. 기본 숫자 방식인 `0`과 구분해서 API의 계약을 명시했다. Python 서버는 `done=false`와 원래 검색어를 받았는지 검사한다. [URLEncodedFormEncoder의 설정](https://github.com/Alamofire/Alamofire/blob/5.12.2/Source/Features/URLEncodedFormEncoder.swift)

POST는 `JSONParameterEncoder.default`를 지정한다. 요청에 `Content-Type`이 아직 없으면 인코더가 `application/json`도 설정한다. `Encodable` 값을 받는 `encoder:` API를 사용했으므로 예전 딕셔너리 기반 `encoding:` 예제와 섞지 않는다. [공식 요청 인코더 사용법](https://github.com/Alamofire/Alamofire/blob/5.12.2/Documentation/Usage.md#request-parameters-and-parameter-encoders)

실제 출력은 다음과 같다. POST 서버는 요청의 `Content-Type`이 JSON인지도 검사한다.

```text
GET query: done=false, q=장보기 & 우유 -> 1 todo
POST JSON: id=2, title=Alamofire 공부
```

## HTTP 오류 본문을 잃지 않고 처리하기

네트워크 요청은 서버에서 400을 받는 것과, 서버에 연결하지 못하는 것이 다르다. 200을 받았어도 JSON이 깨져 있으면 `Todo`를 만들 수 없다. 호출하는 화면이 이 차이를 알 수 있도록 오류 타입을 나눈다.

```swift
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
```

테스트 서버는 빈 제목을 받으면 HTTP 400과 다음 JSON을 보낸다. 성공 모델인 `Todo`와 모양이 다르다.

```json
{
  "title": "입력 오류",
  "detail": "요청 값을 확인하세요",
  "errors": {"title": "제목을 입력하세요"}
}
```

`Problem`은 이 응답에서 사용할 필드만 읽는 모델이다. 실제 서버가 `errors`를 배열로 보내면 그 서버 형식에 맞게 타입을 바꿔야 한다. 여기서는 필드 이름과 메시지의 딕셔너리다. [Spring의 입력 검증과 오류 응답]({{ '/spring/rest-api/' | relative_url }})

아래 `send`도 `TodoAPI` 안에 넣는다.

```swift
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
```

처리 순서에는 이유가 있다.

1. `.validate(statusCode: 200..<300)`으로 2xx만 성공으로 인정한다. HTTP 오류 상태를 검사하는 코드를 빼면, 상태가 실패여도 본문을 성공 모델로 디코딩하려 한다.
2. `.serializingDecodable(...)`로 응답을 읽는다. `.response`를 기다리면 결과 값 외에도 HTTP 상태와 원본 `Data`를 얻는다. `.value`만 기다리면 이 메서드 안에서 실패 본문을 따로 처리하기 어렵다.
3. 취소를 먼저 확인한다. 취소는 화면에 네트워크 오류 메시지로 보여 줄 상황과 구분한다.
4. URLSession 전송 실패를 `transport`로 바꾼다. 응답 상태 코드 검증 실패는 원본 본문으로 `Problem`을 읽어서 `http`에 담는다.
5. 성공 상태의 본문을 타입으로 읽지 못하면 `serialization`이다. 요청 생성이나 인코딩 같은 나머지 Alamofire 오류는 `request`로 보존한다.

`send`가 결과를 나누는 분기만 모으면 이렇다.

1. **응답 받기** `.validate(statusCode: 200..<300)`과 `.serializingDecodable(...)`의 `.response`를 기다린다
2. **Task가 취소됐나?**
   - 예: `CancellationError`를 던진다
   - 아니오: 다음 단계로
3. **디코딩에 성공했나?**
   - 성공: 값을 돌려준다
   - 실패: 다음 단계에서 오류를 나눈다
4. **어떤 실패인가?**
   - 명시적 취소나 `URLError.cancelled`: `CancellationError`
   - URLSession 전송 실패: `APIError.transport`
   - 2xx가 아닌 상태의 검증 실패: 원본 본문으로 `Problem`을 읽어 `APIError.http`
   - 성공 상태의 본문을 읽지 못함: `APIError.serialization`
   - 나머지 Alamofire 오류: `APIError.request`
5. **화면** 호출하는 화면이 오류 종류에 따라 처리를 고른다
{: .logic-flow data-title="send가 응답과 오류를 나누는 흐름"}

매개변수 없는 `.validate()`는 2xx 상태와 요청 `Accept`에 따른 응답 Content-Type을 함께 검사한다. 이 예제는 허용할 상태 범위를 드러내기 위해 상태 검사만 지정했다. 성공 본문이 HTML이면 JSON 디코딩 단계에서 실패한다. [5.12.2 응답 검증 구현](https://github.com/Alamofire/Alamofire/blob/5.12.2/Source/Features/Validation.swift)

{: .tip }
`try?`는 오류 응답 본문을 `Problem`으로 읽는 한곳에만 썼다. 서버 대신 프록시가 HTML을 보내도 HTTP 상태와 원본 본문을 남기기 위해서다. 성공 응답 디코딩 오류를 `try?`로 숨기고 빈 목록으로 바꾸면, 통신 실패와 "할 일이 없음"을 구분할 수 없다.

테스트는 JSON 오류, HTML 오류, 깨진 성공 JSON, 응답 없이 끊긴 연결을 각각 실행한다.

```text
HTTP 400: 요청 값을 확인하세요 / title=제목을 입력하세요
HTTP 502: non-JSON body preserved
HTTP 200 malformed JSON: serialization
Connection closed without response: transport
```

| 클라이언트 오류 | 확인할 내용 | 화면에서 할 수 있는 처리 |
| --- | --- | --- |
| `http(400, ...)` | `problem.errors`의 필드별 메시지 | 입력창 아래 메시지 표시 |
| `http(401, ...)` | 로그인 상태와 서버 인증 계약 | 로그인 안내 |
| `http(5xx, ...)` | 서버 상태와 요청의 재시도 조건 | 재시도 버튼 표시 |
| `transport` | `URLError.code` | 연결 또는 타임아웃 안내 |
| `serialization` | 실제 JSON과 모델의 필드·타입 | 일반 오류 표시와 개발 로그 |
| `request` | URL·인코더·Alamofire 내부 오류 | 요청 구성 확인 |
| `CancellationError` | 사용자가 화면을 떠났는지 | 오류 알림 생략 |
{: .compare}

원본 본문을 오류에 보존하는 것과 로그에 그대로 출력하는 것은 다르다. 인증 토큰과 개인정보를 로그에 남기지 않도록 필요한 필드만 기록한다.

## Task를 취소하면 실제 요청도 취소하기

`async`는 작업을 기다리는 방식이지 취소 처리 자체가 아니다. 이 글은 `automaticallyCancelling: true`를 명시해 바깥 Task의 취소를 Alamofire 요청에 전달한다. 5.12.2의 해당 메서드 기본값도 `true`다. 취소 후에는 `Task.checkCancellation()`로 호출자에게 `CancellationError`를 전달한다. [5.12.2의 취소 처리와 기본값](https://github.com/Alamofire/Alamofire/blob/5.12.2/Source/Features/Concurrency.swift)

테스트 서버는 `/slow/api/todos`에서 응답을 2초 늦춘다. 클라이언트는 작업을 시작하고 150밀리초 뒤 취소한다.

```swift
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
```

```text
Task.cancel(): CancellationError
```

서버에 느린 요청이 실제 도착했는지도 검사한다. 이 결과가 서버의 작업까지 취소되었다는 뜻은 아니다. 클라이언트 연결을 취소해도 서버가 이미 시작한 저장 작업은 끝날 수 있다. [Task 취소를 전달하는 방법]({{ '/swift/concurrency/task-cancellation/' | relative_url }})

## GET에만 제한해서 재시도하기

재시도는 요청을 다시 보내는 일이다. 서버가 할 일을 저장했지만 응답이 유실되었다면, POST를 다시 보내서 할 일이 두 개 생길 수 있다.

이 예제의 `RetryPolicy`는 **GET의 503 응답과 타임아웃만, 최대 두 번** 다시 시도하도록 제한한다. 최초 요청까지 합치면 최대 세 번이다.

```swift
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
```

`interceptor:`로 세션에 재시도 정책을 연결한다. `send`의 상태 검증에서 503을 실패로 만들었기 때문에 정책이 해당 요청의 재시도를 결정할 수 있다. 위 설정의 대기 시간은 0.1초, 0.2초로 늘어난다. 실제 앱에서는 서버의 제한과 요청 목적에 맞게 횟수와 간격을 정한다. [5.12.2 RetryPolicy 구현](https://github.com/Alamofire/Alamofire/blob/5.12.2/Source/Features/RetryPolicy.swift)

1. **요청 실패** `send`의 상태 검증이 503을 실패로 만든다
2. **GET 요청인가?**
   - 아니오: POST는 자동으로 다시 보내지 않는다
   - 예: 다음 단계로
3. **503 응답이나 타임아웃인가?**
   - 아니오: 400, 401, 모델 불일치는 다시 시도하지 않는다
   - 예: 다음 단계로
4. **최대 두 번의 재시도가 남았나?**
   - 예: 0.1초, 0.2초로 늘어나는 간격을 두고 다시 보낸다
   - 아니오: 실패를 호출자에게 돌려준다
5. **결과** 예제 서버에서 GET은 503 → 503 → 200으로 세 번, POST는 한 번 시도했다
{: .logic-flow data-title="RetryPolicy가 재시도를 정하는 흐름"}

서버가 GET에 처음 두 번은 503, 세 번째는 200을 주도록 만들었다. 같은 세션의 POST에는 계속 503을 준다. 서버가 받은 요청 수도 확인했다.

```text
GET 503 -> 503 -> 200: 3 attempts
POST 503: 1 attempt, no automatic retry
```

{: .warning }
`retryableHTTPMethods`에 POST를 추가하는 것만으로 저장 요청이 안전해지지 않는다. 서버가 같은 멱등 키를 가진 요청을 한 번만 처리하도록 구현해야 한다. 키를 지원한다면 재시도에서도 처음 요청과 같은 키를 보내야 한다. 헤더 이름과 키 보관 기간은 서버 계약을 따른다. [HTTP의 멱등성과 재시도](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2)

400 입력 오류, 401 인증 오류, 모델 불일치를 이 정책으로 다시 시도하지 않는다. 429의 `Retry-After`를 따르는 정책도 이 예제에는 구현하지 않았다. 무조건 모든 실패를 재시도하는 루프로 바꾸지 않는다.

## 앱으로 옮길 때 확인할 것

예제의 HTTP 주소는 로컬 테스트 서버를 위한 것이다. 앱의 실제 API 주소에는 HTTPS를 사용한다. iOS의 ATS와 로컬 네트워크 권한은 macOS 명령행 실행 결과로 검증되지 않는다. 개발 서버 연결이 막혔다는 이유로 앱 전체의 ATS를 끄지 말고, 연결 주소와 필요한 예외를 확인한다. [Apple의 ATS 설정](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity)

인증이 필요한 API는 서버가 요구하는 Authorization 헤더를 요청에 추가한다. 토큰 갱신을 붙일 때는 여러 401 응답이 동시에 왔을 때의 갱신 중복과 재시도 횟수도 정해야 한다. 이 글의 `RetryPolicy`는 인증 갱신을 수행하지 않는다. [Alamofire의 인증 처리](https://github.com/Alamofire/Alamofire/blob/5.12.2/Documentation/AdvancedUsage.md#authenticationinterceptor)

204처럼 본문이 없는 응답을 `Todo`로 읽지 않는다. 현재 `create`는 서버가 201과 Todo JSON을 보낸다는 계약이다. 서버가 빈 응답을 반환한다면 해당 메서드의 반환 타입과 serializer를 그 계약에 맞게 바꾼다. [공식 응답 처리 API](https://alamofire.github.io/Alamofire/Classes/DataRequest.html)

## 정리

GET은 쿼리 인코더로, POST는 JSON 인코더로 보낸다. 응답 상태를 검증한 뒤 성공 JSON과 실패 JSON을 다른 모델로 읽는다. HTTP 오류의 본문을 보존하면 서버의 필드별 입력 메시지를 화면에 전달할 수 있다.

세션은 클라이언트에 넣어 유지한다. 취소를 요청에 전달하고, 자동 재시도는 안전하다고 정한 요청과 실패 조건에만 허용한다. 내려받은 예제에서 모든 검사가 통과하면 마지막에 다음 두 줄이 나온다.

```text
All checks passed
Fixture verified: GET attempts=3, POST attempts=1, slow request received
```

다음으로는 [TLS 피닝]({{ '/pki/ssl-pinning/' | relative_url }})에서 서버 인증서를 검증하는 방법을 이어서 살펴볼 수 있다.

## 참고

- [Alamofire 5.12.2 릴리스](https://github.com/Alamofire/Alamofire/releases/tag/5.12.2)
- [Alamofire 5.12.2 사용 안내](https://github.com/Alamofire/Alamofire/blob/5.12.2/Documentation/Usage.md)
- [Alamofire 5.12.2 고급 사용 안내](https://github.com/Alamofire/Alamofire/blob/5.12.2/Documentation/AdvancedUsage.md)
- [Alamofire API 문서](https://alamofire.github.io/Alamofire/)
- [Apple: URLSession](https://developer.apple.com/documentation/foundation/urlsession)
- [예제 API 소스]({{ '/assets/examples/ios/alamofire/AlamofireStudy/Sources/AlamofireStudy/TodoAPI.swift' | relative_url }})
- [실행기와 로컬 서버]({{ '/assets/examples/ios/alamofire/run.py' | relative_url }})
