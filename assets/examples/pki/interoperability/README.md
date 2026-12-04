# 키·인증서·서명 파일의 연동 경계

Python 3.13.18, cryptography 51.0.0, OpenSSL 3.6.3 / macOS에서 2026-12-04 실행했다.
OpenSSL 3.x와 Python 3.9 이상이 필요하다. 배포 운영체제별 가져오기 API는 검증하지 않았다.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
OPENSSL=/opt/homebrew/opt/openssl@3/bin/openssl .venv/bin/python run_all.py
```

OpenSSL 3.x가 PATH에 있으면 OPENSSL 지정은 생략할 수 있다. macOS 기본 LibreSSL과 구분한다.
각 파일을 같은 명령의 마지막 인자로 지정하면 세부 결과를 확인할 수 있다.

| 파일 | 확인하는 동작 |
| --- | --- |
| key_formats.py | RSA·EC 형식 변환, 공개 키 비교, PBES2 파라미터·패스워드 오류·KDF 입력 바이트 |
| cms_signatures.py | attached·detached 서명, 원문·속성 변조·신뢰 앵커 부재와 noverify의 차이 |
| certificate_policy.py | SAN·용도·기간·서명·신뢰 앵커·알 수 없는 critical 확장 |
| pkcs12_identity.py | PFX 보호 정보·비밀번호·키와 인증서 일치·체인·표시 이름 |
| dh_agreement.py | ffdhe2048 키 합의와 인증되지 않은 상대 공개 키 교체 |

run_all.py는 위 다섯 시나리오 스크립트를 별도 프로세스로 실행하는 unittest다.
다섯 테스트가 통과했으며 스크립트 내부에서 추가 왕복·거부 조건을 검사한다.
실험 결과를 응답 시간이나 보안 인증 수치로 해석하지 않는다.

모든 키와 인증서는 임시 디렉터리에 새로 생성하고 종료 시 삭제한다. OS 신뢰 저장소는 바꾸지 않는다.
서브프로세스의 umask는 077이다. 실습용 패스워드는 공개된 고정 값이며 0600 파일로 전달한다.
개인 키·공유 비밀·파생 키를 출력하지 않는다. 실험용 반복 횟수는 운영 권장값이나 벤치마크가 아니다.
실제 CA 신원 확인, HSM, OCSP·CRL, Keychain 가져오기, CMS 메일 전송, TLS 핸드셰이크는 구현하지 않는다.
원시 DH 결과는 비교에만 쓰며 애플리케이션 KDF와 상대 인증은 별도로 구현해야 한다.
