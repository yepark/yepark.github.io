# 스켈레톤 UI: redacted, shimmer, UIKit

글: [스켈레톤 UI 적용하기](https://yepark.github.io/swiftui/skeleton-loading/)

| 파일 | 내용 |
| --- | --- |
| `Skeleton.swift` | `Shimmer`, `SkeletonModifier`(`.skeleton(_:)`), `SkeletonTiming` |
| `ArticleList.swift` | 로딩 상태, 늦게 띄우고 최소 시간 유지하는 `load()`, 행 뷰, 자리표시용 썸네일 |
| `SkeletonUIKit.swift` | `SkeletonView`(CAGradientLayer 띠), `SkeletonCell`, `SkeletonDemoViewController` |
| `SkeletonPreview.swift` | 느린 응답, 빠른 응답, 실패, 자리표시 고정, UIKit 화면 Preview |

Xcode 16 이상, iOS 17 이상 앱 타깃.

새 iOS App 프로젝트를 만들고 네 파일을 모두 넣은 뒤 `SkeletonPreview.swift`를 열어 Preview를 본다.
설정 앱의 손쉬운 사용 > 동작 > 동작 줄이기를 켜면 반짝임 없이 회색 막대만 남는다.
