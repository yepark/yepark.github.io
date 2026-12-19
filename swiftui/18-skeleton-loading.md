---
title: "스켈레톤 UI 적용하기: redacted와 shimmer로 로딩 화면 만들고 접근성까지 챙기기"
description: "SwiftUI의 redacted(reason: .placeholder)로 목록의 자리표시를 만들고, 반짝이는 띠(shimmer)를 얹고, 짧은 로딩에는 띄우지 않고 한번 띄우면 최소 시간은 유지하는 타이밍을 구현합니다. VoiceOver와 동작 줄이기 대응, UIKit의 CAGradientLayer 구현까지 예제 소스로 정리합니다."
parent: SwiftUI
study_group: presentation
nav_order: 18
permalink: /swiftui/skeleton-loading/
date: 2026-12-18
first_written: 2026-12-18
last_modified_at: 2026-12-18
last_modified_date: 2026-12-18
seo:
  type: BlogPosting
tags: [SwiftUI, UIKit, Skeleton, redacted, Accessibility, Loading]
---

# 스켈레톤 UI 적용하기: redacted와 shimmer로 로딩 화면 만들고 접근성까지 챙기기
{: .no_toc }

{% include article-toc.md %}

목록 화면을 열면 서버 응답을 기다리는 동안 무언가를 보여 줘야 한다. 빈 화면을 두면 사용자는 앱이 멈췄는지 의심하고, 가운데에 스피너 하나를 두면 무엇이 나올지 모른 채 기다린다. 스켈레톤 UI는 실제 내용이 놓일 자리에 회색 막대와 상자를 먼저 그려 두고, 데이터가 오면 같은 자리를 내용으로 바꾸는 방식이다.

Apple의 Human Interface Guidelines의 Loading 항목도 같은 방향을 권한다. 로딩이 끝날 때까지 아무것도 보여 주지 않으면 사람들은 내용이 없는 것을 앱의 문제로 받아들일 수 있으니, 내용이 불러와지는 동안 자리표시 텍스트, 그래픽, 애니메이션을 보여 주고 내용이 준비되는 대로 바꾸라는 것이다.

이 글은 글 목록 화면 하나에 스켈레톤을 붙인다. SwiftUI는 `redacted(reason:)`로 시작해 반짝이는 띠를 얹고, 띄우는 시점을 조절하고, VoiceOver와 동작 줄이기를 맞춘다. 마지막에 같은 화면을 UIKit으로 만든다.

## 스피너, 진행 막대, 스켈레톤

세 가지는 서로를 대신하지 않는다. 무엇을 기다리는지에 따라 고른다.

| 표시 | 알려 주는 것 | 어울리는 곳 |
| --- | --- | --- |
| 스피너 | 무언가 진행 중이다 | 버튼을 누른 뒤의 짧은 처리, 내용의 모양을 미리 알 수 없는 화면 |
| 진행 막대 | 얼마나 남았는가 | 다운로드, 업로드처럼 전체 양을 아는 작업 |
| 스켈레톤 | 어떤 모양의 내용이 어디에 올 것인가 | 목록, 카드, 프로필처럼 배치가 정해진 화면의 첫 로딩 |
{: .compare}

스켈레톤의 장점은 내용이 도착했을 때 자리가 흔들리지 않는다는 것이다. 그러려면 자리표시가 실제 내용과 같은 크기와 배치를 가져야 한다. 이 글의 예제는 그래서 스켈레톤과 실제 목록이 **같은 행 뷰**를 쓴다.

## 예제 구성

[skeleton-loading 전체 소스 다운로드](/assets/examples/swiftui/skeleton-loading.zip)를 풀면 Swift 파일 네 개가 있다.

| 파일 | 내용 |
| --- | --- |
| `Skeleton.swift` | 반짝임(`Shimmer`), `.skeleton(_:)` 수정자, 띄우는 시점(`SkeletonTiming`) |
| `ArticleList.swift` | 로딩 상태, 처음 불러오기와 새로 고침, 행 뷰 |
| `SkeletonUIKit.swift` | `CAGradientLayer`로 만든 `SkeletonView`, 스켈레톤 셀, 테이블 화면 |
| `SkeletonPreview.swift` | 느린 응답, 빠른 응답, 실패, UIKit 화면의 Preview |
{: .compare}

Xcode 16 이상에서 iOS 17 이상 앱 프로젝트를 만들고 네 파일을 넣은 뒤 `SkeletonPreview.swift`의 Preview를 본다. 서버 대신 `ArticleService`가 정해진 시간만큼 기다렸다가 샘플 글을 돌려주거나 실패한다.

## redacted 한 줄로 시작하기

SwiftUI에는 자리표시를 그리는 수정자가 이미 있다. iOS 14부터 있는 `redacted(reason:)`이다.

```swift
ArticleRow(article: Article.placeholders[0], onBookmark: {})
    .redacted(reason: .placeholder)
```

Apple 문서는 `.placeholder`를 이렇게 설명한다. 텍스트와 이미지가 원래의 크기와 모양을 유지한 채 일반적인 자리표시로 가려지므로, 자리표시 데이터를 사용자에게 직접 보여 주지 않고 자리표시 UI를 만들 수 있다. 그러니 스켈레톤을 따로 그리지 않고, 실제 행 뷰에 가짜 데이터를 넣고 가리면 된다.

```swift
static let placeholders: [Article] = (0..<6).map { index in
    Article(
        id: -1 - index,
        title: "자리표시용 제목 한 줄 정도",
        summary: "요약은 실제 글처럼 두 줄을 채우도록 길게 둔다. 그래야 막대도 두 줄로 그려진다.",
        author: "작성자 이름",
        symbol: "doc.text"
    )
}
```

자리표시 데이터의 글자 길이가 곧 막대의 길이다. 제목을 "제목"처럼 짧게 두면 막대도 짧아지고, 실제 제목이 도착했을 때 화면이 크게 바뀐다. 실제 데이터의 평균 길이와 비슷하게 둔다. `id`는 실제 데이터와 겹치지 않도록 음수로 둔다.

`RedactionReasons`에는 세 값이 있다.

| 값 | 문서의 설명 | 최소 버전 |
| --- | --- | --- |
| `.placeholder` | 일반적인 자리표시처럼 보인다 | iOS 14 |
| `.privacy` | 개인정보를 보호하도록 가린다. `privacySensitive(_:)`가 붙은 뷰가 대상 | iOS 15 |
| `.invalidated` | 내용이 무효가 되어 새 갱신을 기다리는 모습. `invalidatableContent(_:)`가 붙은 뷰가 대상 | iOS 17 |
{: .compare}

문서에 따르면 가리기는 더해지는 방식이다. 부모가 준 이유에 자식이 준 이유가 합쳐진다. 그래서 목록 전체에 한 번 붙이면 안쪽의 모든 텍스트와 이미지가 가려진다.

## 가리지 않을 것과 직접 그릴 것

목록 위의 "오늘 올라온 글" 같은 고정 문구는 로딩 중에도 그대로 보여 주는 편이 낫다. 서버에서 오는 값이 아니기 때문이다. 이런 뷰에는 `unredacted()`를 붙인다. 문서 설명대로 이 뷰 아래에서는 가리기 이유가 모두 빠진다.

```swift
Text("오늘 올라온 글")
    .font(.footnote.weight(.semibold))
    .foregroundStyle(.secondary)
    .unredacted()   // 고정 문구는 로딩 중에도 그대로 보여 준다
```

반대로 자리표시일 때 아예 다른 것을 그려야 하는 뷰도 있다. 썸네일이 `AsyncImage`라면 자리표시 데이터의 주소로 이미지를 받으러 가는 것부터 막아야 한다. 이때는 환경 값 `redactionReasons`를 읽는다.

```swift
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
```

`.privacy` 문서의 예제도 같은 방식으로 환경 값을 읽어 다른 화면을 보여 준다. 예제에서는 SF Symbol을 썼지만 실제 앱이라면 `else` 쪽이 `AsyncImage` 자리다.

{: .warning }
`redacted`는 그리는 모양을 바꾸는 수정자다. 문서는 텍스트와 이미지를 가린다고만 설명하고, 버튼이나 제스처를 막는다는 말은 없다. 자리표시 행의 북마크 버튼이 눌려 가짜 글이 북마크되는 일을 막으려면 스켈레톤일 때 `allowsHitTesting(false)`를 함께 붙인다.

## 반짝이는 띠 얹기

`redacted`만 쓰면 회색 막대가 멈춰 있다. 로딩이 길어지면 멈춘 화면처럼 보이기 쉬워서, 보통 밝은 띠가 왼쪽에서 오른쪽으로 지나가게 한다. 이 효과를 흔히 shimmer라고 부른다.

```swift
struct Shimmer: ViewModifier {
    var duration: Double = 1.2

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    func body(content: Content) -> some View {
        content
            .overlay {
                if !reduceMotion {
                    ShimmerBand(duration: duration)
                        .mask { content }
                        .allowsHitTesting(false)
                }
            }
    }
}

private struct ShimmerBand: View {
    let duration: Double
    @State private var moving = false

    var body: some View {
        GeometryReader { proxy in
            let width = proxy.size.width
            LinearGradient(
                colors: [.clear, Color(uiColor: .systemBackground).opacity(0.6), .clear],
                startPoint: .leading,
                endPoint: .trailing
            )
            .frame(width: width)
            .offset(x: moving ? width : -width)
        }
        .onAppear {
            withAnimation(.linear(duration: duration).repeatForever(autoreverses: false)) {
                moving = true
            }
        }
        .onDisappear { moving = false }
    }
}
```

1. **띠 만들기** 가운데만 밝은 `LinearGradient`를 뷰 너비만큼 만든다
2. **출발 위치** `offset`으로 띠를 뷰의 왼쪽 바깥(`-width`)에 둔다
3. **이동** `onAppear`에서 `moving`을 바꾸면 띠가 오른쪽 바깥(`+width`)까지 일정한 속도로 움직인다
4. **반복** `repeatForever(autoreverses: false)`라서 돌아오지 않고 다시 왼쪽에서 출발한다
5. **모양 맞추기** `mask { content }`가 띠를 원래 내용의 모양으로 자른다. 가려진 내용이 회색 막대이므로 띠는 막대 위에서만 보인다
6. **입력 통과** `allowsHitTesting(false)`로 띠가 터치를 가로채지 않게 한다
{: .logic-flow data-title="띠가 지나가는 순서"}

띠 색을 `systemBackground` 기준으로 잡은 이유는 다크 모드다. 흰색을 고정하면 어두운 배경의 막대 위에서 띠가 지나치게 밝게 튄다. 배경색을 쓰면 라이트 모드에서는 밝은 띠, 다크 모드에서는 어두운 띠가 된다.

이제 세 수정자를 하나로 묶는다.

```swift
struct SkeletonModifier: ViewModifier {
    let isActive: Bool

    @ViewBuilder
    func body(content: Content) -> some View {
        if isActive {
            content
                .redacted(reason: .placeholder)
                .modifier(Shimmer())
                .allowsHitTesting(false)
        } else {
            content
        }
    }
}

extension View {
    func skeleton(_ isActive: Bool) -> some View {
        modifier(SkeletonModifier(isActive: isActive))
    }
}
```

`Shimmer`가 `redacted` 뒤에 와야 `mask`에 들어가는 `content`가 이미 가려진 모양이다. 순서를 바꾸면 띠가 원래 글자 모양으로 잘린다.

## 언제 띄우고 언제 걷을까

스켈레톤을 로딩 시작과 동시에 띄우면 응답이 빠른 경우에 문제가 생긴다. 0.1초 만에 응답이 오면 회색 막대가 번쩍 나타났다 사라진다. 반대로 띄우자마자 응답이 와서 바로 걷으면 역시 깜빡임으로 보인다. 예제는 두 값을 둔다.

```swift
struct SkeletonTiming: Sendable {
    var showAfter: Duration = .milliseconds(200)
    var minimumVisible: Duration = .milliseconds(500)
}
```

두 숫자는 이 예제가 고른 값이고 정해진 기준은 없다. 앱의 평소 응답 시간을 보고 정한다. 화면의 상태는 다음처럼 움직인다.

```mermaid
stateDiagram-v2
    [*] --> 빈화면: 불러오기 시작
    빈화면 --> 내용: showAfter 전에 응답
    빈화면 --> 실패: showAfter 전에 오류
    빈화면 --> 스켈레톤: showAfter가 지남
    스켈레톤 --> 내용: 응답, minimumVisible 채운 뒤
    스켈레톤 --> 실패: 오류, minimumVisible 채운 뒤
    실패 --> 빈화면: 다시 시도
    내용 --> 내용: 당겨서 새로 고침
```

`load()`는 이 그림을 그대로 옮긴 것이다.

```swift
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
}
```

- `reveal`은 타이머 역할만 한다. 응답이 먼저 오면 `reveal.cancel()`로 `Task.sleep`이 취소되어 스켈레톤을 띄우지 않는다. 두 작업 모두 메인 액터에서 돌기 때문에 `state`를 읽고 쓰는 순서가 꼬이지 않는다.
- 스켈레톤을 띄운 시각을 `skeletonShownAt`에 남겨 두고, 응답이 오면 그 시각부터 흐른 시간을 뺀 만큼만 더 기다린다.
- `.task(id: reloadToken)`에서 부르므로 화면이 사라지거나 "다시 시도"로 `reloadToken`이 바뀌면 진행 중이던 `load()`는 취소된다. 취소는 오류 화면으로 보내지 않고 그냥 끝낸다. 이 취소 방식은 [task(id:)로 이전 요청 취소하기](/swiftui/task-id/)에서 자세히 다뤘다.

화면은 상태에 따라 셋 중 하나를 그린다.

```swift
switch state {
case .loading:
    if skeletonShownAt != nil {
        ArticleStack(articles: Article.placeholders, onBookmark: { _ in })
            .skeleton(true)
            .scrollDisabled(true)
            .accessibilityElement(children: .ignore)
            .accessibilityLabel("글 목록을 불러오는 중")
    } else {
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
```

Preview 세 개가 각 경로를 보여 준다. 응답이 2초 걸리는 Preview는 0.2초 뒤에 스켈레톤이 나타나고, 0.1초 걸리는 Preview는 빈 화면에서 바로 목록으로 넘어가고, 실패하는 Preview는 오류 화면과 "다시 시도" 버튼을 보여 주도록 짜여 있다.

### 다시 불러올 때는 스켈레톤을 쓰지 않는다

스켈레톤은 **보여 줄 내용이 아직 없을 때** 쓰는 것이다. 이미 목록이 보이는 상태에서 당겨서 새로 고침을 했는데 목록이 회색 막대로 바뀌면, 읽던 내용이 사라지고 스크롤 위치도 잃는다. 예제의 `refresh()`는 상태를 `.loading`으로 바꾸지 않고, 새 데이터가 오면 목록만 바꾼다.

```swift
@MainActor
private func refresh() async {
    guard let articles = try? await service.fetch() else { return }
    state = .loaded(articles)
}
```

갱신 중이라는 것을 보여 주고 싶다면 iOS 17의 `.invalidated`가 맞는 도구다. 문서에 따르면 `invalidatableContent(_:)`를 붙인 뷰는 환경에 `.invalidated`가 있을 때 표준 모양으로 바뀌어, 내용이 무효가 되었고 곧 새 내용이 온다는 것을 보여 준다. 문서가 예로 드는 곳은 인터랙티브 위젯이다.

## VoiceOver와 동작 줄이기

스켈레톤은 눈으로 보는 신호다. 화면을 보지 않는 사람에게는 다른 방식으로 같은 정보를 줘야 한다.

| 사용자 | 스켈레톤이 주는 정보 | 대신 줄 것 |
| --- | --- | --- |
| VoiceOver 사용자 | 목록이 곧 나온다 | "글 목록을 불러오는 중"이라는 요소 하나, 끝나면 개수 알림 |
| 동작 줄이기를 켠 사용자 | 띠의 움직임으로 진행 중임을 안다 | 움직이지 않는 회색 막대 |
{: .compare}

### 자리표시를 하나씩 읽히지 않는다

스켈레톤 목록에는 가짜 행 여섯 개와 북마크 버튼 여섯 개가 있다. 가려진 자리표시를 VoiceOver가 어떻게 읽을지에 기대지 않고, 목록 전체를 요소 하나로 묶어 상태만 읽게 한다.

```swift
.accessibilityElement(children: .ignore)
.accessibilityLabel("글 목록을 불러오는 중")
```

`accessibilityElement(children:)`의 기본값이 `.ignore`이고, 이렇게 하면 자식 요소는 무시하고 새 요소 하나를 만든다. 로딩이 끝나면 iOS 17의 `AccessibilityNotification.Announcement`로 결과를 알린다. 문서 설명대로 화면 읽기 같은 보조 앱에 알릴 문장을 보내는 알림이다.

```swift
if case .loaded(let articles) = result {
    AccessibilityNotification.Announcement("글 \(articles.count)개를 불러왔어요").post()
}
```

### 동작 줄이기가 켜져 있으면 띠를 멈춘다

환경 값 `accessibilityReduceMotion`은 iOS 13부터 있다. 문서는 이 값이 참이면 큰 애니메이션, 특히 3차원을 흉내 내는 애니메이션을 피하라고 설명한다. 화면을 가로지르는 띠가 끝없이 반복되는 것은 줄이는 편이 맞다고 보고, `Shimmer`는 이 값이 참이면 띠를 아예 그리지 않는다. 회색 막대는 그대로 남으므로 내용이 올 자리라는 정보는 유지된다.

## UIKit으로 만들기

UIKit에는 `redacted`가 없다. 자리표시 막대를 직접 뷰로 만들고, 실제 셀과 같은 배치로 놓는다.

### 막대 하나

```swift
final class SkeletonView: UIView {
    private let band = CAGradientLayer()
    private var animatedWidth: CGFloat = -1

    override init(frame: CGRect) {
        super.init(frame: frame)
        backgroundColor = .secondarySystemFill
        layer.cornerRadius = 6
        clipsToBounds = true

        band.startPoint = CGPoint(x: 0, y: 0.5)
        band.endPoint = CGPoint(x: 1, y: 0.5)
        band.locations = [0.3, 0.5, 0.7]
        layer.addSublayer(band)
        isAccessibilityElement = false

        NotificationCenter.default.addObserver(
            self,
            selector: #selector(reduceMotionChanged),
            name: UIAccessibility.reduceMotionStatusDidChangeNotification,
            object: nil
        )
        _ = registerForTraitChanges([UITraitUserInterfaceStyle.self]) { (view: SkeletonView, _: UITraitCollection) in
            view.updateColors()
        }
        updateColors()
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        band.frame = bounds
        // 너비가 바뀔 때만 다시 건다. 레이아웃마다 다시 걸면 띠가 처음부터 다시 출발한다.
        if bounds.width != animatedWidth { updateAnimation() }
    }

    private func updateAnimation() {
        band.removeAnimation(forKey: "shimmer")
        animatedWidth = bounds.width
        guard window != nil, !UIAccessibility.isReduceMotionEnabled, bounds.width > 0 else {
            band.isHidden = true
            return
        }
        band.isHidden = false

        let animation = CABasicAnimation(keyPath: "transform.translation.x")
        animation.fromValue = -bounds.width
        animation.toValue = bounds.width
        animation.duration = 1.2
        animation.repeatCount = .infinity
        animation.isRemovedOnCompletion = false
        band.add(animation, forKey: "shimmer")
    }
    // init(coder:), didMoveToWindow, reduceMotionChanged, updateColors는 예제 소스 참고
}
```

UIKit 쪽에서 SwiftUI와 다른 점은 세 가지다.

- **띠를 옮기는 방법** shimmer 예제 중에는 `CAGradientLayer.locations`를 `[-1, -0.5, 0]`에서 `[1, 1.5, 2]`로 움직이는 방식도 보인다. 그런데 `locations` 문서는 값이 0과 1 사이이고 단조 증가해야 한다고 적고 있다. 예제는 `locations`를 0.3, 0.5, 0.7로 고정하고, 레이어 자체를 `transform.translation.x`로 좌우로 옮긴다.
- **동작 줄이기** SwiftUI처럼 환경 값이 자동으로 바뀌지 않는다. `UIAccessibility.isReduceMotionEnabled`로 현재 값을 읽고, 설정이 바뀌면 UIKit이 보내는 `reduceMotionStatusDidChangeNotification`을 받아 애니메이션을 다시 건다.
- **다크 모드** `CAGradientLayer.colors`는 `CGColor`라서 다크 모드로 바뀌어도 저절로 바뀌지 않는다. iOS 17의 `registerForTraitChanges`로 화면 모드가 바뀔 때 색을 다시 계산한다.

### 셀과 화면

`SkeletonCell`은 44pt 정사각형 하나와 막대 세 줄을 실제 글 셀과 비슷한 자리에 놓는다. 막대 너비를 제목 70%, 요약 100%, 작성자 30%처럼 다르게 줘야 글처럼 보인다. 모두 같은 너비면 표처럼 보인다.

```swift
title.widthAnchor.constraint(equalTo: lines.widthAnchor, multiplier: 0.7),
summary.widthAnchor.constraint(equalTo: lines.widthAnchor),
author.widthAnchor.constraint(equalTo: lines.widthAnchor, multiplier: 0.3),
```

`SkeletonDemoViewController`는 로딩 중에는 행 6개를 스켈레톤 셀로 돌려주고, 데이터가 오면 `reloadData()`를 크로스 디졸브로 감싸 내용으로 바꾼다. 접근성은 SwiftUI와 같은 원칙이다. 스켈레톤 셀은 `isAccessibilityElement = false`와 `accessibilityElementsHidden = true`로 건너뛰게 하고, 화면이 나타날 때와 로딩이 끝날 때 `UIAccessibility.post(notification: .announcement, argument:)`로 상태를 알린다. 문서는 이 알림을 화면을 바꾸지 않거나 잠깐만 바꾸는 일을 알릴 때 쓰라고 설명한다. 로딩 중에는 `shouldHighlightRowAt`이 `false`를 돌려줘 행이 눌리지 않는다.

## 자주 하는 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| 스켈레톤 전용 뷰를 따로 그린다 | 실제 행과 크기가 달라 내용이 오면 화면이 흔들린다 | 실제 행 뷰에 자리표시 데이터를 넣고 `redacted`로 가린다 |
| 자리표시 데이터를 짧게 둔다 | 막대가 짧아 실제 내용과 모양이 다르다 | 실제 데이터의 평균 길이와 비슷한 문장을 쓴다 |
| 로딩 시작과 동시에 띄우고 응답 즉시 걷는다 | 빠른 응답에서 회색 막대가 번쩍인다 | 늦게 띄우고, 띄웠으면 최소 시간은 유지한다 |
| 새로 고침에도 스켈레톤을 쓴다 | 읽던 목록과 스크롤 위치가 사라진다 | 기존 내용을 유지하고 데이터만 바꾼다 |
| `redacted`만 붙이고 버튼은 그대로 둔다 | 자리표시 행의 버튼이 눌린다 | `allowsHitTesting(false)`를 함께 붙인다 |
| 자리표시를 VoiceOver에 그대로 노출한다 | 가짜 행과 버튼을 하나씩 건너다닌다 | 요소 하나로 묶고 "불러오는 중"이라고 읽힌다 |
| 띠를 항상 움직인다 | 동작 줄이기를 켠 사용자에게도 반복 애니메이션이 보인다 | `accessibilityReduceMotion`, `isReduceMotionEnabled`를 확인한다 |
{: .compare}

## 정리

- 스켈레톤은 배치가 정해진 화면의 첫 로딩에 쓴다. 자리표시가 실제 내용과 같은 크기여야 내용이 와도 화면이 흔들리지 않는다.
- SwiftUI는 실제 행 뷰에 자리표시 데이터를 넣고 `redacted(reason: .placeholder)`로 가린다. 고정 문구는 `unredacted()`, 다르게 그릴 뷰는 `redactionReasons` 환경 값으로 처리하고, 버튼은 `allowsHitTesting(false)`로 막는다.
- 짧은 로딩에는 띄우지 않고, 한번 띄웠으면 최소 시간은 유지해 깜빡임을 없앤다. 새로 고침에는 스켈레톤을 쓰지 않는다.
- VoiceOver에는 요소 하나와 완료 알림을, 동작 줄이기에는 멈춘 막대를 준다.
- UIKit은 `CAGradientLayer` 띠를 좌우로 옮기고, 동작 줄이기와 다크 모드 변경을 직접 받아 처리한다.
{: .summary}

## 참고

- [Apple HIG: Loading](https://developer.apple.com/design/human-interface-guidelines/loading)
- [Apple: View.redacted(reason:)](https://developer.apple.com/documentation/swiftui/view/redacted(reason:))
- [Apple: RedactionReasons](https://developer.apple.com/documentation/swiftui/redactionreasons)
- [Apple: RedactionReasons.placeholder](https://developer.apple.com/documentation/swiftui/redactionreasons/placeholder)
- [Apple: View.unredacted()](https://developer.apple.com/documentation/swiftui/view/unredacted())
- [Apple: View.invalidatableContent(_:)](https://developer.apple.com/documentation/swiftui/view/invalidatablecontent(_:))
- [Apple: EnvironmentValues.accessibilityReduceMotion](https://developer.apple.com/documentation/swiftui/environmentvalues/accessibilityreducemotion)
- [Apple: AccessibilityNotification.Announcement](https://developer.apple.com/documentation/accessibility/accessibilitynotification/announcement)
- [Apple: CAGradientLayer.locations](https://developer.apple.com/documentation/quartzcore/cagradientlayer/locations)
- [Apple: UIAccessibility.reduceMotionStatusDidChangeNotification](https://developer.apple.com/documentation/uikit/uiaccessibility/reducemotionstatusdidchangenotification)
- [Apple: UIAccessibility.Notification.announcement](https://developer.apple.com/documentation/uikit/uiaccessibility/notification/announcement)
