import SwiftUI

@main
@MainActor
struct StateFlowDemoApp: App {
    var body: some Scene {
        WindowGroup {
            TabView {
                ProfileScreen()
                    .tabItem { Label("Profile", systemImage: "person") }
                BridgeScreen()
                    .tabItem { Label("Bridge", systemImage: "text.cursor") }
            }
        }
    }
}
