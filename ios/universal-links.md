---
title: "Universal Links로 iOS 앱의 글 열기"
description: "Associated Domains와 AASA 파일을 연결하고, Swift에서 Universal Link의 호스트와 경로를 검사해 글 번호를 읽습니다."
parent: iOS
study_group: storage-network
nav_order: 8
permalink: /ios/universal-links/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [iOS, Swift, SwiftUI, Universal-Links]
---

# Universal Links로 iOS 앱의 글 열기
{: .no_toc }

{% include article-toc.md %}

누군가 메모 앱에서 `https://notes.example.com/articles/42`를 누른다고 하자. 웹사이트와 연결된 앱이 설치되어 있고 시스템이 링크를 앱에 넘기면, 앱은 42번 글을 열 수 있다. 앱이 설치되어 있지 않으면 기본 브라우저에서 같은 링크를 연다. 이런 링크를 **Universal Link**라고 한다.

웹사이트에는 연결을 허락할 앱과 URL 경로를 적는다. 앱에는 연결할 도메인을 등록하고, 받은 URL을 어느 화면으로 보낼지 정한다. 먼저 Swift에서 주소를 확인하는 코드를 실행해 보자.

1. **링크 누르기** 메모 앱에서 `https://notes.example.com/articles/42`를 누른다
2. **연결된 앱이 설치되어 있나?**
   - 예: 시스템이 링크를 앱에 넘긴다
   - 아니오: 기본 브라우저에서 같은 링크를 연다
3. **앱이 URL 확인** 받은 URL을 어느 화면으로 보낼지 정한다
4. **글 열기** 앱이 42번 글을 연다
{: .logic-flow data-title="Universal Link를 눌렀을 때의 흐름"}

## Swift에서 글 번호를 읽기

예제 앱은 `notes.example.com`의 `/articles/숫자` 경로만 처리한다. `URLComponents`는 전체 주소를 호스트, 경로, 쿼리 같은 부분으로 나눠 준다. 예제의 규칙은 HTTPS, 지정한 호스트, 양의 정수 ID다. 쿼리와 프래그먼트는 이 화면에서 쓰지 않으므로 거절한다.

`ArticleLink.swift`를 만든다.

```swift
import Foundation

enum ArticleLink {
	static func id(from url: URL) -> Int? {
		guard let parts = URLComponents(url: url, resolvingAgainstBaseURL: false),
		      parts.scheme?.lowercased() == "https",
		      parts.host?.lowercased() == "notes.example.com",
		      parts.user == nil, parts.password == nil, parts.port == nil,
		      parts.query == nil, parts.fragment == nil else {
			return nil
		}

		let prefix = "/articles/"
		guard parts.percentEncodedPath.hasPrefix(prefix) else { return nil }
		let rawID = parts.percentEncodedPath.dropFirst(prefix.count)
		guard !rawID.isEmpty,
		      rawID.utf8.allSatisfy({ (48...57).contains($0) }),
		      let articleID = Int(rawID), articleID > 0 else {
			return nil
		}
		return articleID
	}
}
```

`percentEncodedPath`는 `%2F`처럼 인코딩된 문자를 원래 문자열에 가깝게 유지한다. 이 예제는 경로에서 ID에 해당하는 부분을 꺼내 숫자 바이트만 있는지 본다. 그래서 `42%2F7`은 한 글의 ID로 들어오지 않는다. 숫자가 너무 커서 `Int`로 바꿀 수 없어도 `nil`을 돌려준다.

`id(from:)`이 주소를 확인하는 순서는 이렇다.

1. **주소 나누기** `URLComponents`가 주소를 호스트, 경로, 쿼리 같은 부분으로 나눈다
2. **HTTPS이고 호스트가 `notes.example.com`인가?** 사용자, 암호, 포트, 쿼리, 프래그먼트도 없어야 한다
   - 아니오: `nil`을 돌려준다
   - 예: 다음 단계로
3. **경로가 `/articles/`로 시작하나?**
   - 아니오: `nil`을 돌려준다
   - 예: 뒷부분을 ID로 꺼낸다
4. **숫자 바이트만 있고 양의 `Int`로 바뀌나?**
   - 아니오: `42%2F7`, `0`, 너무 큰 숫자는 `nil`이 된다
   - 예: 다음 단계로
5. **결과** 글 번호를 돌려준다
{: .logic-flow data-title="ArticleLink.id(from:)이 글 번호를 읽는 흐름"}

옆에 `main.swift`를 만든다.

```swift
import Foundation

let cases: [(String, Int?)] = [
	("https://notes.example.com/articles/42", 42),
	("https://notes.example.com/articles/0", nil),
	("https://notes.example.com/articles/42%2F7", nil),
	("https://notes.example.com/articles/42?next=7", nil),
	("https://other.example.com/articles/42", nil)
]

for (text, expected) in cases {
	let actual = URL(string: text).flatMap(ArticleLink.id(from:))
	precondition(actual == expected)
	print("\(text) → \(actual.map(String.init) ?? "거절")")
}
```

Swift 6.4.2에서 다음 명령으로 실행했다.

```sh
swiftc ArticleLink.swift main.swift -o route-check
./route-check
```

```text
https://notes.example.com/articles/42 → 42
https://notes.example.com/articles/0 → 거절
https://notes.example.com/articles/42%2F7 → 거절
https://notes.example.com/articles/42?next=7 → 거절
https://other.example.com/articles/42 → 거절
```

{: .warning }
경로 검사는 글 번호를 읽는 단계다. 로그인한 사용자에게 그 글을 보여 줘도 되는지는 서버에서 확인한다.

## 앱과 사이트를 연결하기

다음 단계의 `notes.example.com`과 `ABCDE12345.com.example.notes`는 예제 값이다. 실제 연결에는 직접 운영하는 HTTPS 도메인과 서명한 앱의 식별자를 넣는다.

1. Xcode에서 앱 타깃의 **Signing & Capabilities**에 **Associated Domains**를 추가한다.
2. **Associated Domains** 목록에 `applinks:notes.example.com`을 넣는다. 값에 `https://`나 경로를 붙이지 않는다.
3. 서버의 `https://notes.example.com/.well-known/apple-app-site-association`에서 아래 JSON을 제공한다. 파일 이름 끝에 `.json`을 붙이지 않는다. 이 주소는 리디렉션 없이 HTTPS로 응답하도록 설정한다.
{: .steps}

```json
{
  "applinks": {
    "details": [{
      "appIDs": ["ABCDE12345.com.example.notes"],
      "components": [
        { "/": "/articles/*" }
      ]
    }]
  }
}
```

`appIDs` 항목은 앱의 App ID Prefix와 번들 식별자를 마침표로 연결한 값이다. 앱의 서명 정보에서 `application-identifier`를 확인한다. `components`의 `/articles/*`는 iOS가 앱을 열 수 있는 경로 범위다. 범위 안의 경로를 받더라도 예제 코드는 글 번호를 다시 검사한다.

## SwiftUI에서 받은 주소 처리하기

`ArticleLink.swift`를 앱 타깃에 추가한다. 루트 화면에서 `onOpenURL`로 받은 주소를 파서에 넘긴다. 예제 화면은 읽은 번호를 표시한다. 실제 앱에서는 정상 ID를 받았을 때 해당 글 화면을 연다.

```swift
import SwiftUI

struct ArticleLinkView: View {
	@State private var articleID: Int?

	var body: some View {
		Group {
			if let articleID {
				Text("글 번호 \(articleID)")
			} else {
				Text("글 목록")
			}
		}
		.onOpenURL { url in
			guard let id = ArticleLink.id(from: url) else { return }
			articleID = id
		}
	}
}
```

예제의 URL 분기 다섯 건은 macOS에서 실행했다. SwiftUI 연결 코드는 iOS 시뮬레이터 SDK로 타입을 검사했다. 서명된 앱을 예제 도메인에 연결해 기기에서 여는 과정은 실행 범위에 포함하지 않았다.

## 링크가 앱을 열지 않을 때

실제 설정을 적용했다면 메모 앱에 링크를 붙여 넣고 길게 눌러 앱으로 여는 선택지가 나타나는지 확인한다. AASA 파일 응답이 HTTPS에서 200인지, 다른 URL로 리디렉션되지 않는지, JSON의 앱 식별자가 서명 정보와 같은지 살핀다. iOS 14 이상에서는 Apple CDN을 통해 연결 파일을 가져오므로, 서버의 파일을 고친 직후에는 기기가 이전 데이터를 볼 수 있다.

Safari에서 같은 도메인의 링크를 눌렀을 때는 Safari가 그대로 페이지를 열 수 있다. 이 경우에도 메모 앱의 링크를 눌러 결과를 비교한다. [Apple의 Universal Links 디버깅 안내](https://developer.apple.com/documentation/technotes/tn3155-debugging-universal-links)

## 정리

앱의 Associated Domains는 연결할 사이트를 적는다. 사이트의 AASA 파일은 연결을 허용할 앱과 경로를 적는다. 앱은 시스템에서 URL을 받은 다음, 화면에 필요한 호스트와 ID를 확인한다. [Swift Testing]({{ '/ios/swift-testing/' | relative_url }})의 매개변수화 테스트를 쓰면 경로 예제를 표처럼 모아 하나씩 실행할 수 있다.

## 참고

- [Apple, Supporting associated domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains)
- [Apple, Allowing apps and websites to link to your content](https://developer.apple.com/documentation/xcode/allowing-apps-and-websites-to-link-to-your-content)
- [Apple, SwiftUI onOpenURL](https://developer.apple.com/documentation/swiftui/view/onopenurl(perform:))
