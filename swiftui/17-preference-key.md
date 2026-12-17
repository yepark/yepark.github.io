---
title: "PreferenceKey로 자식의 크기를 부모에게 올려 라벨 너비 맞추기"
description: "길이가 다른 라벨의 너비를 가장 긴 라벨에 맞추며 PreferenceKey의 reduce, GeometryReader 측정, onPreferenceChange를 구현합니다. 측정 위치가 틀렸을 때 너비가 줄지 않는 문제와 Grid·onGeometryChange로 충분한 경우를 ImageRenderer 결과로 비교합니다."
parent: SwiftUI
study_group: presentation
nav_order: 17
permalink: /swiftui/preference-key/
date: 2026-12-17
first_written: 2026-12-17
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
seo:
  type: BlogPosting
tags: [SwiftUI, PreferenceKey, GeometryReader, Grid, Layout]
---

# PreferenceKey로 자식의 크기를 부모에게 올려 라벨 너비 맞추기
{: .no_toc }

{% include article-toc.md %}

프로필 화면에 "이름", "이메일 주소", "휴대전화" 라벨이 한 줄씩 있고, 오른쪽에 값이나 입력칸이 온다. `HStack`으로 한 줄씩 만들면 라벨 길이가 제각각이라 오른쪽 칸의 시작 위치가 줄마다 어긋난다. 라벨에 `frame(width: 80)`을 주면 당장은 맞지만, 글자 크기를 키우거나 라벨 문구를 바꾸는 순간 잘리거나 남는다.

필요한 것은 "가장 긴 라벨의 너비"다. 그런데 그 값은 각 줄의 라벨이 그려진 뒤에야 알 수 있고, 각 줄은 서로를 모른다. 자식이 계산한 값을 부모가 모아서 다시 자식에게 내려 줘야 한다. SwiftUI에서 이 "위로 올리는" 통로가 `PreferenceKey`다.

이 글은 라벨 너비 맞추기를 `PreferenceKey`로 구현하고, 맞추지 않은 화면, 잘못 만든 두 변형, `Grid`와 나란히 렌더링해 차이를 본다. 마지막에는 같은 결과를 `Grid` 하나로 얻을 수 있는 경우와 `onGeometryChange`가 더 맞는 경우를 가른다.

## 값이 흐르는 방향

SwiftUI의 데이터는 기본적으로 부모에서 자식으로 내려간다. 거꾸로 올리는 통로는 따로 있다.

| 통로 | 방향 | 무엇을 전달하나 | 예 |
| --- | --- | --- | --- |
| 이니셜라이저 인자 | 부모 → 자식 | 그 자식에게만 필요한 값 | `Row(field: field)` |
| `@Environment` | 부모 → 모든 자손 | 화면 전체가 공유하는 설정 | 글자 크기, 색 구성표 |
| `@Binding` | 부모 ↔ 자식 | 부모가 소유한 상태를 자식이 고침 | 입력칸의 문자열 |
| `PreferenceKey` | 자손 → 조상 | 여러 자손이 계산한 값을 하나로 합친 결과 | 가장 넓은 라벨, 스크롤 위치 |
{: .compare}

`@Binding`도 자식이 부모의 값을 바꾸지만, 부모가 그 값을 소유하고 자식 하나에게 빌려준다. `PreferenceKey`는 여러 자손이 **각자 계산한 값**을 올리고, SwiftUI가 그 값들을 하나로 합쳐 조상에게 전달한다.

## 예제를 실행한다

[equal-width-labels 전체 소스 다운로드](/assets/examples/swiftui/equal-width-labels.zip)를 풀면 세 파일이 있다.

| 파일 | 내용 |
| --- | --- |
| `EqualWidthLabels.swift` | `PreferenceKey` 두 개, 측정 수정자, 비교용 화면 |
| `main.swift` | macOS에서 `ImageRenderer`로 비교 화면을 PNG로 저장한다 |
| `EqualWidthPreview.swift` | iOS 앱 타깃에 넣어 Xcode Preview로 확인하는 입력 화면 |
{: .compare}

macOS 렌더링은 터미널에서 실행한다. 현재 폴더에 PNG 세 장이 생기고, 부모가 값을 받을 때마다 로그가 찍힌다.

```bash
swiftc -swift-version 6 EqualWidthLabels.swift main.swift -o render
./render
```

<!-- RUN-ON-MAC: `swiftc --version`, macOS 버전, Xcode 버전을 확인해 "Swift x.y.z, Xcode xx.x, macOS xx.x에서 실행했다." 한 문장으로 이 자리에 넣는다 -->

## PreferenceKey 하나 정의하기

`PreferenceKey`는 기본값 하나와 값을 합치는 함수 하나로 이뤄진다.

```swift
struct MaxWidthKey: PreferenceKey {
    static let defaultValue: CGFloat = 0

    static func reduce(value: inout CGFloat, nextValue: () -> CGFloat) {
        value = max(value, nextValue())
    }
}
```

- `defaultValue`는 아무 자손도 값을 올리지 않았을 때 조상이 받는 값이다. 합치기의 출발점이기도 하므로, `max`에는 결과에 영향을 주지 않는 0을 쓴다.
- `reduce`는 지금까지 합친 값 `value`에 다음 자손의 값을 합친다. Apple 문서는 이 함수가 뷰 트리 순서대로 값을 받으며, 한 트리의 값과 그다음 형제의 값을 합치는 것으로 생각하면 된다고 설명한다.

`nextValue`가 값이 아니라 클로저인 것은 필요할 때만 다음 값을 계산하게 하려는 것이다. 이 예제처럼 매번 쓰는 경우에는 그냥 부르면 된다.

## 자식에서 너비를 재서 올리기

각 라벨은 자기 너비를 재서 `MaxWidthKey`로 올린다. 너비를 재는 데는 `GeometryReader`를 쓰고, 그것을 **배경**에 둔다.

```swift
extension View {
    func reportWidth<Key: PreferenceKey>(to key: Key.Type) -> some View where Key.Value == CGFloat {
        background {
            GeometryReader { proxy in
                Color.clear.preference(key: key, value: proxy.size.width)
            }
        }
    }
}
```

`GeometryReader`는 제안받은 공간을 전부 차지한다. 라벨을 `GeometryReader`로 직접 감싸면 라벨이 가로로 끝까지 늘어나 버린다. 배경에 두면 배경은 원래 뷰와 같은 크기를 제안받으므로, 레이아웃은 그대로 두고 크기만 읽을 수 있다. 안에 둔 `Color.clear`는 화면에 아무것도 그리지 않고 `preference`를 붙이는 자리 역할만 한다.

## 부모에서 받아 다시 내려 주기

부모는 `onPreferenceChange`로 합쳐진 값을 받아 `@State`에 넣고, 그 값을 각 줄의 라벨 `frame`으로 내려 준다.

```swift
struct LabeledRows<Key: PreferenceKey>: View where Key.Value == CGFloat {
    let title: String
    let fields: [Field]
    @State private var labelWidth: CGFloat? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title).font(.headline)
            ForEach(fields) { field in
                HStack(alignment: .firstTextBaseline, spacing: 12) {
                    Text(field.label)
                        .foregroundStyle(.secondary)
                        .fixedSize()                    // 1. 글자 본래 너비로
                        .reportWidth(to: Key.self)      // 2. 그 너비를 올린다
                        .frame(width: labelWidth, alignment: .leading)  // 3. 받은 너비로 맞춘다
                    Text(field.value)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
            }
        }
        .onPreferenceChange(Key.self) { width in
            labelWidth = width
        }
    }
}
```

`labelWidth`가 `nil`인 첫 계산에서 `frame(width: nil)`은 너비를 바꾸지 않는다. 라벨은 자기 너비대로 그려지고, 그 너비가 올라가 합쳐진다.

1. **측정** 각 라벨이 `fixedSize()`로 본래 너비를 갖고, 배경의 `GeometryReader`가 그 너비를 `preference`로 올린다
2. **합치기** SwiftUI가 `reduce`로 형제들의 값을 합친다. `max`이므로 가장 넓은 라벨의 너비가 남는다
3. **전달** 합친 값이 이전과 다르면 `onPreferenceChange`가 불린다
4. **상태 변경** `labelWidth`가 바뀌어 `body`가 다시 계산되고, 모든 라벨에 같은 `frame`이 씌워진다
5. **다시 측정** `fixedSize()` 뒤에서 쟀으므로 올라가는 값은 1단계와 같다
6. **값이 같은가?**
   - 같다: `onPreferenceChange`가 다시 불리지 않고 갱신이 멈춘다
   - 다르다: 3단계로 돌아간다
{: .logic-flow data-title="라벨 너비가 정해지기까지"}

`onPreferenceChange`가 `Equatable` 값만 받는 이유가 6단계다. 값이 같은지 비교해 같으면 부르지 않아야 갱신이 끝난다. 거꾸로 말하면, 올라가는 값이 `labelWidth`에 따라 계속 바뀌도록 만들면 갱신이 멈추지 않는다.

{: .note }
현재 Apple 문서의 선언은 `nonisolated func onPreferenceChange<K>(_ key: K.Type = K.self, perform action: @escaping (K.Value) -> Void) -> some View`다. 액션 클로저는 `@Sendable`이 아니므로 뷰의 `body` 안에서 만든 클로저로 `@State`를 바로 바꿀 수 있다.

## 다섯 가지 방식을 나란히 렌더링한다

`ComparisonSheet`는 같은 데이터를 다섯 방식으로 그린다.

| 이름 | `PreferenceKey` | 측정 위치 |
| --- | --- | --- |
| A. 맞추지 않음 | 쓰지 않음 | 없음 |
| B. 최댓값, frame 앞에서 측정 | `MaxWidthKey` | `fixedSize()` 뒤, `frame` 앞 |
| C. 마지막 값으로 덮어쓰기 | `LastWidthKey` | B와 같음 |
| D. frame 뒤에서 측정 | `MaxWidthKey` | `frame` 뒤 |
| E. Grid | 쓰지 않음 | 없음 |
{: .compare}

`main.swift`는 `ImageRenderer` 하나로 세 번 렌더링한다. 처음 한 번, 메인 실행 루프를 0.3초 돌린 뒤 한 번, 라벨을 짧은 문구("메일", "전화", "가입")로 바꾸고 한 번 더 그린다. `ImageRenderer`는 Apple 문서대로 텍스트, 도형, 이미지처럼 SwiftUI가 직접 그리는 뷰만 그리므로, 이 비교 화면은 입력칸 대신 `Text`로 값을 보여 준다.

<!-- RUN-ON-MAC: `./render` 터미널 출력 전체를 ```text 코드 블록으로 붙인다 -->

<!-- RUN-ON-MAC: 1-first-pass.png와 2-settled.png를 assets/images/swiftui/preference-key/에 복사하고, 두 이미지를 나란히 넣는다(예: ![처음 렌더링](/assets/images/swiftui/preference-key/1-first-pass.png) ![실행 루프 뒤](/assets/images/swiftui/preference-key/2-settled.png)). 첫 장에서 B·C·D가 이미 맞춰져 있는지, 두 번째 장에서야 맞춰지는지 한 줄로 적는다 -->

### C: reduce가 앞의 값을 버리면

```swift
struct LastWidthKey: PreferenceKey {
    static let defaultValue: CGFloat = 0
    static func reduce(value: inout CGFloat, nextValue: () -> CGFloat) {
        value = nextValue()
    }
}
```

`reduce`는 형제의 값을 하나씩 합칠 때마다 불린다. 이렇게 쓰면 앞의 값은 버려지고, 뷰 트리에서 마지막 라벨인 "가입일"의 너비만 남는다. 라벨 열은 "가입일" 너비로 정해지고, 그보다 긴 "이메일 주소"는 `fixedSize()` 때문에 줄어들지 않으므로 정해진 열보다 넓다. 위 렌더링의 C에서 이 줄이 어떻게 그려졌는지 확인한다. `reduce`의 본문을 비워 두면 반대로 첫 값만 남는다.

### D: frame 뒤에서 재면 넓어지기만 한다

D는 B와 수정자 순서 하나만 다르다.

```swift
Text(field.label)
    .fixedSize()
    .frame(width: labelWidth, alignment: .leading)
    .reportWidth(to: Key.self)          // frame이 씌워진 뒤의 너비를 잰다
```

처음에는 `labelWidth`가 `nil`이라 B와 같은 값이 올라가고, 결과도 B와 같아 보인다. 문제는 라벨이 짧아질 때다. 라벨이 바뀌어도 측정하는 대상은 이미 넓게 고정된 `frame`이므로, 올라가는 값은 예전 최댓값 그대로다. 값이 바뀌지 않으니 `onPreferenceChange`도 불리지 않는다. 라벨 열은 한번 넓어지면 줄어들지 않는다.

<!-- RUN-ON-MAC: 3-short-labels.png를 같은 폴더에 복사해 넣고, B와 D의 라벨 열 너비가 어떻게 다른지, 그리고 ./render 로그에서 "== 3" 이후 B와 D의 onPreferenceChange 줄이 각각 찍혔는지 한 줄로 적는다 -->

화면 회전, 언어 변경, 글자 크기 축소처럼 라벨이 좁아지는 일은 앱에서 흔하다. 측정은 항상 **값을 결정하는 수정자보다 앞**, 즉 자식 자신의 크기에서 한다.

## 입력 화면에 붙이기

`EqualWidthPreview.swift`의 `EditableProfileForm`은 같은 방법으로 라벨 열을 맞추고 오른쪽을 `TextField`로 채운다. 새 iOS 앱 타깃에 `EqualWidthLabels.swift`와 이 파일을 넣고 Preview로 본다. `main.swift`는 macOS 렌더링 전용이므로 앱 타깃에 넣지 않는다.

```swift
private func row(_ label: String, text: Binding<String>) -> some View {
    HStack(alignment: .firstTextBaseline, spacing: 12) {
        Text(label)
            .foregroundStyle(.secondary)
            .fixedSize()
            .reportWidth(to: MaxWidthKey.self)
            .frame(width: labelWidth, alignment: .leading)
        TextField(label, text: text)
            .textFieldStyle(.roundedBorder)
    }
}
```

<!-- RUN-ON-MAC: Xcode Preview의 "입력 화면"과 "입력 화면, 큰 글자" 두 장을 캡처해 assets/images/swiftui/preference-key/에 넣고 이미지로 붙인다. 큰 글자에서 입력칸이 얼마나 좁아지는지 한 줄로 적는다 -->

라벨 열을 맞추면 가장 긴 라벨이 입력칸의 너비를 정한다. 아주 큰 글자 크기에서는 라벨 열이 화면 절반 가까이 차지할 수 있다. 그럴 때는 너비를 맞추는 대신 라벨을 입력칸 위로 올리는 편이 읽기 쉽다. `ViewThatFits`나 `dynamicTypeSize` 환경 값으로 배치를 바꾸는 방법은 [글자 크기와 VoiceOver 지원하기](/swiftui/dynamic-type-accessibility/)에서 다뤘다.

### Form 안에서는 확인하고 쓴다

설정 화면은 `Form`으로 만드는 경우가 많다. `Form`과 `List`는 행을 필요할 때 만들어 재사용하는 목록이다. 행 안에서 올린 값이 `Form` 바깥의 조상까지 전달되는지는 같은 코드로 확인해야 한다. `FormPreferenceCheck`는 `Form` 행의 라벨에서 너비를 올리고, `Form` 바깥 위쪽에 받은 값을 출력한다.

<!-- RUN-ON-MAC: Preview "Form 안에서"를 iPhone 시뮬레이터 또는 Preview로 띄워 맨 위의 "Form 밖에서 받은 너비" 값이 0.0인지 실제 라벨 너비인지 적는다. 가능하면 Xcode·iOS 버전과 함께 캡처를 붙인다 -->

`Form`은 행의 배치를 플랫폼의 폼 스타일에 맡기고, `LabeledContent`로 라벨과 값을 넘기면 그 스타일이 둘을 배치한다. 라벨 너비를 직접 맞추는 코드는 `ScrollView`와 `VStack`으로 직접 배치하는 화면에서 쓴다.

## Grid로 충분한 경우

같은 컨테이너 안에 줄들이 모여 있다면 `PreferenceKey`가 필요 없다. iOS 16과 macOS 13부터 있는 `Grid`는 같은 열의 셀들을 가장 넓은 셀에 맞춰 배치한다.

```swift
Grid(alignment: .leadingFirstTextBaseline, horizontalSpacing: 12, verticalSpacing: 8) {
    ForEach(fields) { field in
        GridRow {
            Text(field.label)
                .foregroundStyle(.secondary)
            Text(field.value)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
    }
}
```

비교 화면의 E가 이 코드다. 상태도, 측정도, 두 번째 레이아웃 계산도 없다. 라벨이 짧아지면 열도 같이 좁아진다. Apple 문서는 `Grid`가 행과 열을 한 번에 만들어 셀에 정렬과 간격을 적용한다고 설명한다. 행마다 따로 계산하는 `HStack` 묶음과 다른 점이다.

`PreferenceKey`가 필요한 것은 줄들이 하나의 컨테이너에 모이지 않을 때다. 라벨이 서로 다른 섹션이나 카드에 흩어져 있거나, 재사용 컴포넌트 안쪽 깊은 곳에 있어 `GridRow`의 직계 자식으로 둘 수 없는 경우다. 측정과 배치를 한 번의 레이아웃 계산으로 끝내고 싶다면 [Layout 프로토콜로 직접 만드는 방법](/swiftui/custom-layout/)도 있다.

## 뷰 하나의 크기만 필요하면 onGeometryChange

여러 자식의 값을 합칠 필요 없이 **뷰 하나**의 크기 변화만 알면 되는 경우도 있다. 헤더 높이에 맞춰 다른 뷰의 여백을 정하는 경우가 그렇다. 이때는 `onGeometryChange`가 짧다.

```swift
@State private var headerHeight: CGFloat = 0

HeaderView()
    .onGeometryChange(for: CGFloat.self) { proxy in
        proxy.size.height
    } action: { height in
        headerHeight = height
    }
```

Apple 문서의 선언에서 첫 번째 클로저는 `@Sendable (GeometryProxy) -> T`이고, `T`는 `Equatable`이자 `Sendable`이어야 한다. 문서는 `action`이 변환한 값이 바뀔 때마다 불린다고 설명한다. 스크롤 중처럼 크기와 위치가 자주 바뀌는 곳에서도 필요한 값만 골라 받으라는 뜻이다. 문서에 표시된 최소 버전은 iOS 16, macOS 13이다.

| 필요한 것 | 고를 도구 |
| --- | --- |
| 같은 컨테이너 안 여러 줄의 열 맞추기 | `Grid` |
| 흩어진 여러 자손의 값을 하나로 합쳐 조상이 쓰기 | `PreferenceKey` |
| 뷰 하나의 크기·위치 변화를 그 뷰 바깥 상태에 반영 | `onGeometryChange` |
| 측정과 배치를 한 번의 레이아웃 계산으로 | `Layout` 프로토콜 |
{: .compare}

## 흔한 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| `reduce`에서 `value = nextValue()` | 마지막 자손의 값만 남는다 | `max`, 배열 덧붙이기처럼 앞의 값을 보존하는 합치기를 쓴다 |
| `frame`을 씌운 뒤에 측정 | 측정값이 내려 준 값과 같아져 다시는 줄지 않는다 | `fixedSize()` 뒤, `frame` 앞에서 잰다 |
| 측정할 뷰를 `GeometryReader`로 직접 감싼다 | `GeometryReader`가 공간을 다 차지해 레이아웃이 바뀐다 | `background` 안에 `GeometryReader`를 둔다 |
| 받은 값으로 측정 대상의 크기를 바꾼다 | 값이 계속 달라져 갱신이 멈추지 않는다 | 측정 대상과 바뀌는 대상을 분리한다 |
| `defaultValue`를 합치기 결과에 영향을 주는 값으로 정한다 | `max`의 기본값을 100으로 두면 라벨이 짧아도 100 아래로 내려가지 않는다 | 합치기의 항등원(최댓값이면 0, 배열이면 빈 배열)을 쓴다 |
| 한 컨테이너 안의 열 맞추기에 `PreferenceKey`부터 쓴다 | 상태와 두 번째 레이아웃 계산이 생긴다 | `Grid`로 되는지 먼저 본다 |
{: .compare}

## 정리

- `PreferenceKey`는 자손이 계산한 값을 조상에게 올리는 통로다. 여러 자손의 값은 `reduce`로 뷰 트리 순서대로 합쳐진다.
- 크기는 배경의 `GeometryReader`로 재고, 부모는 `onPreferenceChange`로 받아 `@State`에 넣은 뒤 다시 내려 준다. 값이 같아지면 갱신이 멈춘다.
- 측정은 값을 결정하는 `frame`보다 앞에서 한다. 뒤에서 재면 넓어지기만 하고 줄지 않는다.
- 한 컨테이너 안의 열 맞추기는 `Grid`로 충분하다. 뷰 하나의 크기만 필요하면 `onGeometryChange`가 짧다.
{: .summary}

## 참고

- [Apple: PreferenceKey](https://developer.apple.com/documentation/swiftui/preferencekey)
- [Apple: PreferenceKey.reduce(value:nextValue:)](https://developer.apple.com/documentation/swiftui/preferencekey/reduce(value:nextvalue:))
- [Apple: View.onPreferenceChange(_:perform:)](https://developer.apple.com/documentation/swiftui/view/onpreferencechange(_:perform:))
- [Apple: View.onGeometryChange(for:of:action:)](https://developer.apple.com/documentation/swiftui/view/ongeometrychange(for:of:action:))
- [Apple: Grid](https://developer.apple.com/documentation/swiftui/grid)
- [Apple: ImageRenderer](https://developer.apple.com/documentation/swiftui/imagerenderer)
- [WWDC22: Compose custom layouts with SwiftUI](https://developer.apple.com/videos/play/wwdc2022/10056/)
- [WWDC19: Building Custom Views with SwiftUI](https://developer.apple.com/videos/play/wwdc2019/237/)
