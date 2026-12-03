import XCTest
@testable import StateFlowCore

actor ControlledService: ProfileService {
    private var nextID = 0
    private var continuations: [Int: CheckedContinuation<Profile, any Error>] = [:]
    private var waiters: [(Int, CheckedContinuation<Void, Never>)] = []

    func fetchProfile() async throws -> Profile {
        let id = nextID
        nextID += 1
        return try await withCheckedThrowingContinuation { continuation in
            continuations[id] = continuation
            let ready = waiters.filter { nextID >= $0.0 }
            waiters.removeAll { nextID >= $0.0 }
            ready.forEach { $0.1.resume() }
        }
    }

    func waitForRequests(_ count: Int) async {
        if nextID >= count { return }
        await withCheckedContinuation { waiters.append((count, $0)) }
    }

    func succeed(_ id: Int, name: String, premium: Bool = false) {
        continuations.removeValue(forKey: id)!.resume(
            returning: Profile(name: name, isPremium: premium)
        )
    }

    func fail(_ id: Int) {
        continuations.removeValue(forKey: id)!.resume(throwing: Failure.offline)
    }

    enum Failure: Error { case offline }
}

@MainActor
final class ProfileModelTests: XCTestCase {
    func testLoadingThenSuccess() async {
        let service = ControlledService()
        let model = ProfileModel(service: service)
        XCTAssertEqual(model.state, .idle)
        let work = Task { await model.load() }
        await service.waitForRequests(1)
        XCTAssertEqual(model.state, .loading)
        await service.succeed(0, name: "yep", premium: true)
        await work.value
        XCTAssertEqual(model.state, .loaded(Profile(name: "yep", isPremium: true)))
        XCTAssertEqual(model.displayName, "★ yep")
        print("PROFILE success: idle -> loading -> loaded, display=★ yep")
    }

    func testFailureThenRetry() async {
        let service = ControlledService()
        let model = ProfileModel(service: service)
        let first = Task { await model.load() }
        await service.waitForRequests(1)
        await service.fail(0)
        await first.value
        XCTAssertEqual(model.state, .failed("프로필을 불러오지 못했습니다."))
        let retry = Task { await model.load() }
        await service.waitForRequests(2)
        await service.succeed(1, name: "recovered")
        await retry.value
        XCTAssertEqual(model.displayName, "recovered")
        print("PROFILE failure -> retry -> loaded")
    }

    func testCancelledTaskCannotPublishSuccess() async {
        let service = ControlledService()
        let model = ProfileModel(service: service)
        let work = Task { await model.load() }
        await service.waitForRequests(1)
        work.cancel()
        await service.succeed(0, name: "too late")
        await work.value
        XCTAssertEqual(model.state, .idle)
        XCTAssertNil(model.displayName)
        print("PROFILE cancelled: non-cooperative service result discarded")
    }

    func testOlderSuccessCannotOverwriteNewerSuccess() async {
        let service = ControlledService()
        let model = ProfileModel(service: service)
        let old = Task { await model.load() }
        await service.waitForRequests(1)
        let new = Task { await model.load() }
        await service.waitForRequests(2)
        await service.succeed(1, name: "new")
        await new.value
        await service.succeed(0, name: "old")
        await old.value
        XCTAssertEqual(model.displayName, "new")
        print("PROFILE out-of-order success: new kept")
    }

    func testOlderFailureCannotOverwriteNewerSuccess() async {
        let service = ControlledService()
        let model = ProfileModel(service: service)
        let old = Task { await model.load() }
        await service.waitForRequests(1)
        let new = Task { await model.load() }
        await service.waitForRequests(2)
        await service.succeed(1, name: "new")
        await new.value
        await service.fail(0)
        await old.value
        XCTAssertEqual(model.displayName, "new")
        print("PROFILE out-of-order failure: new kept")
    }
}
