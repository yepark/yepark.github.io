# DDM 서버 쪽 최소 구현

블로그 글 [DDM: 선언형 기기 관리 구현](https://yepark.github.io/ios/mdm/ddm/)의 예제다.
MDM 서버가 DDM(Declarative Device Management)을 처리할 때 필요한 부분만 Python 표준 라이브러리로 만들었다.

| 파일 | 하는 일 |
| --- | --- |
| `ddm_server.py` | 선언 묶음에서 ServerToken·DeclarationsToken·TokensResponse·DeclarationItemsResponse를 만들고, `DeclarativeManagement` 체크인(plist)을 Endpoint별로 처리하고, 상태 보고로 선언별 적용 결과를 판정한다. `serve`로 로컬 HTTP 서버도 띄운다 |
| `declarations/` | 서버가 원하는 상태: 관리 선언 3개, 자산 1개, 구성 4개, 활성화 3개 |
| `make_samples.py` | `samples/`에 체크인 본문(plist)과 상태 보고(JSON)를 만든다 |
| `demo.py` | 로컬 HTTP 서버와 가짜 기기로 동기화, 변경, 상태 보고, 404 삭제까지 돌린다 |
| `check_schema.py` | Apple 공식 스키마(github.com/apple/device-management)로 선언을 검사한다. PyYAML 필요 |
| `samples/apple-client-capabilities.json` | Apple 저장소 `examples/declarative/status/management.client-capabilities/example1.json` 사본 (`samples/APPLE-LICENSE.txt`) |

## 실행

```bash
python3 make_samples.py
python3 ddm_server.py samples/checkin-1-tokens.plist samples/checkin-2-declaration-items.plist \
  samples/checkin-3-declaration-passcode.plist samples/checkin-4-declaration-missing.plist \
  samples/checkin-5-status.plist
python3 demo.py

# 선택: Apple 스키마 검사
git clone --depth 1 https://github.com/apple/device-management.git
python3 -m pip install -r requirements.txt
python3 check_schema.py device-management
```

## 주의

- 상태 보고 샘플의 값(어떤 선언이 왜 실패했는지)은 설명을 위해 Apple 스키마 모양에 맞춰 만든 가상의 값이다. 실제 기기가 보내는 이유 코드와 다를 수 있다.
- 요청 인증이 없다. 실제 서버는 기기 ID 인증서(mTLS)나 `Mdm-Signature` 헤더로 요청을 검증하고, 요청의 UDID·EnrollmentID가 그 인증서의 기기와 같은지 확인해야 한다.
- `demo.py`의 가짜 기기는 Apple 문서가 설명하는 순서를 흉내 낼 뿐, 실제 기기의 내부 동작과 같다는 보장은 없다.
