import SwiftUI
import StateFlowCore

enum DemoFailure: Error { case offline }

actor DemoProfileService: ProfileService {
    private var nextFails = false

    func failNext() {
        nextFails = true
    }

    func fetchProfile() async throws -> Profile {
        let fails = nextFails
        nextFails = false
        try await Task.sleep(for: .milliseconds(400))
        if fails { throw DemoFailure.offline }
        return Profile(name: "yep", isPremium: true)
    }
}

@MainActor
struct ProfileScreen: View {
    @State private var model: ProfileModel
    @State private var requestID = 0
    @State private var service: DemoProfileService

    init() {
        let service = DemoProfileService()
        _service = State(initialValue: service)
        _model = State(initialValue: ProfileModel(service: service))
    }

    var body: some View {
        NavigationStack {
            VStack(spacing: 20) {
                Text(status)
                    .accessibilityIdentifier("profileState")
                Button("Reload") { requestID += 1 }
                    .accessibilityIdentifier("reloadProfile")
                Button("Simulate failure") {
                    Task {
                        await service.failNext()
                        requestID += 1
                    }
                }
                .accessibilityIdentifier("failProfile")
            }
            .padding()
            .navigationTitle("Profile")
        }
        .task(id: requestID) {
            await model.load()
        }
    }

    private var status: String {
        switch model.state {
        case .idle: "Idle"
        case .loading: "Loading"
        case .loaded: model.displayName ?? ""
        case .failed(let message): message
        }
    }
}

#Preview("Profile") {
    ProfileScreen()
}
