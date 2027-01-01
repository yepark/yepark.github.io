---
title: "DivKit 고급: 이벤트 처리 구조, 패치, 커스텀 뷰와 성능"
description: "DivKit iOS의 이벤트 처리 순서와 트리거·타이머, 패치로 목록 더 불러오기, UIKit 커스텀 뷰, 성능, 버전 호환, 디버깅과 보안을 실행 결과로 설명합니다."
parent: iOS
study_group: screens
nav_order: 4.2
permalink: /ios/divkit-advanced/
date: 2026-12-15
last_modified_at: 2026-12-31
last_modified_date: 2026-12-31
seo:
  type: BlogPosting
tags: [Swift, SwiftUI, DivKit, SDUI]
---

# DivKit 고급: 이벤트 처리 구조, 패치, 커스텀 뷰와 성능
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/e42706db-8ce3-4e4f-ac7b-6753a53cc42c/artifact/78d0ead7-7f77-4f03-b1c3-f330b1265461" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 24분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

[앞 글](/ios/divkit-playground-events/)에서는 JSON 카드를 그리고 버튼 이벤트를 앱으로 보냈다. 이 글은 그 예제에 이어서, DivKit을 실제 화면에 쓸 때 부딪히는 질문을 다룬다. 눌러도 반응이 없으면 어디를 봐야 할까? 목록은 어떻게 더 불러올까? 옛날 앱이 모르는 요소를 받으면 어떻게 될까?

`StudyCard`, `StudyModel`, `StudyUrlHandler`, `StudyActionHandler`는 앞 글에서 만든 것을 그대로 쓴다. **DivKit iOS 33.15.0**, Xcode 27.2, iPhone 18 Pro 시뮬레이터(iOS 27.2)에서 확인했다. "확인했다"고 적은 동작은 작은 테스트를 만들어 실행한 결과다.

## 1. 액션 하나가 지나가는 길

DivKit iOS는 액션을 다음 순서로 처리한다.

```mermaid
flowchart TD
    A[액션] --> E{is_enabled가 참인가}
    E -- 아니오 --> X[끝]
    E -- 예 --> T{typed가 있는가}
    T -- 예 --> T1["DivKit이 처리<br>custom이면 DivCustomActionHandling"]
    T -- 아니오 --> U{"DivKit이 아는<br>div-action:// 명령인가"}
    U -- 예 --> U1[DivKit이 처리]
    U -- 아니오 --> H["앱의 DivUrlHandler"]
```

여기서 세 가지를 알 수 있다.

- `typed`와 `url`을 함께 적으면 `typed`가 먼저다. `typed`를 모르는 오래된 앱을 위해 `url`을 함께 남겨 둘 수 있다.
- `div-action://`으로 시작해도 명령 이름이 틀리면 앱의 `DivUrlHandler`까지 온다. `div-action://set_vairable`을 보내 보니 오류 보고 없이 앱으로 넘어왔다.
- `is_enabled`는 액션마다 실행 직전에 계산한다. 액션이 두 개인데 앞의 것이 변수를 바꾸면 뒤의 조건은 바뀐 값을 본다.

자주 쓰는 명령은 다음과 같다. 왼쪽은 `url`, 오른쪽은 같은 일을 하는 `typed`의 `type`이다.

| `div-action://` 명령 | `typed` | 하는 일 |
| --- | --- | --- |
| `set_variable?name=&value=` | `set_variable` | 변수 값을 바꾼다 |
| `set_state?state_id=` | `set_state` | `state`의 모습을 바꾼다 |
| `timer?id=&action=` | `timer` | 타이머를 시작하거나 멈춘다 |
| `download?url=` | `download` | 패치를 받아 적용한다 |
| `show_tooltip?id=`, `hide_tooltip?id=` | `show_tooltip`, `hide_tooltip` | 말풍선을 보이거나 숨긴다 |
| `scroll_to_start?id=`, `scroll_to_end?id=` | `scroll_to` | 목록을 움직인다 |
| 없음 | `array_insert_value`, `array_remove_value`, `dict_set_value` | 배열과 사전을 고친다 |
| 없음 | `submit` | 변수를 모아 서버로 보낸다 |
| 없음 | `custom` | 앱에 맡긴다 |

### 누가 이벤트를 일으켰는지 구분하기

`DivUrlHandler`의 `handle(_:info:sender:)`는 `info.source`를 함께 준다. 사용자가 누른 것인지(`tap`), 화면에 보여서인지(`visibility`), 트리거나 타이머 때문인지 구분한다. 화면 이동은 `tap`일 때만 허용하면 카드가 뜨자마자 다른 화면으로 넘어가는 사고를 막는다.

```swift
func handle(_ url: URL, info: DivActionInfo, sender: AnyObject?) {
	guard info.source == .tap, url.scheme == "study" else { return }
	onOpen?(url)
}
```

### 모든 이벤트를 한곳에서 기록하기

`DivReporter`를 넣으면 실행된 액션과 오류가 모두 이곳을 지나간다. 분석 기록과 디버깅의 시작점이다.

```swift
import DivKit

final class StudyReporter: DivReporter {
	var onError: ((String) -> Void)?
	private(set) var actionLog: [String] = []

	func reportError(cardId: DivCardID, error: DivError) {
		onError?("[\(cardId.rawValue)] \(error.kind.rawValue) \(error.level): \(error.description)")
	}

	func reportAction(cardId: DivCardID, info: DivActionInfo) {
		actionLog.append("\(info.source):\(info.logId)")
	}
}
```

`reportAction`에는 `log_id`가 함께 온다. `log_id`가 없어도 액션은 실행되지만, 공식 문서는 오래된 클라이언트가 `log_id` 없는 보임 이벤트를 무시한다고 설명한다. 이름을 붙여 두면 기록을 읽기도 쉽다.

## 2. 변수는 어디에 살고 언제 사라질까

변수에는 범위가 있다.

| 범위 | 선언하는 곳 | 볼 수 있는 곳 |
| --- | --- | --- |
| 요소 | 요소의 `variables` | 그 요소와 자식 |
| 카드 | `card.variables` | 카드 전체 |
| 앱 | Swift의 `DivVariableStorage` | 그 저장소를 쓰는 모든 카드 |

앱 변수는 테마나 로그인 여부처럼 여러 카드가 함께 쓰는 값에 알맞다.

```swift
let shared = DivVariableStorage()
shared.put(name: "theme", value: .string("밝게"))

let components = DivKitComponents(
	variablesStorage: DivVariablesStorage(outerStorage: shared)
)

// 나중에 앱이 값을 바꾸면 @{theme}을 읽는 카드가 다시 그려진다.
shared.put(name: "theme", value: .string("어둡게"))
```

앱이 카드 변수 하나를 바꾸거나, 카드가 바꾼 값을 지켜볼 수도 있다.

```swift
components.variablesStorage.update(cardId: "memo", name: "memo", value: "앱이 넣은 값")

observation = components.variablesStorage.addObserver { event in
	print(event.kind, event.changedVariables)
}
```

`addObserver`가 돌려주는 값은 프로퍼티에 보관한다. 이 값이 사라지면 관찰도 끝난다.

### 새 JSON을 넣어도 값이 그대로인 까닭

`solved`가 `1`인 카드를 띄운 뒤, 같은 `cardId`로 `"value": 100`인 JSON을 다시 넣었다. 화면의 값은 여전히 `1`이었다. DivKit은 같은 `cardId`를 같은 카드의 새 버전으로 보고 사용자가 만든 상태를 지키기 때문이다.

```
같은 cardId로 새 JSON                       → n = 1
shouldResetPreviousCardData: true를 함께    → n = 100
```

입력 중인 메모를 지키려면 첫 번째가 맞고, 새 문제로 넘어가는 화면이라면 두 번째가 맞다. 어느 쪽인지 정하지 않으면 "서버 값을 바꿨는데 화면이 안 바뀐다"는 버그로 보인다.

## 3. 트리거와 타이머: 누르지 않아도 일어나는 일

**트리거**는 변수가 바뀌어 조건이 맞으면 액션을 실행한다. **타이머**는 정한 시간마다 변수를 바꾸고 끝날 때 액션을 실행한다. 둘을 이으면 3초 집중 타이머가 된다.

```json
{
  "timers": [
    {
      "id": "focus",
      "duration": 3000,
      "tick_interval": 1000,
      "value_variable": "elapsed",
      "end_actions": [
        { "log_id": "focus_end", "url": "div-action://set_variable?name=phase&value=done" }
      ]
    }
  ],
  "variable_triggers": [
    {
      "condition": "@{phase == 'done'}",
      "mode": "on_condition",
      "actions": [
        {
          "log_id": "report_focus",
          "typed": { "type": "custom" },
          "payload": { "name": "focus_finished" }
        }
      ]
    }
  ]
}
```

`timers`와 `variable_triggers`는 `card` 바로 아래, `variables` 옆에 둔다. 버튼을 누른 뒤 앱이 `focus_finished`를 받기까지 네 단계를 거친다.

1. 버튼이 `{ "type": "timer", "id": "focus", "action": "reset" }`을 실행한다. `reset`은 멈춘 뒤 다시 시작하므로 두 번째 누를 때도 처음부터 센다.
2. 1초마다 `elapsed`에 지난 시간이 밀리초로 들어간다. 화면은 `@{elapsed / 1000}초`로 읽는다.
3. 3초가 지나면 `phase`가 `done`이 된다.
4. 트리거의 조건이 참으로 바뀌면서 앱에 `focus_finished`를 보낸다.
{: .steps}

<details markdown="1">
<summary>집중 타이머 카드 전체 JSON</summary>

```json
{
  "card": {
    "log_id": "focus_card",
    "variables": [
      { "name": "elapsed", "type": "integer", "value": 0 },
      { "name": "phase", "type": "string", "value": "idle" }
    ],
    "timers": [
      {
        "id": "focus",
        "duration": 3000,
        "tick_interval": 1000,
        "value_variable": "elapsed",
        "end_actions": [
          { "log_id": "focus_end", "url": "div-action://set_variable?name=phase&value=done" }
        ]
      }
    ],
    "variable_triggers": [
      {
        "condition": "@{phase == 'done'}",
        "mode": "on_condition",
        "actions": [
          {
            "log_id": "report_focus",
            "typed": { "type": "custom" },
            "payload": { "name": "focus_finished" }
          }
        ]
      }
    ],
    "states": [
      {
        "state_id": 0,
        "div": {
          "type": "container",
          "orientation": "vertical",
          "item_spacing": 12,
          "margins": { "left": 16, "right": 16, "top": 16, "bottom": 16 },
          "paddings": { "left": 20, "right": 20, "top": 20, "bottom": 20 },
          "background": [{ "type": "solid", "color": "#EAF7ED" }],
          "border": { "corner_radius": 16 },
          "items": [
            {
              "type": "text",
              "id": "focus_time",
              "text": "@{phase == 'done' ? '집중 끝!' : '집중 @{elapsed / 1000}초'}",
              "font_size": 22,
              "font_weight": "bold",
              "text_color": "#14532D"
            },
            {
              "type": "text",
              "id": "focus_start",
              "text": "집중 시작",
              "font_size": 16,
              "text_alignment_horizontal": "center",
              "text_color": "#FFFFFF",
              "paddings": { "left": 12, "right": 12, "top": 12, "bottom": 12 },
              "background": [{ "type": "solid", "color": "#15803D" }],
              "border": { "corner_radius": 12 },
              "accessibility": { "type": "button" },
              "actions": [
                {
                  "log_id": "focus_running",
                  "typed": {
                    "type": "set_variable",
                    "variable_name": "phase",
                    "value": { "type": "string", "value": "running" }
                  }
                },
                {
                  "log_id": "focus_reset",
                  "typed": { "type": "timer", "id": "focus", "action": "reset" }
                }
              ]
            }
          ]
        }
      }
    ]
  }
}
```

</details>

<div style="display: flex; flex-wrap: wrap; gap: 1rem;">
  <figure style="flex: 1 1 15rem; margin: 0;">
    <img src="/assets/images/divkit/focus-run.png" alt="집중 1초가 표시된 초록색 카드" style="display: block; width: 100%;">
    <figcaption>1초가 지났을 때</figcaption>
  </figure>
  <figure style="flex: 1 1 15rem; margin: 0;">
    <img src="/assets/images/divkit/focus-done.png" alt="집중 끝이라는 글자와 앱이 남긴 집중 기록을 남김이라는 줄" style="display: block; width: 100%;">
    <figcaption>끝난 뒤 앱이 기록을 남겼다</figcaption>
  </figure>
</div>

### on_condition과 on_variable

`mode`는 조건이 맞을 때 얼마나 자주 실행할지 정한다. 변수 `n`을 `1, 3, 4, 5, 2, 3`으로 차례로 바꾸고 조건을 `@{n >= 3}`으로 두어 세어 보았다.

| mode | 실행된 때 | 횟수 |
| --- | --- | --- |
| `on_condition` (기본값) | 거짓에서 참으로 바뀐 순간: `3`, 마지막 `3` | 2 |
| `on_variable` | 참인 채로 바뀔 때마다: `3`, `4`, `5`, `3` | 4 |

트리거의 액션이 조건에 쓰인 변수를 다시 바꾸면 서로를 계속 부를 수 있다. "한 번만" 할 일에는 `on_condition`을 쓰고, 조건 변수를 액션에서 건드리지 않는 편이 안전하다.

{: .warning }
JSON을 다시 넣을 때 조건이 이미 참이면 트리거도 다시 실행된다. `DivHostingView`를 쓴 화면에서 이 액션을 받아 `@Published` 값을 바꾸면 "`body` 계산 → JSON 다시 넣기 → 트리거 → `@Published` 변경 → `body` 계산"이 끝없이 돈다. 이 글의 타이머 카드로 실행했을 때 실제로 앱이 CPU를 계속 쓰며 멈추지 않았다. 앞 글의 `StudyCardView`처럼 `setSource`를 한 번만 부르면 생기지 않는다.

## 4. 화면에 보일 때 실행하기

`visibility_actions`는 요소가 화면에 보이면 실행된다. 노출 기록이나 다음 페이지 불러오기에 쓴다.

```json
"visibility_actions": [
  {
    "log_id": "note_seen",
    "visibility_percentage": 50,
    "visibility_duration": 800,
    "log_limit": 1,
    "url": "div-action://set_variable?name=seen&value=true"
  }
]
```

요소의 50% 이상이 0.8초 동안 보이면 한 번 실행한다. 세 값은 모두 기본값과 같아서 생략해도 된다. `log_limit`을 `0`으로 두면 보일 때마다 실행한다. 화면에서 사라질 때는 `disappear_actions`를 쓴다.

iOS에서 확인한 함정이 두 가지 있다.

**UIKit에서는 보이는 영역을 알려야 한다.** `DivView`를 직접 붙이고 `onVisibleBoundsChanged(to:)`를 부르지 않았더니 이벤트가 하나도 실행되지 않았다. 스크롤 뷰 안에 있다면 `scrollViewDidScroll`에서 실제로 보이는 부분을 넘긴다. 앞 글의 `StudyCardView`는 `layoutSubviews`에서 전체 영역을 넘기므로 화면에 고정된 카드에만 맞다.

**앱 주소는 기본으로 넘어오지 않는다.** `visibility_actions`에 `study://seen`을 적고 실행한 결과다.

| `useUrlHandlerForVisibilityActions` | `study://seen` | `div-action://set_variable` | `DivReporter` 기록 |
| --- | --- | --- | --- |
| `false` (기본값) | `DivUrlHandler`에 오지 않음 | 실행됨 | 둘 다 남음 |
| `true` | `DivUrlHandler`에 옴 | 실행됨 | 둘 다 남음 |

```swift
DivKitComponents(
	flagsInfo: DivFlagsInfo(useUrlHandlerForVisibilityActions: true),
	urlHandler: urlHandler
)
```

노출 수만 기록할 거라면 플래그를 켜지 않고 `DivReporter`에서 `log_id`를 읽는 쪽이 간단하다.

## 5. 패치로 목록 더 불러오기

카드 전체를 다시 받지 않고 일부만 바꾸는 JSON을 **패치**라고 한다. 목록 끝의 "불러오는 중…"이 화면에 보이면 패치를 받아 그 자리를 다음 글로 바꿔 보자.

카드의 마지막 요소다.

```json
{
  "type": "text",
  "id": "more_page_2",
  "text": "@{load_failed ? '불러오지 못했다' : '불러오는 중…'}",
  "visibility_actions": [
    {
      "log_id": "load_page_2",
      "visibility_duration": 300,
      "typed": {
        "type": "download",
        "url": "https://api.example.com/notes?page=2",
        "on_fail_actions": [
          { "log_id": "page_2_failed", "url": "div-action://set_variable?name=load_failed&value=true" }
        ]
      }
    }
  ]
}
```

서버가 돌려줄 패치다. `id`가 `more_page_2`인 요소를 글 두 개로 바꾼다.

```json
{
  "templates": {
    "note_row": {
      "type": "text",
      "reuse_id": "note_row",
      "font_size": 16,
      "text_color": "#1F2937",
      "paddings": { "left": 16, "right": 16, "top": 22, "bottom": 22 },
      "background": [{ "type": "solid", "color": "#E0ECFF" }],
      "border": { "corner_radius": 12 },
      "$text": "title"
    }
  },
  "patch": {
    "mode": "transactional",
    "changes": [
      {
        "id": "more_page_2",
        "items": [
          { "type": "note_row", "title": "7. 패치로 붙은 글" },
          { "type": "note_row", "title": "8. 패치로 붙은 마지막 글" }
        ]
      }
    ]
  }
}
```

- `changes`의 `id`는 바꿀 요소다. `items`를 적으면 그것으로 바꾸고, `items`를 빼면 요소를 지운다.
- 세 번째 페이지가 있다면 `items` 마지막에 `more_page_3`을 다시 넣는다. 끝이면 넣지 않는다.
- 패치는 카드의 템플릿을 물려받지 않는다. 쓰는 템플릿을 패치의 `templates`에 다시 넣는다.

`mode`는 변경 하나가 실패했을 때 나머지를 어떻게 할지 정한다. 변경 세 개 가운데 하나에 없는 `id`를 넣어 비교했다.

| mode | 결과 | 실행된 액션 |
| --- | --- | --- |
| `partial` (기본값) | 맞는 두 개는 적용 | `on_applied_actions` |
| `transactional` | 하나도 적용하지 않음 | `on_failed_actions` |

<details markdown="1">
<summary>목록 카드 전체 JSON</summary>

```json
{
  "templates": {
    "note_row": {
      "type": "text",
      "reuse_id": "note_row",
      "font_size": 16,
      "text_color": "#1F2937",
      "paddings": { "left": 16, "right": 16, "top": 22, "bottom": 22 },
      "background": [{ "type": "solid", "color": "#F3F4F6" }],
      "border": { "corner_radius": 12 },
      "$text": "title"
    }
  },
  "card": {
    "log_id": "note_feed",
    "variables": [
      { "name": "load_failed", "type": "boolean", "value": false }
    ],
    "states": [
      {
        "state_id": 0,
        "div": {
          "type": "gallery",
          "id": "notes",
          "orientation": "vertical",
          "item_spacing": 8,
          "height": { "type": "fixed", "value": 360 },
          "paddings": { "left": 16, "right": 16, "top": 16, "bottom": 16 },
          "items": [
            { "type": "note_row", "title": "1. container와 text" },
            { "type": "note_row", "title": "2. 템플릿" },
            { "type": "note_row", "title": "3. 변수와 표현식" },
            { "type": "note_row", "title": "4. state" },
            { "type": "note_row", "title": "5. 액션" },
            { "type": "note_row", "title": "6. 타이머" },
            {
              "type": "text",
              "id": "more_page_2",
              "text": "@{load_failed ? '불러오지 못했다' : '불러오는 중…'}",
              "font_size": 14,
              "text_alignment_horizontal": "center",
              "text_color": "#4B5563",
              "paddings": { "top": 16, "bottom": 16 },
              "visibility_actions": [
                {
                  "log_id": "load_page_2",
                  "visibility_percentage": 50,
                  "visibility_duration": 300,
                  "typed": {
                    "type": "download",
                    "url": "https://api.example.com/notes?page=2",
                    "on_fail_actions": [
                      { "log_id": "page_2_failed", "url": "div-action://set_variable?name=load_failed&value=true" }
                    ]
                  }
                }
              ]
            }
          ]
        }
      }
    ]
  }
}
```

</details>

### 받아 오는 부분은 앱이 바꿀 수 있다

기본 내려받기(`DivPatchDownloader`)는 주소로 요청을 보내고 **본문만** 해석한다. 33.15.0 소스를 보면 HTTP 상태 코드를 확인하지 않고, 어느 서버인지도 묻지 않는다. 서버 주소와 상태 코드를 검사하려면 `DivPatchProvider`를 직접 만든다.

```swift
import DivKit
import Foundation

final class CheckedPatchProvider: DivPatchProvider {
	private let host: String
	private var tasks: [Task<Void, Never>] = []

	init(host: String) {
		self.host = host
	}

	func getPatch(url: URL, completion: @escaping DivPatchProviderCompletion) {
		guard url.scheme == "https", url.host == host else {
			completion(.failure(URLError(.unsupportedURL)))
			return
		}
		nonisolated(unsafe) let completion = completion
		tasks.append(Task { @MainActor in
			do {
				let (data, response) = try await URLSession.shared.data(from: url)
				guard (response as? HTTPURLResponse)?.statusCode == 200 else {
					throw URLError(.badServerResponse)
				}
				completion(.success(try parseDivPatch(data)))
			} catch {
				completion(.failure(error))
			}
		})
	}

	func cancelRequests() {
		tasks.forEach { $0.cancel() }
		tasks.removeAll()
	}
}
```

`DivKitComponents(patchProvider: CheckedPatchProvider(host: "api.example.com"))`처럼 넣는다. 없는 주소(404), 다른 서버, `http` 주소로 시험했을 때 세 경우 모두 실패로 끝났다. 로그인 토큰이 필요하면 이 안에서 `URLRequest`에 붙인다. 토큰을 JSON에 적지 않는다.

제공자가 요청을 끊는 두 곳과, `mode`에 따라 패치 적용이 갈리는 곳을 한 줄로 이었다.

1. **노출** "불러오는 중…"이 300ms 보이면 `visibility_actions`의 `download`가 실행된다
2. **`https`이고 허용한 서버인가?**
   - 아니오: `URLError(.unsupportedURL)`로 실패한다
   - 예: `URLSession`으로 요청한다
3. **상태 코드가 200인가?**
   - 아니오: `URLError(.badServerResponse)`로 실패한다
   - 예: `parseDivPatch`로 본문을 패치로 해석한다
4. **바꿀 `id`가 없는 변경이 섞였나?** `mode`에 따라 갈린다
   - `partial`: 맞는 변경만 적용하고 `on_applied_actions`를 실행한다
   - `transactional`: 하나도 적용하지 않고 `on_failed_actions`를 실행한다
5. **결과** 적용되면 `more_page_2` 자리가 `items`의 글 두 개로 바뀐다
{: .logic-flow data-title="패치가 실패하는 세 지점과 partial·transactional의 차이"}

예제 화면은 같은 프로토콜로 앱에 넣어 둔 패치 파일을 돌려주게 해서 실행했다.

![목록 끝에 패치로 붙은 글 두 개가 파란 배경으로 나타난 화면](/assets/images/divkit/feed-patched.png){: width="402" }

## 6. 데이터 배열로 요소 만들기

항목 수가 데이터에 따라 달라지면 `items`를 직접 적는 대신 `item_builder`를 쓴다. 배열 변수의 원소마다 틀(`prototypes`)에서 요소를 하나씩 만든다.

```json
"item_builder": {
  "data": "@{todos}",
  "data_element_name": "todo",
  "prototypes": [
    {
      "selector": "@{todo.getBoolean('done')}",
      "div": { "type": "text", "text": "✓ @{todo.getString('title')}" }
    },
    {
      "div": { "type": "text", "text": "○ @{todo.getString('title')}" }
    }
  ]
}
```

위에서부터 `selector`가 참인 첫 번째 틀을 고른다. 마지막 틀에는 `selector`를 빼서 나머지를 모두 받는다. 배열에 값을 넣으면 화면에도 바로 늘어난다.

```json
{
  "type": "array_insert_value",
  "variable_name": "todos",
  "value": { "type": "dict", "value": { "title": "추가한 일", "done": false } }
}
```

![완료한 일과 새로 추가한 일이 섞인 할 일 목록](/assets/images/divkit/builder.png){: width="402" }

템플릿은 **모양**을 다시 쓰고, `item_builder`는 **데이터 수만큼** 만든다. 둘을 함께 쓸 수도 있다.

## 7. 직접 만든 UIKit 뷰 넣기

DivKit에 없는 막대그래프가 필요하다고 하자. JSON에는 `custom` 요소로 이름과 값만 적고, 그리는 일은 앱이 맡는다.

```json
{
  "type": "custom",
  "id": "weekly_chart",
  "custom_type": "bar_chart",
  "custom_props": { "values": [3, 5, 2, 6, 4], "selected_variable": "picked" },
  "height": { "type": "fixed", "value": 120 }
}
```

앱은 `DivCustomBlockFactory`에서 `custom_type`에 맞는 뷰를 만든다.

```swift
import DivKit
import LayoutKit
import UIKit

struct StudyBlockFactory: DivCustomBlockFactory {
	func makeBlock(data: DivCustomData, context: DivBlockModelingContext) -> Block {
		switch data.name {
		case "bar_chart":
			let values = data.data["values"] as? [Int] ?? []
			let variable = data.data["selected_variable"] as? String
			nonisolated(unsafe) let storage = context.variablesStorage
			let cardId = context.cardId
			return GenericViewBlock(
				view: BarChartView(values: values) { index in
					guard let variable else { return }
					storage.update(cardId: cardId, name: DivVariableName(rawValue: variable), value: "\(index)")
				},
				height: 120
			)
		default:
			context.addError(message: "모르는 custom_type: \(data.name)")
			return EmptyBlock()
		}
	}
}

final class BarChartView: UIView {
	private let values: [Int]
	private let onSelect: @MainActor (Int) -> Void

	init(values: [Int], onSelect: @escaping @MainActor (Int) -> Void) {
		self.values = values
		self.onSelect = onSelect
		super.init(frame: .zero)
		let stack = UIStackView()
		stack.axis = .horizontal
		stack.alignment = .bottom
		stack.distribution = .fillEqually
		stack.spacing = 8
		stack.frame = bounds
		stack.autoresizingMask = [.flexibleWidth, .flexibleHeight]
		addSubview(stack)
		let largest = max(values.max() ?? 1, 1)
		for (index, value) in values.enumerated() {
			let bar = UIButton(type: .custom, primaryAction: UIAction { [weak self] _ in self?.onSelect(index) })
			bar.backgroundColor = .systemIndigo
			bar.layer.cornerRadius = 6
			bar.accessibilityLabel = "\(index + 1)번째 날 \(value)문제"
			stack.addArrangedSubview(bar)
			bar.heightAnchor.constraint(equalTo: stack.heightAnchor, multiplier: CGFloat(value) / CGFloat(largest)).isActive = true
		}
	}

	@available(*, unavailable)
	required init?(coder: NSCoder) { fatalError("init(coder:)를 쓰지 않는다") }
}
```

`DivKitComponents(divCustomBlockFactory: StudyBlockFactory())`로 등록한다. 막대를 누르면 앱 코드가 DivKit 변수 `picked`를 바꾸고, 카드의 글자 `@{picked + 1}번째 막대를 골랐다`가 따라 바뀐다. 이렇게 뷰와 카드는 **변수로** 이야기한다.

![막대 다섯 개 아래에 4번째 막대를 골랐다는 문장이 있는 카드](/assets/images/divkit/chart.png){: width="402" }

{: .warning }
`picked`를 세 번 바꾸며 `BarChartView`가 만들어진 횟수를 세었더니 1에서 4로 늘었다. 카드의 변수가 바뀔 때마다 `makeBlock`이 다시 불리고, 위 코드는 그때마다 뷰를 새로 만든다. 막대 다섯 개라면 괜찮지만 지도나 동영상처럼 만들기 무거운 뷰는 앱이 보관해 두고 같은 것을 돌려준다.

웹 플레이그라운드에 이 JSON을 넣으면 `Unknown or incorrect "custom_type"` 오류가 나온다. 그래프를 그리는 코드는 우리 앱에만 있기 때문이다. 같은 JSON을 여러 플랫폼이 받는다면 `custom_type` 하나하나를 플랫폼마다 만들어야 한다.

## 8. 성능

### 템플릿을 한 번만 해석하기

카드마다 같은 템플릿 묶음이 딸려 오면 같은 해석을 되풀이한다. 템플릿을 `DivTemplates`로 한 번 만들어 여러 카드가 함께 쓴다.

```swift
let templates = DivTemplates(dictionary: templatesJSON)

let result = DivData.resolve(card: cardJSON, templates: templates)
if let data = result.value {
	await divView.setSource(DivViewSource(kind: .divData(data), cardId: "note-1"))
}
```

템플릿 201개로 카드를 100번 해석한 시간이다.

| 방법 | 첫 번째 실행 | 두 번째 실행 |
| --- | --- | --- |
| 카드마다 템플릿 사전을 넘김 | 14.2ms | 15.9ms |
| `DivTemplates`를 함께 씀 | 3.0ms | 6.2ms |

{% include viz/bars.html title="템플릿 201개로 카드를 100번 해석한 시간" data="템플릿 사전 첫 번째:14.2|템플릿 사전 두 번째:15.9|DivTemplates 첫 번째:3.0|DivTemplates 두 번째:6.2" unit="ms" note="디버그 빌드의 시뮬레이터에서 잰 값이라 실행할 때마다 흔들린다." %}

디버그 빌드의 시뮬레이터에서 잰 값이라 실행할 때마다 흔들린다. 절대 시간보다 차이가 나는 까닭, 곧 **템플릿 해석을 다시 하지 않는다**는 점을 보면 된다.

### 목록에서는 높이를 미리 계산하기

카드를 `UITableView`나 `UICollectionView`에 넣으면 셀이 나오기 전에 높이가 필요하다. `DivViewPreloader`가 미리 해석하고 크기를 알려 준다.

```swift
let preloader = DivViewPreloader(divKitComponents: components)
await preloader.setSources(sources)

let height = preloader.expectedSize(for: "row-0")?
	.sizeFor(parentViewSize: CGSize(width: tableView.bounds.width, height: .greatestFiniteMagnitude))
	.height
```

글 길이가 다른 카드 세 개를 너비 320에서 재니 `58`, `96`, `153`이 나왔다. 셀의 `DivView`를 `DivView(divKitComponents:divViewPreloader:)`로 만들고 `showCardId("row-0")`을 부르면 미리 해석한 결과를 그대로 쓴다.

### 그 밖에 볼 것

- `gallery`의 같은 모양 항목에 같은 `reuse_id`를 주면 스크롤할 때 뷰를 다시 쓴다.
- `DivKitComponents`는 카드마다 만들지 않고 화면에서 하나를 함께 쓴다. 카드는 `cardId`로 구분한다.
- `on_variable` 트리거와 짧은 `tick_interval`은 그만큼 자주 화면을 계산한다.

## 9. 오래된 앱이 새 JSON을 받으면

서버는 오늘 바꿔도 사용자의 앱은 작년 버전일 수 있다. 33.15.0이 모르는 것을 받았을 때 어떻게 되는지 확인했다.

| 받은 JSON | 화면 | 오류 보고 |
| --- | --- | --- |
| `container` 안에 모르는 `type` | 그 요소만 빠지고 나머지는 나온다 | 없음 |
| 모르는 속성 | 무시한다 | 없음 |
| 값이 틀린 속성(`"font_size": "큰 글씨"`) | 기본값을 쓴다 | 있음 |
| `text` 요소에 `text`가 없음 | 그 요소만 빠진다 | 있음 |
| 가장 바깥 요소가 모르는 `type` | 빈 화면 | **없음** |
| 깨진 JSON | 빈 화면 | `Invalid JSON` |

가장 조심할 것은 다섯째 줄이다. 화면은 비었는데 `DivReporter`에는 아무것도 오지 않는다. `setSource`를 기다린 뒤 크기를 보면 알 수 있다.

```swift
await divView.setSource(source)
if divView.cardSize == nil {
	showFallback()
}
```

깨진 JSON일 때는 `cardSize`가 `nil`이 아니라 0 크기로 나왔다. 대신 이때는 `reportError`가 온다. 기본 화면은 두 경우에 모두 보여 줘야 한다.

서버와 앱이 함께 지킬 약속은 다음과 같다.

1. 앱이 요청할 때 `DivKitInfo.version`을 함께 보낸다. 서버는 그 버전이 아는 요소만 쓴다.
2. 가장 바깥 요소는 `container`처럼 오래된 요소로 둔다. 새 요소는 그 안에 넣는다.
3. 앱에 기본 화면을 하나 넣어 둔다. 네트워크가 끊기거나 카드를 못 그릴 때 보여 준다.
4. 새 요소는 [플랫폼 지원 표](https://divkit.tech/features)와 [릴리스 노트](https://github.com/divkit/divkit/releases)에서 언제 들어왔는지 확인한다.

CocoaPods로 쓰던 프로젝트라면 새 버전은 Swift Package Manager로만 나온다는 점도 확인한다.

## 10. 디버깅 순서

화면이 이상하면 바깥에서 안쪽으로 좁힌다.

1. **JSON이 맞는지**: 플레이그라운드에 붙여 넣고 Errors를 본다.
2. **앱이 해석했는지**: 화면 위에 오류 개수를 띄운다.

   ```swift
   await divView.setSource(source, debugParams: DebugParams(isDebugInfoEnabled: true))
   ```

3. **오류 내용**: `DivReporter.reportError`를 출력한다. `error.kind`, `error.level`, `error.description`이 들어 있다.
4. **표현식**: 화면에 `@{…}` 글자가 그대로 보이면 변수 이름이나 자료형이 틀린 것이다. `DivKitLogger.isEnabled = true`로 자세한 기록을 켠다.
5. **이벤트**: `reportAction`에 `log_id`가 찍히는지 본다. 찍히면 액션은 실행됐으니 앱의 처리기를 살피고, 안 찍히면 `is_enabled`와 누르는 영역을 살핀다.

`isDebugInfoEnabled`와 `DivKitLogger`는 개발 빌드에서만 켠다.

### 자주 하는 실수

| 보이는 모습 | 까닭 | 고치는 법 |
| --- | --- | --- |
| 카드 아래가 잘린다 | SwiftUI가 크기 변화를 모른다 | `addObserver`에서 `invalidateIntrinsicContentSize()`를 부른다 |
| CPU를 계속 쓴다 | `body`가 다시 계산될 때마다 JSON을 넣는다 | `setSource`를 한 번만 부르는 뷰로 감싼다 |
| 새 JSON의 변수 값이 무시된다 | `cardId`가 같다 | 초기화하거나 `cardId`를 바꾼다 |
| `custom` 액션이 앱에 오지 않는다 | `payload`가 없다 | `payload`에 이름을 넣는다 |
| `payload`에 `@{memo}` 글자가 온다 | iOS는 `payload`의 표현식을 계산하지 않는다 | 앱에서 변수를 읽는다 |
| 노출 이벤트가 안 온다 | 보이는 영역을 알리지 않았거나 플래그가 꺼져 있다 | 4절의 두 가지를 확인한다 |
| `set_state`가 안 먹는다 | 길이 틀렸다 | `0/state의 id/보일 state_id` 순서인지 본다 |
| 애니메이션이 없다 | 요소에 `id`나 `transition_triggers`가 없다 | 둘 다 넣는다 |

## 11. 접근성

JSON으로 그려도 VoiceOver 사용자가 읽는다. 눌리는 글자가 버튼인지 DivKit은 짐작하지 않으므로 적어 준다.

```json
"accessibility": {
  "type": "button",
  "description": "저장",
  "hint": "메모를 저장한다"
}
```

확인한 결과 `button`과 `header`는 iOS의 버튼, 제목 특성으로 이어졌고 `hint`도 전달됐다. 꾸미는 이미지는 `"mode": "exclude"`로 뺀다.

`input`에는 `description`을 꼭 적는다. iOS 33.15.0은 입력칸을 감싼 바깥 상자를 하나의 접근성 요소로 만들고, 그 이름으로 `description`을 쓴다. 적지 않으면 지금 입력된 글자가 이름 자리에 들어가므로, 빈 입력칸은 이름도 빈다. 플레이그라운드도 `description`이 없으면 경고를 띄운다.

{: .note }
이 구조 때문에 Xcode의 화면 검사(XCUITest)에서 `memo_input`을 찾아 글자를 넣으면 "키보드 포커스가 없다"며 실패한다. 앱을 띄울 때 `launchArguments`에 `UI_TESTING`을 넣으면 DivKit이 안쪽 입력칸을 검사 도구에 보여 준다(iOS 17 이상). 이 글의 메모 카드도 이렇게 검사했다.

### 글자 크기 설정 따르기

`DivKitComponents()`를 기본으로 만들면 iOS 설정에서 글자를 키워도 카드의 글자는 그대로다. 33.15.0에서 들어온 `textScaleProvider`를 넣으면 따라 커진다.

```swift
let components = DivKitComponents(
	textScaleProvider: DefaultDivTextScaleProvider.system
)
```

크기 설정을 가장 큰 일반 크기(XXXL)로 고정해 재니 `16`이 `22`가 됐다. 더 큰 손쉬운 사용 크기를 골라도 `22`에서 멈췄다. 커지면 안 되는 글자에는 `"font_size_unit": "dp"`를 적는다. 글자가 커져도 잘리지 않도록 높이를 `fixed`로 묶지 않는다.

## 12. 서버가 보낸 JSON을 어디까지 믿을까

DivKit JSON은 실행 코드가 아니지만 **앱에 일을 시키는 명령**을 담는다. 서버가 뚫리거나 다른 사람이 쓴 글이 JSON에 섞이면 그 명령도 바뀐다.

- **주소는 허용 목록으로 받는다.** `UIApplication.shared.open(url)`에 그대로 넘기지 않는다. 앱이 아는 `scheme`과 `host`만 열고 나머지는 버린다.
- **custom 이름도 허용 목록이다.** `switch`의 `default`에서는 아무 일도 하지 않는다. 결제나 삭제처럼 되돌리기 어려운 일은 앱의 확인 화면을 한 번 더 거친다.
- **`submit`과 `download`의 목적지는 JSON이 정한다.** `submit`은 지정한 `container`의 변수를 모두 모아 JSON에 적힌 주소와 헤더로 보낸다. 쓰지 않는다면 아무것도 보내지 않는 `DivSubmitter`를, 쓴다면 서버 주소를 검사하는 `DivSubmitter`와 `DivPatchProvider`를 넣는다.
- **비밀을 넣지 않는다.** 토큰이나 개인 정보는 JSON과 변수에 두지 않는다. 인증 헤더는 앱의 네트워크 코드에서 붙인다.
- **사용자가 쓴 글은 서버가 JSON 라이브러리로 넣는다.** 문자열을 이어 붙여 JSON을 만들면 따옴표 하나로 구조가 바뀐다. 글에 들어 있는 `@{ }`도 표현식으로 읽힌다. 처리하는 방법은 바로 아래에서 본다.
- **HTTPS로만 받고** 응답 크기에 한도를 둔다.

### 사용자가 쓴 글에 `@{ }`가 들어 있다면

누군가 메모에 `@{secret}`이라고 적었고, 카드에 `secret`이라는 변수가 있다고 하자. 이 글을 JSON의 어디에 넣느냐에 따라 화면이 달라진다. `secret`의 값은 `비밀`이다.

| 넣은 곳 | 화면 |
| --- | --- |
| `text`에 그대로 | `비밀` |
| 카드 변수의 처음 `value`에 그대로 | `비밀` |
| 두 곳에 `\@{secret}`으로 바꿔서 | `@{secret}` |
| 앱이 `variablesStorage.update`로 변수에 | `@{secret}` |

변수에 담는 것만으로는 막지 못한다. **처음 값도 표현식으로 계산하기 때문이다.** 앱이 가진 글이라면 카드를 띄운 뒤 `update`로 넣는 쪽이 간단하다. 서버가 JSON에 담아야 한다면 `\`를 먼저 `\\`로, 그다음 `@{`를 `\@{`로 바꾼 뒤 JSON 라이브러리에 넘긴다.

### 심사 지침

Apple의 앱 심사 지침도 함께 본다. 화면을 서버에서 바꿀 수 있어도 심사받은 앱의 성격까지 바꾸는 용도로 쓰지 않는다. [App Store 심사 지침 2.5.2](https://developer.apple.com/app-store/review/guidelines/#software-requirements)

## 참고

- [DivKit 액션](https://divkit.tech/docs/en/concepts/interaction)
- [DivKit 트리거](https://divkit.tech/docs/en/concepts/triggers) · [타이머](https://divkit.tech/docs/en/concepts/timer)
- [DivKit 보임 이벤트](https://divkit.tech/docs/en/concepts/visibility-actions)
- [DivKit 패치](https://divkit.tech/docs/en/concepts/patches)
- [DivKit iOS의 뷰 재사용](https://divkit.tech/docs/en/concepts/reuse/ios)
- [divkit-ios 33.15.0 소스](https://github.com/divkit/divkit-ios/tree/33.15.0) · [릴리스 노트](https://github.com/divkit/divkit/releases)
