# PKCS #11 실습 (SoftHSM)

학습용 소프트웨어 토큰 SoftHSM으로 PKCS #11 호출 흐름과 흔한 실패를 실행한다.

확인한 환경: Ubuntu 24.04, SoftHSM 2.6.1, Python 3.13.18, python-pkcs11 0.10.1, cryptography 50.0.1

```sh
sudo apt-get install softhsm2          # Ubuntu
python3 -m pip install python-pkcs11 cryptography
sh setup.sh                             # 이 폴더 안에 tokens/와 softhsm2.conf를 만든다
SOFTHSM2_CONF=$PWD/softhsm2.conf python3 demo.py
```

- 모듈 경로가 다르면 `PKCS11_MODULE=/경로/libsofthsm2.so`로 지정한다.
- `setup.sh`의 PIN(1111, 2222)은 학습용이다. 실제 토큰 PIN을 코드나 명령줄에 두지 않는다.
- 다시 실행하려면 `tokens/`와 `softhsm2.conf`를 지우고 `setup.sh`부터 실행한다.
- `out.txt`는 위 환경에서 나온 출력이다.
