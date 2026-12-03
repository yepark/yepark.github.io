# 암호 알고리즘과 입력 인코딩의 경계

Python 3.9 이상과 OpenSSL 3.x가 필요하다. Python 외부 패키지는 없다.

```bash
python3 aria_vectors.py
python3 vid_encoding.py
```

macOS 기본 `openssl`이 LibreSSL이면 OpenSSL 3.x 경로를 지정한다.

```bash
OPENSSL=/opt/homebrew/opt/openssl@3/bin/openssl python3 aria_vectors.py
OPENSSL=/opt/homebrew/opt/openssl@3/bin/openssl python3 vid_encoding.py
```

OpenSSL 3.6.3 / Python 3.9.6 / macOS에서 2026-12-03 실행했다.

`aria_vectors.py`는 RFC 5794에 공개된 테스트 키·평문·암호문 벡터 세 개를 비교하고 복호화를 확인한다. ECB는 단일 블록 알고리즘 검증에만 사용한다. CBC 예제는 IV 변조가 복호화 오류 없이 평문을 바꿀 수 있음을 보인다. 키·평문·IV는 전부 공개 실습 데이터다. 이 스크립트는 제품용 암호화 API가 아니며 명령행 인수로 실제 비밀 키를 넘기면 안 된다.

`vid_encoding.py`는 행정안전부의 2026년 11월 「행정전자서명 프로파일 및 알고리즘 상세서」에 있는 `HashContent` 구조만 합성 데이터로 인코딩한다. 주민등록번호 유효성 검사, VID 생성, EVID 암호화, 인증서 신뢰 검증, 인증기관 연동은 구현하지 않는다. SHA-256 출력은 입력 차이를 보는 지문이며 VID가 아니다.
