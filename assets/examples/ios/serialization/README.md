# 값 마이그레이션과 객체 그래프 복원

Swift 6.4.2 / macOS에서 2026-12-04 실행했다.

```bash
swift -swift-version 6 SerializationLab.swift
```

누락 키의 합성 디코딩 오류, v1 JSON의 v2 마이그레이션과 재인코딩,
null·타입·미지원 버전·빈 이름 거부, NSSecureCoding 공유 참조와 임시 파일 왕복을 검사한다.
version 키가 없거나 null이면 v1로 해석하고 nickname의 null은 거부하는 정책이다.
실제 사용자 파일은 건드리지 않는다. 임시 디렉터리는 끝에 지운다.
디스크 원자적 쓰기의 강제 종료·전원 손실 내구성이나 iOS 기기 실행은 검증하지 않았다.
