import SwiftUI

// MARK: - 모델

struct Article: Identifiable, Sendable, Equatable {
    let id: Int
    let title: String
    let summary: String
    let author: String
    let symbol: String

    /// 스켈레톤에만 쓰는 자리표시 데이터. 사용자에게 글자로 보이지 않는다.
    /// 실제 글과 비슷한 길이로 둬야 자리표시 막대의 길이도 비슷해진다.
    static let placeholders: [Article] = (0..<6).map { index in
        Article(
            id: -1 - index,
            title: "자리표시용 제목 한 줄 정도",
            summary: "요약은 실제 글처럼 두 줄을 채우도록 길게 둔다. 그래야 막대도 두 줄로 그려진다.",
            author: "작성자 이름",
            symbol: "doc.text"
        )
    }

    static let samples: [Article] = [
        Article(id: 1, title: "PreferenceKey로 라벨 너비 맞추기", summary: "자식이 잰 크기를 부모에게 올려 가장 긴 라벨에 열을 맞춘다.", author: "yep", symbol: "ruler"),
        Article(id: 2, title: "task(id:)로 이전 요청 취소하기", summary: "값이 바뀌면 이전 작업을 취소하고 최신 결과만 남긴다.", author: "yep", symbol: "xmark.circle"),
        Article(id: 3, title: "SwiftData 저장", summary: "앱을 껐다 켜도 남는 목록을 만든다.", author: "yep", symbol: "externaldrive"),
        Article(id: 4, title: "글자 크기와 VoiceOver", summary: "큰 글자에서 배치를 바꾸고 화면 읽기 순서를 맞춘다.", author: "yep", symbol: "textformat.size"),
    ]
}

/// 네트워크 대신 지연과 실패를 흉내 내는 서비스.
struct ArticleService: Sendable {
    var delay: Duration
    var shouldFail = false

    func fetch() async throws -> [Article] {
        try await Task.sleep(for: delay)
        if shouldFail { throw URLError(.notConnectedToInternet) }
        return Article.samples
    }
}

enum LoadState: Equatable {
    case loading
    case loaded([Article])
    case failed(String)
}

// MARK: - 화면

struct ArticleListScreen: View {
    let service: ArticleService
    let timing: SkeletonTiming

    @State private var state: LoadState = .loading
    @State private var skeletonShownAt: ContinuousClock.Instant?
    @State private var reloadToken = 0

    init(service: ArticleService, timing: SkeletonTiming = SkeletonTiming()) {
        self.service = service
        self.timing = timing
    }

    var body: some View {
        NavigationStack {
            content
                .navigationTitle("새 글")
        }
        .task(id: reloadToken) { await load() }
    }

    @ViewBuilder
    private var content: some View {
        switch state {
        case .loading:
            if skeletonShownAt != nil {
                ArticleStack(articles: Article.placeholders, onBookmark: { _ in })
                    .skeleton(true)
                    .scrollDisabled(true)
                    // 자리표시를 하나하나 읽히지 않고, 한 요소로 묶어 상태만 알린다
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel("글 목록을 불러오는 중")
            } else {
                // showAfter 전에 끝나는 로딩은 빈 화면에서 바로 내용으로 넘어간다
                Color.clear
            }
        case .loaded(let articles):
            ArticleStack(articles: articles, onBookmark: { article in
                print("북마크: \(article.title)")
            })
            .refreshable { await refresh() }
        case .failed(let message):
            ContentUnavailableView {
                Label(message, systemImage: "wifi.exclamationmark")
            } description: {
                Text("연결을 확인한 뒤 다시 시도해 주세요.")
            } actions: {
                Button("다시 시도") { reloadToken += 1 }
            }
        }
    }

    /// 처음 불러오기. 오래 걸릴 때만 스켈레톤을 보여 준다.
    @MainActor
    private func load() async {
        state = .loading
        skeletonShownAt = nil

        // 1. showAfter가 지나도 아직 로딩 중이면 스켈레톤을 띄운다
        let reveal = Task { @MainActor in
            try await Task.sleep(for: timing.showAfter)
            if case .loading = state { skeletonShownAt = ContinuousClock.now }
        }

        let result: LoadState
        do {
            result = .loaded(try await service.fetch())
        } catch is CancellationError {
            reveal.cancel()   // 화면이 사라졌거나 다시 불러오기가 시작됐다
            return
        } catch {
            result = .failed("글을 불러오지 못했어요")
        }
        reveal.cancel()

        // 2. 스켈레톤이 보였다면 minimumVisible은 채운 뒤에 바꾼다
        if let shownAt = skeletonShownAt {
            let remaining = timing.minimumVisible - shownAt.duration(to: ContinuousClock.now)
            if remaining > .zero { try? await Task.sleep(for: remaining) }
        }

        withAnimation(.easeOut(duration: 0.25)) {
            state = result
            skeletonShownAt = nil
        }

        if case .loaded(let articles) = result {
            AccessibilityNotification.Announcement("글 \(articles.count)개를 불러왔어요").post()
        }
    }

    /// 당겨서 새로 고침. 이미 보이는 목록을 스켈레톤으로 바꾸지 않는다.
    @MainActor
    private func refresh() async {
        guard let articles = try? await service.fetch() else { return }
        state = .loaded(articles)
    }
}

// MARK: - 행

/// 스켈레톤과 실제 목록이 같은 뷰를 쓰므로 바뀔 때 자리가 흔들리지 않는다.
struct ArticleStack: View {
    let articles: [Article]
    let onBookmark: (Article) -> Void

    var body: some View {
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 0) {
                Text("오늘 올라온 글")
                    .font(.footnote.weight(.semibold))
                    .foregroundStyle(.secondary)
                    .padding(.horizontal)
                    .padding(.top, 8)
                    .unredacted()   // 고정 문구는 로딩 중에도 그대로 보여 준다

                ForEach(articles) { article in
                    ArticleRow(article: article, onBookmark: { onBookmark(article) })
                    Divider().padding(.leading, 72)
                }
            }
        }
    }
}

struct ArticleRow: View {
    let article: Article
    let onBookmark: () -> Void

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            Thumbnail(symbol: article.symbol)
                .frame(width: 44, height: 44)

            VStack(alignment: .leading, spacing: 4) {
                Text(article.title)
                    .font(.headline)
                Text(article.summary)
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
                    .lineLimit(2)
                Text(article.author)
                    .font(.caption)
                    .foregroundStyle(.tertiary)
            }

            Spacer(minLength: 0)

            Button(action: onBookmark) {
                Image(systemName: "bookmark")
            }
            .buttonStyle(.borderless)
            .accessibilityLabel("북마크")
        }
        .padding(.horizontal)
        .padding(.vertical, 10)
    }
}

/// 자리표시 중에는 이미지를 불러오지 않고 모양만 그린다.
/// 실제 앱에서는 여기가 AsyncImage 자리다.
struct Thumbnail: View {
    let symbol: String
    @Environment(\.redactionReasons) private var redactionReasons

    var body: some View {
        if redactionReasons.contains(.placeholder) {
            RoundedRectangle(cornerRadius: 10)
                .fill(.quaternary)
        } else {
            Image(systemName: symbol)
                .font(.title2)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background(.quaternary, in: RoundedRectangle(cornerRadius: 10))
        }
    }
}
