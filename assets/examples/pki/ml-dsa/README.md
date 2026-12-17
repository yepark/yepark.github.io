# ML-DSA(FIPS 204) 서명 예제

[ML-DSA 글](https://yepark.github.io/pki/ml-dsa/)의 실행 예제다.

## 실행

```bash
python3 -m pip install -r requirements.txt
python3 mldsa_demo.py
```

Python 3.13.18, cryptography 50.0.1에서 확인했다. ML-DSA는 cryptography 47.0.0부터, `MLDSAMuHasher`는 50.0.0부터 쓸 수 있다.

## 확인하는 것

1. ML-DSA-44/65/87 키 생성, 서명, 검증
2. 공개 키, 개인 키(32바이트 시드), 서명 크기와 Ed25519, ECDSA P-256, RSA-2048 비교
3. 메시지·서명 1바이트 변조, 다른 키 검증이 `InvalidSignature`로 끝나는지
4. 컨텍스트 문자열(ctx)이 다르면 검증이 실패하는지, 256바이트 ctx가 거부되는지
5. 같은 메시지를 두 번 서명했을 때 서명이 달라지는지
6. `MLDSAMuHasher`로 만든 mu가 FIPS 204 공식(SHAKE256)과 같은지, `sign_mu`/`verify_mu` 호환
7. 키 생성, 서명, 검증 시간 (실행 환경에 따라 달라진다)

키는 매번 새로 만들므로 서명 바이트와 시간은 실행마다 다르다. 비밀 키 값은 출력하지 않는다.
