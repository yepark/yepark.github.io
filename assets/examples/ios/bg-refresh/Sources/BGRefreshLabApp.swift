import SwiftUI

@main
struct BGRefreshLabApp: App {
    @UIApplicationDelegateAdaptor(AppDelegate.self) private var appDelegate
    @Environment(\.scenePhase) private var scenePhase

    var body: some Scene {
        WindowGroup {
            ContentView()
        }
        .onChange(of: scenePhase) { _, phase in
            // 앱이 백그라운드로 갈 때 다음 새로 고침을 예약한다.
            if phase == .background {
                RefreshScheduler.schedule()
            }
        }
    }
}
