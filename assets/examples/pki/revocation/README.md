# 인증서 폐기 확인: CRL과 OCSP

글: [인증서 폐기 확인: CRL과 OCSP를 직접 띄워 보고 응답을 믿는 조건 정하기](https://yepark.github.io/pki/revocation/)

2027-01-01(한국 시간) OpenSSL 3.0.13, Python 3.13.18, cryptography 50.0.1에서 실행했다.
`run.sh`는 로컬 포트 8897, 8899(OCSP 응답기), 8443(TLS 서버)을 잠깐 쓰고 끝나면 닫는다.

```bash
./run.sh                      # work/ 에 학습용 CA·인증서·CRL·OCSP 응답을 만들고 10가지 경우를 출력
python3 -m unittest -v test_check_ocsp   # run.sh 다음에 실행
python3 crl_size.py           # 폐기 수에 따른 CRL 크기
```

| 파일 | 내용 |
| --- | --- |
| `ca.cnf` | `openssl ca` 설정. 리프, OCSP 위임 서명, EKU 없는 서명 인증서의 확장 |
| `run.sh` | CRL 검증 4가지, OCSP 질의·nonce·서명자·시간 검사, 스테이플링 |
| `check_ocsp.py` | 응답을 받아들이기 전 검사: 서명자 권한, 서명, CertID, thisUpdate·nextUpdate, nonce |
| `test_check_ocsp.py` | 위 검사가 각 실패를 거절하는지 보는 테스트 8개 |
| `crl_size.py` | 폐기 항목 0~100,000개 CRL의 DER 크기 |

모든 키와 인증서는 실행할 때마다 새로 만든다. 학습용이며 실제 서비스에 쓰지 않는다.
