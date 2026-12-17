# MDM 푸시 인증서 요청과 ADE 서버 토큰 흐름 예제

블로그 글 [Apple MDM 신청 방법](https://yepark.github.io/ios/mdm/apply/)의 실행 예제다.

## 무엇을 하나

1. 고객 MDM 인스턴스가 개인 키와 CSR을 만든다.
2. 벤더가 CSR(DER)에 SHA256WithRSA로 서명하고, `PushCertRequestCSR`, `PushCertCertificateChain`, `PushCertSignature` 세 키를 담은 plist를 만든 뒤 Base64로 인코딩한다.
3. 포털이 할 법한 검사(CSR 서명, SHA-2, PEM 줄 길이, 체인, 벤더 서명)를 해 본다. 변조, 루트 누락도 시험한다.
4. 발급된 푸시 인증서(모형)에서 공개 키 일치와 토픽(subject UID)을 확인한다.
5. 갱신(Renew)과 새로 만들기(Create)로 받은 인증서의 토픽을 비교한다.
6. ABM에 올릴 서버 공개 키 인증서를 만들고, S/MIME로 암호화된 서버 토큰(모형)을 서버 개인 키로 연다.

## 주의

- 벤더 인증서, WWDR 중간 인증서, Apple 루트, Apple이 발급한 푸시 인증서, 서버 토큰은 모두 스크립트가 직접 만든 **모형**이다. 이름에 `STAND-IN`을 붙였다.
- 아무것도 Apple로 보내지 않는다. 네트워크를 쓰지 않는다.
- 실제 포털의 내부 검사 방식은 공개돼 있지 않다. 3단계는 Apple 문서에 적힌 요구 사항을 코드로 옮긴 것이다.

## 실행

```bash
python3 -m pip install -r requirements.txt
python3 push_csr_demo.py out
```

`out/` 폴더에 CSR, 요청 plist, Base64 업로드 파일, 모형 푸시 인증서, 서버 공개 키, 모형 토큰이 생긴다. Python 3.13.18, cryptography 50.0.1에서 확인했다.

## 참고

- Apple: Setting up push notifications for your device management customers
- Apple: Authenticating for Automated Device Enrollment, Examining server tokens
