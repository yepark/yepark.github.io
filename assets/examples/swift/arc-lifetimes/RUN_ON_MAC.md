# Mac에서 실행하고 글에 붙일 것

글 파일: `swift/arc-retain-cycle.md` — `<!-- RUN-ON-MAC: ... -->` 표시 12곳을 아래 결과로 바꾼다.

```bash
cd assets/examples/swift/arc-lifetimes
swift --version
sw_vers -productVersion
swift run ArcLab 2>&1 | tee debug.txt
swift run -c release ArcLab 2>&1 | tee release.txt
diff debug.txt release.txt
swift run ArcLab crash 2>&1 | tail -n 20
```

`swift run`의 빌드 진행 줄(`Building for ...`, `Compiling ...`)은 붙이지 않는다. `== 1.`부터가 실험 출력이다.

| 글의 위치 | 붙일 것 |
| --- | --- |
| "예제를 실행한다" | `swift --version`, `sw_vers` 결과로 "Swift x.y.z, macOS xx.x에서 실행했다." 한 문장 |
| 1. 강한 참조 두 개 | `debug.txt`의 `== 1.` 블록 |
| 2. 소멸 순서 | `== 2.` 블록 |
| 모양 1 | `== 3-1.`과 `== 3-2.` 블록 |
| 4-1 | `== 4-1.` 블록 |
| 4-2 | `== 4-2.` 블록 |
| 4-3 | `== 4-3.` 블록 |
| 5 | `== 5.` 블록 |
| 6 | `== 6-1.`과 `== 6-2.` 블록 |
| 7 | `== 7.` 블록 |
| 8 (crash) | `crash` 실행의 `== 8.` 블록과 런타임 오류 줄, 종료 상태 |
| 최적화 빌드 | `diff` 결과. 차이가 없으면 "debug 빌드와 출력이 같았다." 한 줄 |

## 확인해 둘 점

- 컴파일 경고나 오류가 나면 그대로 알려 준다. 특히 `PriceBoard`(`@MainActor` 클래스)의 `deinit`에서 `task?.cancel()`을 부르는 줄이
  Swift 6 언어 모드에서 경고 없이 통과하는지 본다.
- 6-1에서 범위를 벗어난 직후 "살아 있음", 스트림을 끝낸 뒤 "해제됨"이 찍히는지, 6-2에서 범위를 벗어나자마자 `deinit`이 찍히는지 본다.
  글의 설명이 이 순서를 전제로 하므로, 다르게 나오면 글을 고쳐야 한다.
- 3-1과 4-1에서 "살아 있음", 3-2·4-2에서 "해제됨"이 나와야 한다.
- 출력이 글의 설명과 다르면 출력을 기준으로 글을 고친다.

소스를 고쳤다면 ZIP을 다시 만든다(RUN_ON_MAC.md는 넣지 않는다).

```bash
cd assets/examples/swift
zip -qr arc-lifetimes.zip arc-lifetimes -x "arc-lifetimes/RUN_ON_MAC.md"
```
