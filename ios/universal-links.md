---
title: "Universal Links로 iOS 앱의 글 열기"
description: "Associated Domains와 AASA 파일을 연결하고, Swift에서 Universal Link의 호스트와 경로를 검사해 글 번호를 읽습니다. AASA의 경로·쿼리·제외 규칙과 순서를 검사기로 시험하고, 링크가 열리지 않을 때 서버·CDN·기기를 나눠 확인합니다."
parent: iOS
study_group: storage-network
nav_order: 8
permalink: /ios/universal-links/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-23
last_modified_date: 2026-12-23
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

## AASA 경로 규칙을 미리 시험하기

`components`는 위에서부터 차례로 비교하고 **처음 맞는 규칙이 이긴다.** 규칙 하나는 경로(`/`), 쿼리(`?`), 프래그먼트(`#`)를 모두 만족해야 맞는다. 생략한 항목은 `*`로 보고 무엇이든 맞는다. 와일드카드는 세 가지다.

| 패턴 | 뜻 |
| --- | --- |
| `*` | 0글자 이상 |
| `?` | 정확히 1글자 |
| `?*` | 1글자 이상 |
{: .compare}

여기에 `exclude: true`(맞으면 앱으로 열지 않음), `caseSensitive`(기본 `true`), 쿼리 항목 이름별 패턴을 주는 `"?": { "q": "?*" }` 같은 사전 형식이 더해진다. Apple 문서의 이 규칙을 그대로 옮겨 [aasa_check.py]({{ '/assets/examples/ios/aasa/aasa_check.py' | relative_url }})를 만들었다. 형식 검사와 URL별 판정을 출력한다. Python 3.13.18, 표준 라이브러리만 쓴다([전체 예제](/assets/examples/ios/aasa.zip)).

```sh
python3 aasa_check.py basic.json
```

위 글의 AASA(`/articles/*` 하나)로 판정한 결과다.

```text
https://notes.example.com/articles/42           → 앱으로 연다
https://notes.example.com/articles/             → 앱으로 연다
https://notes.example.com/articles/42/comments  → 앱으로 연다
https://notes.example.com/Articles/42           → 어느 규칙에도 맞지 않음 → 브라우저
https://notes.example.com/articles/42?next=7    → 앱으로 연다
https://notes.example.com/about                 → 어느 규칙에도 맞지 않음 → 브라우저
```

`*`는 `/`도 포함해 0글자 이상과 맞는다. 그래서 `/articles/`(글 번호 없음), `/articles/42/comments`, 쿼리가 붙은 주소까지 앱으로 넘어온다. 앞에서 만든 `ArticleLink.id(from:)`는 이 셋을 모두 거절하므로, 사용자는 앱이 열렸는데 아무 화면도 바뀌지 않는 상태를 보게 된다. AASA 범위를 좁히거나, 앱이 처리하지 못한 주소는 웹 화면으로 보여 주는 대체 경로를 둔다. 반대로 `/Articles/42`는 기본값이 대소문자 구분이라 브라우저로 간다.

규칙을 더 촘촘히 쓴 [ordered.json]({{ '/assets/examples/ios/aasa/ordered.json' | relative_url }})의 결과다.

```text
https://notes.example.com/articles/42                     → 앱으로 연다 ← 글 하나 이상
https://notes.example.com/articles/                       → 어느 규칙에도 맞지 않음 → 브라우저
https://notes.example.com/articles/draft/7                → 앱으로 열지 않음(exclude) ← 초안은 웹에서만
https://notes.example.com/articles/42#no_universal_links  → 앱으로 열지 않음(exclude) ← 프래그먼트로 앱 열기를 끄는 탈출구
https://notes.example.com/search?q=swift&page=2           → 앱으로 연다 ← 검색어가 있는 검색
https://notes.example.com/search?page=2                   → 어느 규칙에도 맞지 않음 → 브라우저
https://notes.example.com/help/faq                        → 앱으로 연다 ← 대소문자 무시
```

`/articles/?*`로 바꾸자 빈 글 번호가 빠졌다. 쿼리 사전은 `q`가 있을 때만 맞고, 다른 쿼리 항목(`page`)이 함께 있어도 상관없다.

가장 흔한 실수는 순서다. 넓은 규칙을 먼저 두고 제외 규칙을 뒤에 쓰면 제외가 동작하지 않는다.

```text
검사: wrong-order.json
  https://notes.example.com/articles/draft/7
      → 앱으로 연다 ← components[0] 넓은 규칙을 먼저 둠
```

예전 형식(`appID`, `paths`)과 새 형식을 섞거나, 팀 ID가 빠진 앱 식별자를 넣거나, 키 이름을 틀리면 형식 검사에서 걸린다. 시스템은 모르는 키를 오류로 알려 주지 않으므로, `excludes`처럼 한 글자 틀린 키는 조용히 무시돼 제외 규칙이 사라진다.

```text
검사: legacy-mix.json
  - details[0]: 예전 형식(appID, paths)이 섞였다
  - details[0]: appIDs 값 'com.example.notes'이 '팀ID.번들ID' 모양이 아니다
  - details[0].components[0]: 모르는 키 ['excludes']
```

{: .note }
이 검사기는 문서에 적힌 규칙을 옮긴 것이라 iOS의 실제 판정과 다를 수 있다. 예를 들어 Apple 기술 노트 TN3155의 `swcutil` 예시는 `/test/*` 규칙으로 `https://example.com/test`가 맞았다고 보여 주는데, 문서 규칙을 글자 그대로 적용한 이 검사기는 `/test`를 `/test/*`와 다르게 본다. 이런 경계 사례는 Mac에서 `sudo swcutil verify -d 도메인 -j 파일 -u URL`로 확인한다.

## 링크가 앱을 열지 않을 때

실제 설정을 적용했다면 메모 앱에 링크를 붙여 넣고 길게 눌러 앱으로 여는 선택지가 나타나는지 확인한다. 그다음 Apple의 [TN3155](https://developer.apple.com/documentation/technotes/tn3155-debugging-universal-links)가 안내하는 순서로 서버와 기기를 나눠 본다.

1. **서버 응답 보기** `curl -v https://도메인/.well-known/apple-app-site-association`으로 상태 코드와 JSON을 본다
2. **301·302가 나오나?**
   - 예: AASA 파일의 리디렉션은 지원되지 않는다. 연결한 도메인과 서브도메인마다 파일을 직접 둔다
3. **403·404가 나오나?**
   - 예: 모든 IP와 모든 User-Agent에서 받을 수 있어야 한다. `curl -A "MyAgent-Bot/*"`처럼 다른 User-Agent로도 확인한다
4. **JSON 형식과 경로 규칙** 위의 검사기나 Mac의 `swcutil verify`로 형식과 URL 판정을 확인한다
5. **기기가 새 파일을 보나?**
   - iOS 14 이상은 Apple CDN이 AASA를 받아 캐시한다. 바로 지울 방법이 없고, 새 파일을 받으려면 앱을 다시 설치한다
   - 개발 중에는 `applinks:notes.example.com?mode=developer`처럼 developer 모드를 붙여 CDN을 거치지 않고 서버에서 직접 받게 할 수 있다. 개발용 프로파일로 서명한 앱과 개발자 모드를 켠 기기에서만 동작한다
{: .logic-flow data-title="Universal Link가 열리지 않을 때 확인하는 순서"}

기기에서도 바로 확인할 수 있다. 설정에서 개발자 모드를 켠 뒤 **설정 > 개발자 > Universal Links**의 Associated Domains Development를 켜고 Diagnostics에 전체 URL을 넣으면, 설치된 앱이 그 링크를 열 수 있는지 알려 준다.

Safari에서 같은 도메인의 링크를 눌렀을 때는 Safari가 그대로 페이지를 열 수 있다. 같은 도메인 안에서의 이동은 페이지 이동으로 처리되기 때문이다. 이 경우에도 메모 앱의 링크를 눌러 결과를 비교한다. 다른 회사의 브라우저가 Universal Link를 지원하는지는 브라우저마다 다르다고 TN3155가 밝힌다.

## 정리

앱의 Associated Domains는 연결할 사이트를 적는다. 사이트의 AASA 파일은 연결을 허용할 앱과 경로를 적는다. 앱은 시스템에서 URL을 받은 다음, 화면에 필요한 호스트와 ID를 확인한다. [Swift Testing]({{ '/ios/swift-testing/' | relative_url }})의 매개변수화 테스트를 쓰면 경로 예제를 표처럼 모아 하나씩 실행할 수 있다.

AASA의 `components`는 위에서부터 처음 맞는 규칙이 이기므로 제외 규칙을 앞에 둔다. `*`는 하위 경로와 빈 값까지 넓게 맞으니, 앱이 처리하지 못하는 주소가 넘어올 때의 화면도 함께 준비한다.

## 참고

- [Apple, Supporting associated domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains)
- [Apple, Allowing apps and websites to link to your content](https://developer.apple.com/documentation/xcode/allowing-apps-and-websites-to-link-to-your-content)
- [Apple, SwiftUI onOpenURL](https://developer.apple.com/documentation/swiftui/view/onopenurl(perform:))
- [Apple, applinks](https://developer.apple.com/documentation/bundleresources/applinks)
- [Apple, applinks.Details.Components](https://developer.apple.com/documentation/bundleresources/applinks/details-swift.dictionary/components-swift.dictionary)
- [Apple, TN3155: Debugging universal links](https://developer.apple.com/documentation/technotes/tn3155-debugging-universal-links)
- [Apple, Associated Domains Entitlement](https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.developer.associated-domains)
