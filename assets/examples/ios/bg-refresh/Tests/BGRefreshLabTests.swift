import BackgroundTasks
import Foundation
import Testing
@testable import BGRefreshLab

@MainActor
struct LogStoreTests {
    private func makeStore() -> LogStore {
        LogStore(defaults: UserDefaults(suiteName: "test-\(UUID().uuidString)")!)
    }

    @Test func keepsNewestFirstAndLimit() {
        let store = makeStore()
        for number in 1...60 {
            store.append("기록 \(number)")
        }
        #expect(store.entries.count == LogStore.limit)
        #expect(store.entries.first?.hasSuffix("기록 60") == true)
        #expect(store.entries.last?.hasSuffix("기록 11") == true)
    }
}

@MainActor
struct FeedRefresherTests {
    private func makeLog() -> LogStore {
        LogStore(defaults: UserDefaults(suiteName: "test-\(UUID().uuidString)")!)
    }

    @Test func countsItems() async {
        let feed = "<rss><channel><item>a</item><item>b</item><item>c</item></channel></rss>"
        let refresher = FeedRefresher(log: makeLog(), fetch: { _ in Data(feed.utf8) })
        let outcome = await refresher.refresh(trigger: "테스트", extraDelay: 0)
        #expect(outcome == .finished)
        #expect(refresher.lastItemCount == 3)
    }

    @Test func cancellationEndsWorkAsCancelled() async {
        let log = makeLog()
        let refresher = FeedRefresher(log: log, fetch: { _ in Data("<item></item>".utf8) })
        let work = Task { await refresher.refresh(trigger: "테스트", extraDelay: 30) }
        try? await Task.sleep(for: .milliseconds(200))
        work.cancel()
        let started = Date.now
        let outcome = await work.value
        #expect(outcome == .cancelled)
        #expect(Date.now.timeIntervalSince(started) < 2)
        #expect(refresher.lastItemCount == nil)
        #expect(log.entries.first?.hasSuffix("취소됨") == true)
    }

    @Test func failureIsReported() async {
        let refresher = FeedRefresher(log: makeLog(), fetch: { _ in throw URLError(.notConnectedToInternet) })
        let outcome = await refresher.refresh(trigger: "테스트", extraDelay: 0)
        guard case .failed = outcome else {
            Issue.record("실패로 끝나야 하는데 \(outcome)")
            return
        }
    }
}

@MainActor
struct SchedulerTests {
    @Test func identifierMatchesInfoPlist() {
        let permitted = Bundle.main.object(forInfoDictionaryKey: "BGTaskSchedulerPermittedIdentifiers") as? [String]
        #expect(permitted == [RefreshScheduler.identifier])
    }

    #if targetEnvironment(simulator)
    @Test func simulatorRejectsSubmit() {
        let request = BGAppRefreshTaskRequest(identifier: RefreshScheduler.identifier)
        let error = #expect(throws: BGTaskScheduler.Error.self) {
            try BGTaskScheduler.shared.submit(request)
        }
        #expect(error?.code == .unavailable)
    }
    #endif
}
