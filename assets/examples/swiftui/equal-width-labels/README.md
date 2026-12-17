# 라벨 너비 맞추기: PreferenceKey, Grid

글: [PreferenceKey로 자식의 크기를 부모에게 올려 라벨 너비 맞추기](https://yepark.github.io/swiftui/preference-key/)

| 파일 | 내용 |
| --- | --- |
| `EqualWidthLabels.swift` | `MaxWidthKey`, `LastWidthKey`, `reportWidth(to:)`, `LabeledRows`, `GridRows`, `ComparisonSheet` |
| `main.swift` | macOS에서 `ImageRenderer`로 비교 화면을 PNG 세 장으로 저장한다 |
| `EqualWidthPreview.swift` | iOS 앱 타깃에 넣고 Xcode Preview로 보는 화면 네 개 |

macOS 13 이상, Swift 6 언어 모드.

```bash
swiftc -swift-version 6 EqualWidthLabels.swift main.swift -o render
./render
```

현재 폴더에 `1-first-pass.png`, `2-settled.png`, `3-short-labels.png`가 생긴다.
`ImageRenderer`는 SwiftUI가 직접 그리는 뷰만 그리므로 비교 화면은 입력칸 대신 `Text`를 쓴다.

Preview를 보려면 새 iOS App 프로젝트에 `EqualWidthLabels.swift`와 `EqualWidthPreview.swift`를 넣는다.
`main.swift`는 앱 타깃에 넣지 않는다.
