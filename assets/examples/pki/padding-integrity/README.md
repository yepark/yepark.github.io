# 패딩과 무결성의 차이

Python 3.13.18 / cryptography 51.0.0에서 2026-12-04 실행했다.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python padding_lab.py
```

7개 길이의 패딩 왕복, 잘못된 패딩 2종, 정상 패딩을 유지하는 CBC IV 변경,
GCM의 암호문·태그·nonce·AAD 변경 4종 거부를 검사한다.
매번 임시 난수 키를 만들고 출력하거나 파일에 저장하지 않는다. 외부 서비스에 요청하지 않는다.
CBC 코드는 인증 없는 암호화의 실패를 보여 주기 위한 실험이며 제품용 암호화 API가 아니다.
GCM의 키 수명과 서비스 전체의 nonce 고유성 관리까지 구현한 예제는 아니다.
