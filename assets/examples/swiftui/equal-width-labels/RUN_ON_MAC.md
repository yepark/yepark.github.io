# Mac에서 실행하고 글에 붙일 것

글 파일: `swiftui/17-preference-key.md` — `<!-- RUN-ON-MAC: ... -->` 표시 6곳.

## 1. 렌더링 (터미널)

```bash
cd assets/examples/swiftui/equal-width-labels
swiftc --version
xcodebuild -version
sw_vers -productVersion
swiftc -swift-version 6 EqualWidthLabels.swift main.swift -o render
./render | tee render.txt
mkdir -p ../../../images/swiftui/preference-key
cp 1-first-pass.png 2-settled.png 3-short-labels.png ../../../images/swiftui/preference-key/
rm render
```

| 글의 위치 | 붙일 것 |
| --- | --- |
| "예제를 실행한다" | 버전 세 개로 "Swift x.y.z, Xcode xx.x, macOS xx.x에서 실행했다." 한 문장 |
| 비교 렌더링 로그 | `render.txt` 전체 |
| 비교 이미지 | `1-first-pass.png`, `2-settled.png`를 나란히. 첫 장에서 이미 B·C·D가 맞춰졌는지, 두 번째 장에서야 맞춰지는지 한 줄 |
| D 설명 아래 | `3-short-labels.png`. B와 D의 라벨 열 너비 차이, 그리고 `render.txt`의 "== 3" 뒤에 B와 D의 `onPreferenceChange` 줄이 각각 찍혔는지 한 줄 |

이미지는 글에서 `/assets/images/swiftui/preference-key/파일이름.png`로 연결한다.

## 2. Xcode Preview (iOS)

새 iOS App 프로젝트(iOS 17 이상)에 `EqualWidthLabels.swift`, `EqualWidthPreview.swift`를 넣는다.

| 글의 위치 | 붙일 것 |
| --- | --- |
| "입력 화면에 붙이기" | Preview "입력 화면"과 "입력 화면, 큰 글자" 캡처 두 장. 큰 글자에서 입력칸이 얼마나 좁아지는지 한 줄 |
| "Form 안에서는 확인하고 쓴다" | Preview(또는 시뮬레이터) "Form 안에서"의 맨 위 숫자. 0.0인지, 라벨 너비인지. Xcode·iOS 버전과 함께 |

## 확인해 둘 점

- `swiftc` 단계에서 경고·오류가 나면 그대로 알려 준다. 특히 `onPreferenceChange` 클로저 안에서 `@State`를 바꾸는 줄이
  Swift 6 언어 모드에서 오류 없이 컴파일되는지 본다. 오류가 나면 글의 note(문서 선언 설명)를 고쳐야 한다.
- "라벨 바꾸기" Preview에서 토글을 켜고 끄면 "frame 뒤에서 측정" 카드의 라벨 열이 줄지 않는지 본다.
- 결과가 글의 설명과 다르면 결과를 기준으로 글을 고친다.

소스를 고쳤다면 ZIP을 다시 만든다(RUN_ON_MAC.md는 넣지 않는다).

```bash
cd assets/examples/swiftui
zip -qr equal-width-labels.zip equal-width-labels -x "equal-width-labels/RUN_ON_MAC.md"
```
