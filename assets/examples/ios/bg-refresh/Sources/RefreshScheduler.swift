import BackgroundTasks
import Foundation

@MainActor
enum RefreshScheduler {
    /// Info.plist의 BGTaskSchedulerPermittedIdentifiers에 있는 값과 같다.
    static var identifier: String {
        (Bundle.main.bundleIdentifier ?? "BGRefreshLab") + ".refresh"
    }

    /// 앱 실행 중 한 번만 부른다. 같은 식별자를 두 번 등록하면 시스템이 앱을 종료한다.
    static func register() {
        let registered = BGTaskScheduler.shared.register(
            forTaskWithIdentifier: identifier,
            using: .main
        ) { task in
            handle(task)
        }
        LogStore.shared.append(
            registered
                ? "등록: \(identifier)"
                : "등록 실패: Info.plist의 BGTaskSchedulerPermittedIdentifiers를 확인"
        )
    }

    /// 다음 새로 고침을 요청한다. 같은 식별자의 대기 요청이 있으면 새 요청으로 바뀐다.
    @discardableResult
    static func schedule(after interval: TimeInterval = 15 * 60) -> Bool {
        let request = BGAppRefreshTaskRequest(identifier: identifier)
        request.earliestBeginDate = Date(timeIntervalSinceNow: interval)
        do {
            try BGTaskScheduler.shared.submit(request)
            LogStore.shared.append("예약: \(Int(interval / 60))분 뒤부터 실행 가능")
            return true
        } catch {
            LogStore.shared.append("예약 실패: \(describe(error))")
            return false
        }
    }

    /// 시스템이 앱을 깨워 작업을 넘겨줄 때 불린다. register(using: .main)이므로 메인 스레드다.
    static func handle(_ task: BGTask) {
        guard let refreshTask = task as? BGAppRefreshTask else {
            task.setTaskCompleted(success: false)
            return
        }
        LogStore.shared.append("시스템이 작업을 시작함")

        // 다음 실행을 먼저 예약한다. 이번 작업이 실패하거나 만료돼도 다음 기회가 남는다.
        schedule()

        let work = Task {
            await FeedRefresher.shared.refresh(trigger: "백그라운드")
        }

        // 시간이 다 되기 직전에 시스템이 부른다. 작업을 취소해 빨리 끝내게 한다.
        refreshTask.expirationHandler = { @Sendable in
            work.cancel()
            Task { @MainActor in
                LogStore.shared.append("만료 처리기 호출: 작업 취소")
            }
        }

        Task {
            let outcome = await work.value
            let success = outcome == .finished
            refreshTask.setTaskCompleted(success: success)
            LogStore.shared.append("setTaskCompleted(success: \(success))")
        }
    }

    /// 아직 실행되지 않은 요청 목록.
    nonisolated static func pendingDescriptions() async -> [String] {
        let requests = await BGTaskScheduler.shared.pendingTaskRequests()
        return requests.map { request in
            let date = request.earliestBeginDate?.formatted(date: .omitted, time: .standard) ?? "지정 안 함"
            return "\(request.identifier) / 가장 이른 시각 \(date)"
        }
    }

    static func describe(_ error: any Error) -> String {
        guard let error = error as? BGTaskScheduler.Error else {
            return String(describing: error)
        }
        switch error.code {
        case .unavailable:
            return "unavailable (시뮬레이터이거나 백그라운드 앱 새로 고침이 꺼져 있음)"
        case .notPermitted:
            return "notPermitted (Background Modes 또는 허용 식별자 누락)"
        case .tooManyPendingTaskRequests:
            return "tooManyPendingTaskRequests"
        default:
            return "코드 \(error.code.rawValue)"
        }
    }
}
