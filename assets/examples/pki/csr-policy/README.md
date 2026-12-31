# 남이 보낸 CSR을 그대로 발급하면

블로그 글 [PKCS #10 CSR 만들고 열어 보기](https://yepark.github.io/pki/pkcs10/)의 실험이다.
요청자가 CSR에 `basicConstraints CA:TRUE`, `keyCertSign`, 검토하지 않은 도메인을 넣었을 때
시험용 CA가 `openssl x509 -req -copy_extensions`로 발급하면 무엇이 생기는지 본다.

| 파일 | 하는 일 |
| --- | --- |
| `lab.sh` | 임시 폴더에서 시험용 CA, CSR, 발급, 하위 인증서 서명, 체인 검증, `-extfile` 비교, `challengePassword` 확인까지 돌리고 지운다 |
| `review_csr.py` | `cryptography`로 CSR을 읽어 정책(허용 도메인, CA 권한 거부, 모르는 확장 거부, `challengePassword` 경고)과 비교한다 |
| `out.txt` | 아래 환경에서 `sh lab.sh`를 돌린 출력 |

## 실행

```bash
python3 -m pip install cryptography
sh lab.sh
```

2026-12-31, Linux, OpenSSL 3.0.13, Python 3.13.18, cryptography 50.0.1에서 실행했다. 키는 실행할 때마다 새로 만든다.

## 하지 않는 것

- 실제 공인 CA나 사설 CA 제품(EJBCA, step-ca 등)의 정책 엔진은 시험하지 않았다. `openssl x509 -req`의 동작만 본다.
- 브라우저·운영체제의 인증서 검증은 하지 않았다. 체인 검증은 `openssl verify` 결과다.
- `openssl ca` 명령의 `copy_extensions` 설정은 다루지 않았다.
- 이름 제약(nameConstraints), 경로 길이(pathLenConstraint), 폐기 확인은 다루지 않았다.
