---
title: "Auto Layout 우선순위를 실제 너비와 제약 검사로 이해하기"
parent: "iOS"
study_group: screens
nav_order: 1
permalink: /ios/auto-layout/
last_modified_at: 2026-12-04
seo:
  type: BlogPosting
date: 2026-11-01
description: "UILabel과 UITextField의 완성된 제약 예제로 Hugging·Compression Resistance를 측정하고, 모호한 레이아웃과 필수 제약 충돌을 시뮬레이터 테스트로 구분합니다."
first_written: 2026-11-01
last_modified_date: 2026-12-04
tags: [iOS, UIKit, Auto-Layout, Xcode]
---

# Auto Layout 우선순위를 실제 너비와 제약 검사로 이해하기
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/afb89c72-6a89-4bac-9088-1c038c363783/artifact/7d671631-5cae-43d6-8ea8-89a5d6be3289" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 25분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

{: .note }
2021년 4월에 쓰다 만 초안을 2026년 11월에 새로 써서 처음 공개했다.

이름 레이블 옆의 입력창을 화면 너비에 맞춰 늘리고 싶다. 너비를 각각 고정하면 화면이 좁아질 때 깨지고, 두 뷰를 같은 우선순위로 두면 어느 쪽을 늘릴지 의도가 불분명하다. Auto Layout에서는 뷰 사이의 관계와 콘텐츠가 유지하려는 크기를 함께 정한다.

이 글은 레이블과 입력창을 한 행에 놓고, 너비와 글꼴 크기를 바꿔 실제 프레임을 확인한다. 마지막에는 제약이 부족한 경우와 서로 충돌하는 경우를 따로 만든다. 추상적인 ‘늘어나려는 힘’ 대신 어떤 부등식이 어느 우선순위로 적용되는지 읽는 것이 목적이다.

## 같은 예제를 시뮬레이터에서 실행한다

[UIKitMechanics 전체 소스 다운로드](/assets/examples/ios/uikit-mechanics.zip)를 풀고 `uikit-mechanics`에서 실행한다. Xcode 27.2, Swift 6.4.2, XcodeGen 2.49.0과 iOS 27.2 iPhone 18 Pro Max 시뮬레이터에서 확인했다. 최소 배포 대상은 iOS 18이다.

```bash
xcodegen generate
xcodebuild test -project UIKitMechanics.xcodeproj -scheme UIKitMechanics \
  -destination 'platform=iOS Simulator,name=iPhone 18 Pro Max' \
  -derivedDataPath build -parallel-testing-enabled NO
```

설치된 시뮬레이터 이름이 다르면 `xcrun simctl list devices available`에서 확인해 바꾼다. 앱 홈의 ‘우선순위 실습 열기’에서도 같은 행을 볼 수 있다. 테스트는 화면의 크기를 고정해 계산 결과를 검사한다. 같은 앱의 화면 전환 코드는 [Coordinator 글](/ios/coordinator/)에서 설명한다.

## 콘텐츠의 자연스러운 크기를 제약으로 읽는다

`UILabel`의 `intrinsicContentSize`는 텍스트와 글꼴에 맞는 크기다. 일반적인 `UIView`처럼 자체 콘텐츠가 없는 뷰에는 이 크기가 없다. Auto Layout은 콘텐츠 크기가 있는 뷰의 가로·세로 축에 다음 의도를 반영한다.

| 우선순위 | 가로축에서 나타내는 의도 | 예제 설정 |
| --- | --- | --- |
| Content Hugging | 너비가 자연스러운 크기보다 커지지 않게 한다 | 레이블 251, 입력창 250 |
| Compression Resistance | 너비가 자연스러운 크기보다 작아지지 않게 한다 | 레이블 751, 입력창 750 |
{: .compare}

레이블의 자연스러운 너비가 `I`이면 Hugging은 `width ≤ I`, Compression Resistance는 `width ≥ I`라는 형태로 이해할 수 있다. 여기서 `I`는 고정 숫자가 아니라 텍스트·글꼴이 달라지면 다시 정해지는 값이다.

251과 250을 ‘거의 같은 힘’으로 합산하지 않는다. 높은 우선순위의 관계를 먼저 지킬 수 있도록 낮은 우선순위의 관계를 양보하게 하는 순서다. 세부 solver 알고리즘을 가정하지 않아도 이 계약으로 레이아웃 의도를 설명할 수 있다.

## 완성된 행의 제약을 만든다

다음은 실행 소스 `PriorityRow.swift`의 뷰다. 파일 아래의 `LayoutViewController`는 이 행을 safe area의 너비에 맞춰 놓는다.

```swift
import UIKit

final class PriorityRow: UIView {
	let label = UILabel()
	let field = UITextField()

	init(fontSize: CGFloat = 17) {
		super.init(frame: .zero)
		label.text = "이름"
		label.font = .systemFont(ofSize: fontSize)
		field.text = "yep"
		field.font = .systemFont(ofSize: fontSize)
		field.borderStyle = .roundedRect
		label.setContentHuggingPriority(.init(251), for: .horizontal)
		field.setContentHuggingPriority(.init(250), for: .horizontal)
		label.setContentCompressionResistancePriority(.init(751), for: .horizontal)
		field.setContentCompressionResistancePriority(.init(750), for: .horizontal)
		for child in [label, field] {
			child.translatesAutoresizingMaskIntoConstraints = false
			addSubview(child)
		}
		NSLayoutConstraint.activate([
			label.leadingAnchor.constraint(equalTo: leadingAnchor, constant: 16),
			field.leadingAnchor.constraint(equalTo: label.trailingAnchor, constant: 8),
			field.trailingAnchor.constraint(equalTo: trailingAnchor, constant: -16),
			label.firstBaselineAnchor.constraint(equalTo: field.firstBaselineAnchor),
			field.centerYAnchor.constraint(equalTo: centerYAnchor),
			field.widthAnchor.constraint(greaterThanOrEqualToConstant: 0)
		])
	}

	required init?(coder: NSCoder) { fatalError("init(coder:) is not used") }
}

```

이 행에서 수평 관계는 다음과 같다.

```text
행의 왼쪽 + 16 = 레이블의 왼쪽
레이블의 오른쪽 + 8 = 입력창의 왼쪽
입력창의 오른쪽 + 16 = 행의 오른쪽
레이블 너비 + 입력창 너비 = 행 너비 - 40
```

각 뷰에 너비를 고정하지 않는다. 여분은 Hugging이 낮은 입력창에 배정되도록 했고, 공간이 부족하면 Compression Resistance가 낮은 입력창부터 줄어들게 했다. 입력창의 음수 너비를 허용하지 않도록 별도의 필수 하한도 둔다.

1. **필수 관계** 여백 16·8·16을 지키면 레이블 너비 + 입력창 너비 = 행 너비 - 40이다
2. **자연스러운 너비보다 공간이 남나?**
   - 예: Hugging이 낮은 입력창(250)이 여분을 받는다. 레이블(251)은 자연스러운 너비에 머문다
   - 아니오: Compression Resistance가 낮은 입력창(750)부터 줄어든다. 레이블(751)은 보존된다
3. **하한** 입력창 너비는 필수 제약 `≥ 0` 아래로 내려가지 않는다
{: .logic-flow data-title="행 너비를 두 뷰에 나누는 흐름"}

`translatesAutoresizingMaskIntoConstraints = false`는 이 두 뷰의 autoresizing mask에서 자동 제약을 만들지 않게 한다. 코드로 활성화하는 제약과 자동 생성 제약이 서로 다른 배치를 요구하는 문제를 피한다.

세로축에서는 입력창의 중앙을 행의 중앙에 놓고, 레이블과 입력창의 `firstBaselineAnchor`를 맞춘다. 두 뷰를 각각 `centerY`만 맞추는 것과 달리 글자가 놓이는 기준선을 연결한다. 예제는 콘텐츠 높이를 강제로 늘리거나 압축하지 않는다.

## 넓은 행, 좁은 행, 큰 글꼴을 비교한다

`testLayoutAtWideNarrowAndLargeFontSizes`는 `PriorityRow`의 프레임을 지정하고 `layoutIfNeeded()`를 호출한다. 실제로 얻은 값이다.

```text
LAYOUT width=320 font=17 label=29.67 field=250.33
LAYOUT width=80 font=17 label=29.67 field=10.33
LAYOUT width=320 font=34 label=59.00 field=221.00
```

{% include viz/bars.html title="입력창 너비" data="행 320 글꼴 17:250.33|행 80 글꼴 17:10.33|행 320 글꼴 34:221.00" unit="pt" note="testLayoutAtWideNarrowAndLargeFontSizes에서 얻은 값이다. 레이블 너비는 29.67, 29.67, 59.00이었다." %}

테스트는 출력 외에도 레이블 너비가 그 실행의 `intrinsicContentSize.width`와 같은지, 입력창의 오른쪽이 행의 오른쪽에서 16만큼 떨어져 있는지, 행과 두 자식의 레이아웃이 모호하지 않은지 검사했다.

넓은 행에서는 입력창이 남는 너비를 받는다. 좁은 행에서는 입력창이 자연스러운 크기보다 작아진다. 레이블의 높은 압축 저항을 먼저 보존했기 때문이다. 큰 글꼴에서는 레이블의 자연스러운 너비가 커져 입력창에 남는 공간이 줄어든다.

이 숫자는 이 텍스트·폰트·런타임에서 측정한 값이다. 다른 언어나 글꼴에서도 같은 포인트 너비가 나온다는 뜻은 아니다. 제품 테스트에서는 숫자 하나를 고정하기보다 보존할 뷰와 여백, 줄바꿈 조건을 검사한다.

{: .note }
큰 글꼴 테스트는 `fontSize: 34`를 명시해서 실행했다. 시스템의 접근성 글자 크기를 바꾸는 Dynamic Type UI 테스트는 아니다. 실제 설정 변화에 대응하려면 텍스트 스타일·`UIFontMetrics`·`adjustsFontForContentSizeCategory`와 좁은 공간에서 세로 배치로 전환할 조건까지 검토해야 한다. 우선순위만 높여 모든 텍스트를 무조건 유지할 수는 없다.

## 모호한 배치와 만족할 수 없는 배치는 다르다

**모호한 레이아웃(ambiguous layout)**은 조건을 만족하는 결과가 여러 개 남는 경우다. 테스트에서 일반 `UIView`의 왼쪽·위쪽·높이만 지정하고 너비를 정하지 않자 `hasAmbiguousLayout`이 `true`였다. 일반 `UIView`에는 콘텐츠가 결정하는 너비도 없었다.

너비를 100으로 지정한 뒤에는 모호함이 사라졌다. 같은 뷰에 너비 200이라는 필수 제약을 추가하면 이번에는 두 조건을 동시에 만족할 수 없다. 이것이 **충돌하는 레이아웃(unsatisfiable layout)**이다.

테스트는 두 제약의 `identifier`를 `width-is-100`, `width-is-200`으로 지정하고 둘 다 활성화한다. 이때 두 객체의 `isActive`가 `true`이고 계산된 너비는 두 값 중 하나인지 검사했다. `width = 100`과 `width = 200`을 동시에 만족할 수는 없으므로 필수 관계 전체가 유지되는 상태는 아니다.

이번 XCTest 로그에서 직접 확인한 경고는 제약이 부족한 앞 단계의 모호함 경고다. 객체 주소와 내부 식별자를 생략하면 다음과 같다.

```text
View has an ambiguous layout.
AMBIGUOUS LAYOUT for UIView.Width
```

이 테스트는 모호함과 서로 상충하는 너비 제약을 의도적으로 만든다. 앱의 정상 화면에는 충돌 제약을 설치하지 않는다. Auto Layout은 제약 하나를 깨고 계속 계산할 수 있지만, 특정 제약이 항상 선택된다고 의존하면 안 된다. 테스트에서도 최종 너비가 100인지 200인지를 정답으로 고정하지 않았다.

또한 두 `NSLayoutConstraint` 객체의 `isActive`는 여전히 `true`였다. solver가 충돌에서 회복하며 제약을 깨는 것과 앱 코드가 `isActive = false`로 해제하는 것은 다르다. 이번 캡처에서 충돌 로그의 구체적인 문구까지는 확인하지 않았다. Apple의 충돌 진단 문서는 solver가 관계를 깨고 로그를 남기는 복구 과정을 설명한다. 콘솔 경고와 `hasAmbiguousLayout`은 서로 다른 문제를 찾는 수단이다.

## 충돌을 발견했을 때 줄이는 순서

1. 로그의 식별자와 축을 보고 서로 모순되는 필수 관계를 찾는다.
2. autoresizing mask에서 생긴 제약이 섞였는지 확인한다.
3. 의도한 고정 크기가 맞는지, 콘텐츠 크기를 양보할 조건이 있는지 확인한다.
4. 어느 관계를 양보할지 제품의 표시 규칙으로 정한 뒤 선택적으로 우선순위를 낮춘다.
5. 긴 문자열, 작은 너비와 큰 글꼴에서 다시 실행한다.
{: .steps}

충돌을 무조건 없애려고 모든 우선순위를 999로 바꾸면 어떤 관계가 양보해야 하는지 설명할 수 없어진다. 개발 중에는 `UIViewAlertForUnsatisfiableConstraints`에 심볼릭 중단점을 걸어 충돌 시점의 호출 경로를 확인할 수 있다. 모호함은 `hasAmbiguousLayout`으로 별도 검사한다.

원하는 배치가 결정된 뒤 간격만 바꿀 때는 기존 제약의 `constant`를 바꾼다. 상태가 바뀔 때마다 같은 관계의 새 제약을 계속 추가하지 않는다. 배치 방식 자체가 가로·세로로 바뀐다면 제약 집합을 명시적으로 교체하거나 스택 뷰 같은 다른 구성을 선택한다.

## 정리

Auto Layout은 뷰 사이의 관계와 콘텐츠 크기를 함께 만족시키려 한다. Hugging은 남는 공간, Compression Resistance는 부족한 공간에서 의도를 표현한다. 우선순위 비교만으로 끝내지 않고, 전체 필수 관계와 실제 프레임을 함께 확인해야 한다.

다음에는 [프레임워크의 링크와 배포](/ios/fix-framework/)에서 빌드 성공과 실행 성공을 다른 검증 단계로 나눠 본다.

## 참고

- [Apple Auto Layout Guide, Intrinsic Content Size와 CHCR](https://developer.apple.com/library/archive/documentation/UserExperience/Conceptual/AutolayoutPG/ViewswithIntrinsicContentSize.html)
- [Apple Auto Layout Guide, Ambiguous Layouts](https://developer.apple.com/library/archive/documentation/UserExperience/Conceptual/AutolayoutPG/AmbiguousLayouts.html)
- [Apple Auto Layout Guide, Unsatisfiable Layouts](https://developer.apple.com/library/archive/documentation/UserExperience/Conceptual/AutolayoutPG/ConflictingLayouts.html)
