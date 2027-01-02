# Apple Business·School Manager API 클라이언트 어설션

글: [ABM과 ASM](https://yepark.github.io/ios/mdm/abm-asm/)의 "Apple Business API와 Apple School Manager API" 절

2027-01-02 Python 3.13.18, cryptography 50.0.1에서 실행했다. Apple 서버에는 아무 요청도 보내지 않는다. clientId와 keyId는 가짜 값이다.

```bash
python3 demo.py
python3 -m unittest -v test_assertion
```

| 파일 | 내용 |
| --- | --- |
| `assertion.py` | ES256 JWT 어설션 만들기, 서명 검증, Apple 문서 규칙 검사, 토큰 요청 본문 만들기 |
| `demo.py` | 정상·오류 어설션 검사, Apple 문서의 예시 JWT 해독, `utcnow().timestamp()` 시간대 문제, 토큰 요청 |
| `test_assertion.py` | 규칙 검사 테스트 6개 |
| `doc_samples.txt` | Apple 문서(Implementing OAuth for the Apple School Manager and Apple Business API)에 실린 예시 JWT 두 개 |
