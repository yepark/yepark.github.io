import SwiftUI
import UIKit

// MARK: - 반짝임

/// 자리표시 모양 위로 밝은 띠가 왼쪽에서 오른쪽으로 지나가게 한다.
/// 띠는 원래 내용의 모양으로 마스크되므로 회색 막대 위에서만 보인다.
/// 움직임 줄이기가 켜져 있으면 띠를 그리지 않는다.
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
                colors: [
                    .clear,
                    Color(uiColor: .systemBackground).opacity(0.6),
                    .clear,
                ],
                startPoint: .leading,
                endPoint: .trailing
            )
            .frame(width: width)
            // 띠는 왼쪽 바깥(-width)에서 출발해 오른쪽 바깥(+width)으로 빠져나간다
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

// MARK: - 스켈레톤

/// 로딩 중이면 내용을 자리표시 모양으로 바꾸고, 반짝임을 얹고, 누를 수 없게 한다.
struct SkeletonModifier: ViewModifier {
    let isActive: Bool

    @ViewBuilder
    func body(content: Content) -> some View {
        if isActive {
            content
                .redacted(reason: .placeholder)
                .modifier(Shimmer())
                .allowsHitTesting(false)   // redacted는 모양만 바꾸고 버튼은 그대로 눌린다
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

// MARK: - 스켈레톤을 띄우는 시점

/// 짧은 로딩에는 스켈레톤을 띄우지 않고, 한번 띄웠으면 최소 시간은 유지한다.
/// 두 값은 이 예제가 고른 값이다. 앱의 평소 응답 시간을 보고 정한다.
struct SkeletonTiming: Sendable {
    var showAfter: Duration = .milliseconds(200)
    var minimumVisible: Duration = .milliseconds(500)
}
