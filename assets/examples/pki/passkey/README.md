# 패스키(WebAuthn) 등록·로그인 검증 예제

블로그 글 [패스키: WebAuthn 등록·로그인 검증과 iOS 구현](https://yepark.github.io/pki/passkey/)의 실습 파일이다.

- `passkey_demo.py`: 소프트웨어 인증기(P-256 키)와 최소 RP 검증기를 한 파일에 담았다. 같은 응답을 py_webauthn(`webauthn` 패키지)에도 넣어 결과를 비교한다.

## 실행

```bash
python3 -m pip install -r requirements.txt
python3 passkey_demo.py
```

Python 3.13.18, webauthn 3.0.1, cryptography 50.0.1, cbor2 6.3.0에서 실행했다.

## 확인하는 것

1. 등록 옵션, clientDataJSON, attestationObject(`fmt: none`), authenticatorData의 각 필드
2. 등록·로그인 검증이 직접 만든 검증기와 py_webauthn에서 모두 통과하는지
3. 잘못된 origin, 다른 rpId, 응답 재전송, UV 없음, 서명 변조, UV 비트 조작, BE 없는 BS가 어디서 거부되는지
4. 동기화 패스키의 signCount 0과, 기기에 묶인 키의 카운터로 복제를 잡는 경우

키, challenge, 서명은 실행할 때마다 새로 만들어지므로 일부 값은 매번 다르다. 학습용 코드이며 실제 서비스에는 검증된 라이브러리를 쓴다.
