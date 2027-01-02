# 같은 정책을 Apple 프로파일·DDM·Android Management API 값으로 옮기기

글: [UEM: 모든 기기를 한 곳에서 관리하기](https://yepark.github.io/ios/mdm/uem/)

2027-01-02 Python 3.13.18, PyYAML 6.0.3에서 실행했다. 네트워크 없이 `sources/`의 파일만 읽는다.

```bash
python3 demo.py
```

`sources/`는 2027-01-02에 받은 공식 파일이다.

| 파일 | 받은 곳 |
| --- | --- |
| `com.apple.mobiledevice.passwordpolicy.yaml`, `com.apple.applicationaccess.yaml` | github.com/apple/device-management, release 브랜치 `mdm/profiles/` |
| `passcode.settings.yaml` | 같은 저장소 `declarative/declarations/configurations/` |
| `androidmanagement-v1.json` | Android Management API 디스커버리 문서 v1 (revision 20261216) |

Windows CSP는 이 실험에 넣지 않았다(기계로 읽을 공식 파일을 이 환경에서 받지 못함).
