# Alamofire 실습

Swift 6.4 이상, Python 3, macOS 12 이상에서 실행한다. 첫 실행은 GitHub에서 Alamofire 5.12.2를 내려받는다.

```bash
python3 run.py
```

실행기는 빈 로컬 포트에서 테스트 서버를 열고 Swift 패키지를 실행한 뒤 서버를 닫는다. pip 설치와 별도 API 키는 필요 없다.

- `AlamofireStudy/Package.swift`: 정확히 5.12.2를 지정한 SwiftPM 설정.
- `AlamofireStudy/Package.resolved`: 실행에서 해결한 의존성 버전과 커밋.
- `AlamofireStudy/Sources/AlamofireStudy/TodoAPI.swift`: 앱으로 가져갈 모델과 클라이언트.
- `AlamofireStudy/Sources/AlamofireStudy/Study.swift`: 성공과 실패를 실행하고 검사하는 명령행 프로그램.
- `run.py`: 로컬 HTTP 서버와 실행기. iOS 앱에는 넣지 않는다.

기본 빌드 결과는 패키지 안 `.build`에 생긴다. 별도 경로를 쓰려면 `ALAMOFIRE_SCRATCH_PATH` 환경 변수를 지정한다. `.build`와 의존성 소스는 배포 파일에 포함하지 않았다.

2026-12-02, macOS 27.2.1 arm64, Apple Swift 6.4.2, Python 3.9.6에서 다음 출력을 확인했다. 빌드 진행 메시지는 생략했다.

```text
GET query: done=false, q=장보기 & 우유 -> 1 todo
POST JSON: id=2, title=Alamofire 공부
HTTP 400: 요청 값을 확인하세요 / title=제목을 입력하세요
HTTP 502: non-JSON body preserved
HTTP 200 malformed JSON: serialization
Connection closed without response: transport
Task.cancel(): CancellationError
GET 503 -> 503 -> 200: 3 attempts
POST 503: 1 attempt, no automatic retry
All checks passed
Fixture verified: GET attempts=3, POST attempts=1, slow request received
```

서버는 한글과 `&`를 포함한 쿼리의 원문, `done=false`, JSON 요청 Content-Type, 실제 재시도 횟수를 검사한다. 취소 테스트는 2초 뒤 응답하는 요청이 1.5초 이내에 취소 오류로 끝나는지도 검사한다. 모든 요청은 `127.0.0.1`에 보낸다.

iOS 화면, 실제 기기, ATS 설정, 인증 갱신, 배포 서버는 검증 범위에 포함하지 않는다. 앱에서는 HTTPS API 주소와 서버의 실제 응답 형식에 맞춰 사용한다.

[설명 글](https://yepark.github.io/ios/urlsession/)
