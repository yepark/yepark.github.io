# Combine의 구독 계약

Swift 6.4.2 / macOS에서 2026-12-04 실행했다. Apple Combine이 필요하다.

```bash
swift -swift-version 6 CombineLab.swift
```

PassthroughSubject의 demand, catch의 내부·외부 배치, Published의 쓰기 전 발행,
AnyCancellable 해제를 검사한다. 서버 요청과 SwiftUI 렌더링은 실행하지 않는다.
