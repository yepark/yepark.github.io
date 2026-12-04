# KVC 접근과 KVO 관찰

Xcode 27.2의 Apple Clang / macOS Foundation에서 2026-12-04 실행했다.
iOS 기기나 Swift Observation은 검증하지 않았다. 외부 패키지는 없다.

```bash
xcrun clang -fobjc-arc -framework Foundation KVCLab.m -o /tmp/KVCLab
/tmp/KVCLab
```

스칼라 boxing, 없는 키 예외, 스칼라 nil 예외, 명시적 validation과 setter의 차이,
초기 관찰·setter 알림·직접 ivar 변경·중복 stop과 후속 변경을 검사한다.
관찰자와 모델은 같은 동기 실행 흐름에서 다룬다. 다중 스레드 해제·재진입의 안전성을 보장하는 구현이 아니다.
예외 두 경우는 Foundation의 계약을 관찰하는 실험이다. 제품에서 외부 입력을 임의 KVC 키로 사용하지 않는다.
