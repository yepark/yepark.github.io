# TOTP 2단계 인증 (RFC 4226, RFC 6238)

글: [TOTP 2단계 인증 직접 구현하기](https://yepark.github.io/pki/totp/)

Python 3.13.18에서 2026-12-22 실행했다. 표준 라이브러리만 쓴다.

```bash
python3 -m unittest -v
python3 demo.py
```

| 파일 | 내용 |
| --- | --- |
| `otp.py` | `hotp()`, `totp()`, 서버 쪽 `Verifier`(window, 재사용 거절), `new_secret()`, `provisioning_uri()` |
| `test_otp.py` | RFC 4226 부록 D, RFC 6238 부록 B 시험 벡터와 확인기 규칙, 테스트 6개 |
| `demo.py` | 절단 과정, 시간 단계, 시계 오차·재사용, 앞자리 0, 맞혀 볼 확률, 등록 주소 |

예제의 비밀값 `12345678901234567890`은 RFC 시험용 공개 값이다. 실제 서비스에 쓰지 않는다.
`Verifier.last_step`은 예제에서 메모리에 있지만, 실제로는 사용자별로 DB에 저장한다.
