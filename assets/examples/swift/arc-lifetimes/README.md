# ARC 수명 실험

글: [ARC와 순환 참조: weak·unowned와 캡처 목록으로 해제 시점 확인하기](https://yepark.github.io/swift/arc-retain-cycle/)

Swift 6 언어 모드의 실행 패키지다. macOS 13 이상이 필요하다. 외부 의존성은 없다.

```bash
swift run ArcLab            # 실험 1~7
swift run ArcLab crash      # 마지막에 해제된 객체를 unowned로 읽어 일부러 멈춘다
swift run -c release ArcLab # 최적화 빌드로 같은 실험
```

- `Sources/ArcLab/Lifetimes.swift`: 실험에 쓰는 클래스. 모두 `init`과 `deinit`에서 이름을 찍는다.
- `Sources/ArcLab/main.swift`: 실험 순서. 객체가 살아 있는지는 `weak var` 탐침으로 확인한다.

| 번호 | 내용 |
| --- | --- |
| 1 | 강한 참조 두 개 중 마지막이 사라질 때 `deinit` |
| 2 | `deinit` 본문과 저장 프로퍼티 해제 순서 |
| 3 | 폴더·파일의 강한 역참조와 `weak` 역참조 |
| 4 | 클로저 순환, `[weak self]`, 다른 곳이 클로저를 가질 때의 수명 연장 |
| 5 | 캡처 목록의 값 복사 |
| 6 | `AsyncStream`을 구독하는 `Task`와 `guard let self` 위치 |
| 7 | `unowned` 영수증 (8은 `crash` 인자일 때만) |

6번은 `Task.sleep(for: .milliseconds(100))`으로 작업이 시작될 시간을 준다. 시간 간격에 기대는 실험이므로,
기계가 매우 바쁘면 결과가 달라질 수 있다. 앱 코드의 동작을 확인하는 테스트로 옮길 때는 시간 대신 상태를 기다린다.
