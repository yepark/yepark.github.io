# DID·VC 직접 만들어 보기

[DID: 스펙부터 구현까지](https://yepark.github.io/pki/did/) 글의 실행 예제입니다.

## 실행

```bash
python3 -m pip install -r requirements.txt
python3 did_vc_demo.py
```

Python 3.13.18, cryptography 50.0.1에서 확인했습니다. 외부 패키지는 cryptography 하나이며, base58·base64url·JWT 서명은 표준 라이브러리로 직접 구현했습니다. 네트워크는 쓰지 않습니다. did:web 문서와 상태 목록은 메모리 사전(`FAKE_WEB`, `STATUS_SERVER`)에서 읽습니다.

## 하는 일

1. Ed25519 공개 키로 did:key를 만들고(0xed01 + base58btc `z`), 명세 예시 DID를 디코드·재인코드해 같은지 확인
2. did:key를 DID 문서로 해석하고, 잘못된 DID와 지원하지 않는 method의 오류 확인
3. did:web 식별자를 HTTPS URL로 바꾸는 규칙
4. Bitstring Status List(131,072비트, GZIP, base64url `u`)를 VC로 발급
5. VC를 `vc+jwt`로 발급하고, 보유자가 nonce·aud를 넣은 `vp+jwt`로 감싸 제출
6. 검증자가 DID를 해석해 서명, 검증 관계, 유효 기간, nonce, 상태 비트를 확인
7. 재전송, 변조, 다른 키, 발급자 사칭, 남의 VC, aud 불일치, 만료, 폐지, 상태 목록 바꿔치기 실패 확인

키는 실행할 때마다 새로 만들므로 DID 값은 매번 다릅니다. 학습용이며 제품 코드로 쓰지 마세요.
