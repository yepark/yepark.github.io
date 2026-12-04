# AsyncStream 수명 실험

Swift 6, macOS 15 이상이 필요하다. Swift 6.4.2 / macOS에서 2026-12-04 실행했다.
Synchronization.Mutex를 쓰므로 iOS에서는 18 이상이 필요하지만 iOS에서는 실행하지 않았다.

```bash
swift -swift-version 6 StreamLab.swift
```

세 버퍼 정책, 종료 후 yield 거부, 유지 중인 핸들의 break, 명시적 종료와 Task 취소를 검사한다.
CallbackSource는 실제 센서 대신 한 개의 콜백을 등록하는 소스다. 소스 하나에 구독 하나만 사용한다.
stop은 여러 번 호출해도 해제 횟수가 한 번이다. 비동기 자원 해제 완료를 기다리는 API는 구현하지 않는다.
