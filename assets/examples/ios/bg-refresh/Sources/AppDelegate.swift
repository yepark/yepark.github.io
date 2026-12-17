import UIKit

final class AppDelegate: NSObject, UIApplicationDelegate {
    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]? = nil
    ) -> Bool {
        // 실행 순서가 끝나기 전에 모든 작업 식별자의 처리기를 등록해야 한다.
        RefreshScheduler.register()
        return true
    }
}
