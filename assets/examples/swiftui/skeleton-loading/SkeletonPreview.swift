import SwiftUI

// 새 iOS App 프로젝트(iOS 17 이상)에 이 폴더의 .swift 파일 네 개를 모두 넣고 Preview로 본다.

#Preview("느린 응답: 스켈레톤이 보인다") {
    ArticleListScreen(service: ArticleService(delay: .seconds(2)))
}

#Preview("빠른 응답: 스켈레톤 없이 바로 내용") {
    ArticleListScreen(service: ArticleService(delay: .milliseconds(100)))
}

#Preview("실패: 다시 시도") {
    ArticleListScreen(service: ArticleService(delay: .seconds(1), shouldFail: true))
}

#Preview("자리표시만 고정") {
    ArticleStack(articles: Article.placeholders, onBookmark: { _ in })
        .skeleton(true)
}

#Preview("UIKit") {
    UINavigationController(rootViewController: SkeletonDemoViewController())
}
