# FIDO UAF 1.2와 U2F 1.2 메시지 예제

```bash
python3 -m pip install -r requirements.txt
python3 uaf_demo.py
python3 u2f_demo.py
```

Python 3.13.18, cryptography 50.0.1에서 2026-12-17 실행했다.

- `uaf_demo.py`: 소프트웨어 UAF 인증기, FIDO 클라이언트, UAF 서버를 한 파일에 두고 등록(Reg), 인증(Auth), 거래 확인, 등록 해제(Dereg)를 실행한다. 등록·인증 어서션은 UAF 1.2 규격의 실제 TLV 태그 값(0x3E01, 0x3E03, 0x2E0B 등)과 little-endian 태그·길이, RAW 서명(r||s 64바이트), X9.62 RAW 공개 키(65바이트)를 쓴다. UAF 메시지 JSON은 필요한 필드만 쓴 **단순화 형식**이고, Trusted Facet List는 HTTPS 대신 메모리의 JSON을 쓰며, 메타데이터는 MDS BLOB 대신 AAID별 루트 인증서 사전이다.
- `u2f_demo.py`: U2F Raw Message Formats 1.2의 등록 응답(0x05 | 공개 키 | 키 핸들 길이 | 키 핸들 | 증명 인증서 | 서명)과 인증 응답(사용자 존재 | 카운터 | 서명)을 바이트 단위로 만들고 검증한다. 키 핸들을 만드는 방식(AES-GCM으로 개인 키를 감싸고 application parameter를 AAD로 묶음)은 규격이 정하지 않는 부분이라 한 가지 예를 골랐다. APDU·HID 전송은 생략했다.

AAID `FFFF#0001`과 인증서는 모두 예제용이다. 키와 인증서는 실행할 때마다 새로 만들고 파일로 저장하지 않는다. DER 서명 길이 때문에 인증서·서명 길이는 실행마다 1~2바이트 달라질 수 있다.
