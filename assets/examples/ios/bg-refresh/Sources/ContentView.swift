import SwiftUI

struct ContentView: View {
    @State private var log = LogStore.shared
    @State private var pending: [String] = []
    @State private var isRefreshing = false

    var body: some View {
        NavigationStack {
            List {
                Section("동작") {
                    Button(isRefreshing ? "새로 고치는 중…" : "지금 새로 고침") {
                        Task {
                            isRefreshing = true
                            _ = await FeedRefresher.shared.refresh(trigger: "앱 안")
                            isRefreshing = false
                        }
                    }
                    .disabled(isRefreshing)

                    Button("15분 뒤로 예약") {
                        RefreshScheduler.schedule()
                    }

                    Button("대기 중인 요청 보기") {
                        Task {
                            pending = await RefreshScheduler.pendingDescriptions()
                            if pending.isEmpty { pending = ["대기 중인 요청 없음"] }
                        }
                    }

                    Button("기록 지우기", role: .destructive) {
                        log.clear()
                    }
                }

                if !pending.isEmpty {
                    Section("대기 중인 요청") {
                        ForEach(pending, id: \.self) { line in
                            Text(line).font(.footnote.monospaced())
                        }
                    }
                }

                Section("기록 (최신이 위)") {
                    ForEach(Array(log.entries.enumerated()), id: \.offset) { _, line in
                        Text(line).font(.footnote.monospaced())
                    }
                }
            }
            .navigationTitle("백그라운드 새로 고침")
        }
    }
}

#Preview {
    ContentView()
}
