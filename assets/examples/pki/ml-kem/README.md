# ML-KEM 실행 예제

블로그 글 [ML-KEM 직접 돌려 보기](https://yepark.github.io/pki/ml-kem/)의 예제다.

## 실행

```bash
python3 -m pip install -r requirements.txt
python3 mlkem_demo.py
python3 ek_check.py
```

Python 3.13.18, cryptography 50.0.1(내장 OpenSSL 4.0.2)에서 확인했다.

## 확인하는 것

1. 라이브러리가 제공하는 파라미터 세트 (ML-KEM-768, ML-KEM-1024)
2. 키 생성, 캡슐화, 역캡슐화와 각 값의 바이트 크기, X25519와 비교
3. 개인 키를 64바이트 시드로 저장하고 다시 불러오기
4. 암호문 1바이트 변조 시 예외 없이 다른 공유 비밀이 나오는 암묵적 거부
5. 다른 개인 키로 역캡슐화할 때의 결과
6. 공유 비밀을 HKDF로 AES-256-GCM 키로 바꿔 암복호화, 변조 시 InvalidTag
7. 연산당 시간 (실행 환경마다 다르다)
8. `ek_check.py`: 계수가 범위를 벗어난 캡슐화 키를 `from_public_bytes`가 거부하는지 (FIPS 203 7.2절 검사)

키, 공유 비밀, 시간 값은 실행할 때마다 달라진다. 크기와 True/False 결과는 같아야 한다.
예제는 임시 키만 만들고 파일에 아무것도 저장하지 않는다.
