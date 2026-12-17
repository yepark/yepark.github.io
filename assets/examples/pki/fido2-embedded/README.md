# FIDO2·CTAP과 FDO 바우처 예제

```bash
python3 -m pip install -r requirements.txt
python3 ctap2_demo.py
python3 fdo_voucher_demo.py
```

Python 3.13.18, cryptography 50.0.1, cbor2 6.3.0에서 2026-12-17 실행했다.

- `ctap2_demo.py`: 소프트웨어 인증기가 authenticatorGetInfo(0x04), authenticatorMakeCredential(0x01), authenticatorGetAssertion(0x02) 응답을 CTAP2 정규 CBOR로 만들고, 플랫폼 쪽에서 상태 바이트, CBOR 맵, authenticator data, COSE 키, packed 증명 서명을 읽고 검증한다. 맵 키 번호는 CTAP 2.3 / 2.0 규격을 따른다. USB HID·NFC·BLE 전송(패킷 분할, 채널)은 다루지 않는다.
- `fdo_voucher_demo.py`: FDO 소유권 바우처의 "직전 소유자가 다음 소유자 키에 서명하는 사슬" 개념만 재현한 **단순화 예제**다. 실제 FDO의 OVHeader·OVEntries·COSE_Sign1 형식이 아니며, DI·TO0·TO1·TO2 네트워크 프로토콜도 구현하지 않는다.

모든 키와 인증서는 실행할 때 메모리에서 새로 만든다. AAGUID `0123456789abcdef0123456789abcdef`는 예제용 값이며 실제 제품을 가리키지 않는다. 실제 보안 키나 기기에 연결하지 않는다.
