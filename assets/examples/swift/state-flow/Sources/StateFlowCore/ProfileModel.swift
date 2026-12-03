import Observation

public struct Profile: Equatable, Sendable {
    public let name: String
    public let isPremium: Bool

    public init(name: String, isPremium: Bool) {
        self.name = name
        self.isPremium = isPremium
    }
}

public protocol ProfileService: Sendable {
    func fetchProfile() async throws -> Profile
}

public enum ProfileState: Equatable, Sendable {
    case idle
    case loading
    case loaded(Profile)
    case failed(String)
}

@MainActor
@Observable
public final class ProfileModel {
    public private(set) var state: ProfileState = .idle
    private let service: any ProfileService
    @ObservationIgnored private var revision = 0

    public init(service: any ProfileService) {
        self.service = service
    }

    public func load() async {
        revision += 1
        let request = revision
        state = .loading

        do {
            let profile = try await service.fetchProfile()
            try Task.checkCancellation()
            guard request == revision else { return }
            state = .loaded(profile)
        } catch {
            guard request == revision else { return }
            if Task.isCancelled || error is CancellationError {
                state = .idle
            } else {
                state = .failed("프로필을 불러오지 못했습니다.")
            }
        }
    }

    public var displayName: String? {
        guard case let .loaded(profile) = state else { return nil }
        return profile.isPremium ? "★ " + profile.name : profile.name
    }
}
