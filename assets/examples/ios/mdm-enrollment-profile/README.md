# MDM 등록 프로파일을 Apple 스키마로 검사하기

블로그 글 [MDM 등록: 프로파일, ADE(DEP), 사용자 등록](https://yepark.github.io/ios/mdm/enrollment/)의 예제다.
등록 프로파일(`.mobileconfig`)을 Python `plistlib`로 만들고, Apple이 공개한 페이로드 스키마(YAML)로 구조를 검사한다.

| 파일 | 하는 일 |
| --- | --- |
| `build_profile.py` | 최상위 `Configuration` + `com.apple.security.scep` + `com.apple.mdm` 페이로드로 `enrollment.mobileconfig`를 만든다. `IdentityCertificateUUID`는 SCEP 페이로드의 `PayloadUUID`를 가리킨다. 서명하지 않는다 |
| `check_profile.py` | 스키마로 필수 키, 값 타입, 형식(정규식), 허용 목록, 모르는 키, 페이로드 개수를 검사하고, `IdentityCertificateUUID` 참조와 `AccessRights` 비트를 확인한다. 이어서 일부러 망가뜨린 사본 13개를 검사한다 |
| `enrollment.mobileconfig` | `build_profile.py`가 만든 결과물(서명 안 함) |
| `schema/` | Apple `device-management` 저장소 YAML 4개의 사본과 라이선스, 출처(`SOURCE.txt`) |

## 실행

```bash
python3 -m pip install -r requirements.txt
python3 build_profile.py
python3 check_profile.py enrollment.mobileconfig
```

2026-12-31, Linux, Python 3.13.18, PyYAML 6.0.3에서 실행했다.
스키마는 `apple/device-management`의 `release` 브랜치를 같은 날 받은 것이다. 커밋 SHA는 받을 수 없어서 파일별 SHA-256을 `schema/SOURCE.txt`에 적었다.

## 검사 결과의 세 가지 표시

- `[스키마]`: YAML에 기계적으로 적힌 규칙(presence, type, format, rangelist, subkeys, repetition, `multiple`)
- `[설명문]`: YAML에는 정규식·범위로 없고 `content` 설명 문장에만 있는 규칙을 코드로 옮긴 것(`Topic` 접두어 `com.apple.mgmt.`, `AccessRights`의 0 금지, 2→1, 128→64 의존, 정의되지 않은 비트)
- `[참조]`: 같은 프로파일 안의 참조(`IdentityCertificateUUID`, `PayloadUUID`·`PayloadIdentifier` 중복)

## 하지 않는 것

- 기기에 설치하지 않는다. 실제 iOS가 이 프로파일을 받아들이는지는 확인하지 않았다.
- MDM 서버, SCEP 서버, APNs와 통신하지 않는다.
- `Topic`이 APNs 푸시 인증서의 토픽과 같은지는 알 수 없다. 인증서가 프로파일 밖에 있기 때문이다.
- 프로파일 서명(PKCS #7)은 만들지도 검사하지도 않는다.
- 스키마에 없는 iOS의 실제 동작(예: 설치 시 추가 검증)은 다루지 않는다.
