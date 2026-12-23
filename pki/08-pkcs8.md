---
title: "개인 키 파일의 PKCS #1·#8·SEC 1 형식과 PBES2 보호 검증"
description: "RSA·EC 개인 키 형식과 공개 키의 바깥 구조를 구분하고 PBES2·PBKDF2 파라미터, 변환 후 키 일치와 패스워드 실패를 OpenSSL로 검증합니다."
parent: "보안"
study_group: formats
nav_order: 17
permalink: /pki/pkcs8/
date: 2026-11-17
last_modified_at: 2026-12-04
seo:
  type: BlogPosting
last_modified_date: 2026-12-04
tags: [PKI, PKCS8, Private-Key, RFC5958]
redirect_from:
  - /pki/pkcs/pkcs8/
  - /pki/pkcs2/
  - /pki/pkcs/pkcs2/
  - /pki/pkcs4/
  - /pki/pkcs/pkcs4/
  - /pki/pkcs5/
  - /pki/pkcs/pkcs5/
---

# 개인 키 파일의 PKCS #1·#8·SEC 1 형식과 PBES2 보호 검증
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/762ef7d4-28a6-4cd1-b0a2-f27f37a6627f/artifact/e94691e5-ed26-46c2-9274-cf791ff4cada" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 21분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

한 라이브러리는 `BEGIN RSA PRIVATE KEY`를 받고 다른 라이브러리는 `BEGIN PRIVATE KEY`를 요구한다. 둘 다 같은 RSA 키일 수 있다. 하지만 PEM 머리글만 고쳐서는 형식이 바뀌지 않는다. **키 알고리즘, 키를 담는 구조, 그 구조의 암호화 여부**를 나눠 확인해야 한다.

파일 가져오기에 실패할 때는 암호 알고리즘을 바꾸기 전에 이 세 층부터 본다. 여기서는 RSA와 EC 키를 서로 다른 형식으로 내보내고, 변환 전후의 공개 키를 같은 DER 표현으로 비교한다. 이어 개인 키를 비밀번호로 보호한 PBES2 파일의 파라미터와 복호화 결과를 검사한다.

## 먼저 파일의 종류를 구분한다

| PEM 머리글 | 담는 구조 | 확인할 것 |
| --- | --- | --- |
| `RSA PRIVATE KEY` | PKCS #1의 RSA 전용 개인 키 | RSA 정수 필드와 키 용도 |
| `EC PRIVATE KEY` | SEC 1 계열 ECPrivateKey | 곡선과 공개 점 표현 |
| `PRIVATE KEY` | 암호화되지 않은 PKCS #8 계열 | 알고리즘 식별자와 안쪽 개인 키 |
| `ENCRYPTED PRIVATE KEY` | EncryptedPrivateKeyInfo | KDF·암호 파라미터와 암호문 |
| `PUBLIC KEY` | SubjectPublicKeyInfo | 알고리즘 식별자와 공개 키 |
| `RSA PUBLIC KEY` | RSA 전용 공개 키 | 모듈러스와 공개 지수 |
| `CERTIFICATE` | X.509 인증서 | 주체·공개 키·발급자 서명 |
{: .compare}

PEM은 바이트를 Base64와 머리글로 감싼 텍스트 표현이다. DER는 ASN.1 구조를 바이트로 인코딩하는 규칙이다. 같은 키라도 상자가 다르면 파일 바이트는 달라진다. 반대로 확장자만 `.pem`에서 `.der`로 바꾸는 것은 인코딩 변환이 아니다.

PKCS #8의 PrivateKeyInfo는 버전, 알고리즘 식별자, 알고리즘별 개인 키 바이트와 선택 속성을 담는다. RSA 전용 정수 필드를 다시 정의하지 않고 그 구조를 안쪽에 담는다. RFC 5958의 OneAsymmetricKey는 선택 공개 키 등을 포함하도록 이 계열을 확장한다. 가져오는 라이브러리가 어떤 버전을 지원하는지는 별도 확인 대상이다.

## 내려받아 한 번의 실행 안에서 비교한다

[전체 재현 소스 다운로드](/assets/examples/pki/interoperability.zip)를 풀고 실행한다. OpenSSL 3.6.3, Python 3.13.18에서 확인했다. 이 파일의 키 형식 실험은 Python 표준 라이브러리와 OpenSSL을 사용한다. 같은 압축 파일의 PKCS #12 실험에는 requirements.txt의 cryptography가 필요하다.

```bash
OPENSSL=/opt/homebrew/opt/openssl@3/bin/openssl python3 key_formats.py
```

OpenSSL 3.x가 PATH에 있으면 환경 변수는 생략한다. 스크립트는 임시 디렉터리에 실습용 키를 만들고 종료 시 삭제한다. 개인 키 값이나 파생 키는 출력하지 않는다. 아래 `run`은 다운로드 소스의 OpenSSL 실행 함수이며, 실패 종료 코드와 timeout을 확인한다.

## RSA 전용 형식과 공통 컨테이너를 비교한다 {#rsa-legacy-formats}

```python
run(folder, "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048", "-out", "rsa8.pem")
run(folder, "rsa", "-in", "rsa8.pem", "-traditional", "-out", "rsa1.pem")
run(folder, "pkey", "-in", "rsa8.pem", "-pubout", "-out", "spki.pem")
run(folder, "rsa", "-in", "rsa8.pem", "-RSAPublicKey_out", "-out", "rsa-public.pem")
headers = []
for filename in ("rsa8.pem", "rsa1.pem", "spki.pem", "rsa-public.pem"):
    headers.append((Path(folder) / filename).read_text().splitlines()[0])
assert headers == ["-----BEGIN PRIVATE KEY-----", "-----BEGIN RSA PRIVATE KEY-----",
                   "-----BEGIN PUBLIC KEY-----", "-----BEGIN RSA PUBLIC KEY-----"]
assert public_der(folder, "rsa8.pem") == public_der(folder, "rsa1.pem")
print("RSA PKCS1/PKCS8 public-key equality=ok")
spki = run(folder, "pkey", "-pubin", "-in", "spki.pem", "-outform", "DER").stdout
raw = run(folder, "pkey", "-pubin", "-in", "rsa-public.pem", "-outform", "DER").stdout
assert spki == raw == public_der(folder, "rsa8.pem")
print("RSA public-key wrappers normalize to same SPKI=ok")
```

`-traditional`은 이 RSA 키를 PKCS #1 개인 키 구조로 내보낸다. `-RSAPublicKey_out`은 공개 키도 RSA 전용 구조로 만든다. 반면 `pkey -pubout`은 알고리즘 정보를 가진 SubjectPublicKeyInfo를 만든다.

네 파일의 머리글이 예상한 형태인지 검사한 뒤, 같은 형식의 공개 키로 다시 읽어 바이트가 일치하는지 확인했다. 개인 키 파일 두 개의 전체 바이트를 직접 비교하지 않은 이유는 바깥 구조가 다르기 때문이다. 이 비교는 키가 유지됐는지를 확인하며, 인증서 소유자나 발급자의 신뢰를 검증하는 절차는 아니다.

옛 PKCS 문서에서 #2의 다이제스트와 #4의 RSA 키 문법을 만나면, 현재 구현은 RFC 8017의 RSA 인코딩·키 구조와 사용하는 해시 표준을 확인한다. 오래된 번호를 별도의 새 파일 형식으로 선택하지 않는다. RSA 서명 알고리즘과 PSS 파라미터는 [RSA와 PKCS #1](/pki/rsa/)에서 다룬다.

## EC 키도 같은 문제를 가진다

실험은 P-256 키를 PKCS #8로 만들고 `openssl ec`로 EC 전용 형식도 내보낸다. 두 파일을 공개 키 SPKI로 정규화했을 때 같았다. `EC PRIVATE KEY`와 `PRIVATE KEY`가 다르다고 해서 다른 키가 생긴 것은 아니다.

다만 같은 키를 파일로 표현할 수 있다는 사실과 특정 앱 API가 그 파일을 읽는다는 사실은 다르다. API가 PEM, DER 컨테이너, 원시 EC 키 바이트 중 무엇을 요구하는지 확인해야 한다. 이 실험은 OpenSSL 가져오기를 검사하며 iOS Security·CryptoKit의 모든 가져오기 조합을 검증하지 않는다.

## 비밀번호 보호는 PKCS #5의 PBES2 층이다 {#pbes2}

PKCS #8에 담았다는 이유만으로 비밀이 보호되지는 않는다. `ENCRYPTED PRIVATE KEY`의 바깥 구조는 어떻게 암호화했는지와 암호문을 담는다. PBES2는 비밀번호에서 키를 만드는 KDF와 데이터를 암호화하는 방식을 함께 지정한다.

이 실습은 PBKDF2-HMAC-SHA256, AES-256-CBC와 반복 횟수 200000을 명시했다. 반복 횟수는 파라미터를 읽고 왕복을 검증하기 위한 **실습값**이며 운영 권장값이나 측정된 안전성 수치가 아니다.

```python
run(folder, "pkcs8", "-topk8", "-in", "rsa8.pem", "-out", "encrypted.pem",
    "-v2", "aes-256-cbc", "-v2prf", "hmacWithSHA256", "-iter", "200000", "-passout", password)
assert (Path(folder) / "encrypted.pem").read_text().startswith("-----BEGIN ENCRYPTED PRIVATE KEY-----")
structure = run(folder, "asn1parse", "-in", "encrypted.pem").stdout.decode()
for expected in ("PBES2", "PBKDF2", "hmacWithSHA256", "aes-256-cbc", "030D40"):
    assert expected in structure, expected
assert public_der(folder, "encrypted.pem", password) == spki
run(folder, "pkey", "-in", "encrypted.pem", "-passin", wrong, "-noout", success=False)
print("PBES2/PBKDF2-HMAC-SHA256/AES-256-CBC iterations=200000")
print("encrypted-key roundtrip=ok; wrong password=rejected")
```

`asn1parse` 결과에서 PBES2, PBKDF2, PRF와 암호 이름을 확인한다. 반복 횟수 200000의 ASN.1 정수 출력은 16진수 `030D40`이었다. 올바른 패스워드로 읽은 공개 키는 원본과 같았고, 잘못된 패스워드는 거부됐다.

1. **암호화 내보내기** `pkcs8 -topk8`에 PBKDF2-HMAC-SHA256, AES-256-CBC, 반복 횟수 200000을 지정한다
2. **머리글 확인** 파일이 `ENCRYPTED PRIVATE KEY`로 시작하는지 본다
3. **구조 확인** `asn1parse` 결과에서 PBES2, PBKDF2, PRF, 암호 이름, `030D40`을 찾는다
4. **올바른 패스워드로 읽은 공개 키가 원본과 같나?**
   - 일치: 왕복 성공
5. **잘못된 패스워드로 열리나?**
   - 거부: 예상한 결과다
6. **결과** 보호 파라미터와 왕복 결과를 출력한다
{: .logic-flow data-title="PBES2 보호 파일을 검사하는 흐름"}

PBES2라는 이름만으로 메시지 인증이 보장되지는 않는다. 여기서 고른 CBC 암호화와 패딩 검사는 AEAD 인증 태그와 다르다. 잘못된 패스워드를 거부했다는 이 실험을 모든 암호문 변조를 검출한다는 증거로 확대하지 않는다. [패딩과 무결성](/pki/padding/)에서 이 차이를 재현한다. PKCS #5의 PBMAC1은 비밀번호로 MAC 키를 유도해 인증하는 별도 구성이다.

## 같은 화면의 비밀번호도 다른 바이트일 수 있다

PBKDF2의 입력에는 비밀번호 바이트, salt, PRF, 반복 횟수와 필요한 출력 길이가 있다. salt는 비밀번호별 계산을 분리하는 값이며 암호문의 IV와 역할이 다르다. 둘 다 비밀이 아니어도 파일에 정확히 보존해야 한다.

스크립트는 `café`의 합성 문자와 분해된 유니코드 표현을 UTF-8로 바꾸면 다른 입력이 되고, 같은 salt에서도 다른 키가 나옴을 확인한다. 어느 정규화 정책이 맞는지는 저장 형식의 계약이다. 복호화 단계에서 임의로 정규화 방식을 추가하면 예전 파일과 호환되지 않을 수 있다.

실제 비밀번호는 명령행 인수 `pass:...`에 넣지 않았다. 스크립트는 0600 파일로 공개된 실습 비밀번호를 전달하고, 자식 프로세스의 umask를 077로 제한한다. 운영 시스템은 비밀 입력·수명·백업·키 저장소 정책도 별도로 설계해야 한다.

로그인 비밀번호 저장과 파일 복호화도 구분한다. 로그인은 제출한 비밀번호가 맞는지 확인하면 되지만, 개인 키 파일은 원래 키 바이트를 복원해야 한다. 로그인 검증은 [Argon2id의 저장과 갱신](/pki/argon2id-password-storage/)에서 다룬다. 반복 횟수를 늘려도 약한 비밀번호의 후보 수 자체가 늘지는 않으며, 외부 파일의 과도한 KDF 비용에는 자원 한계를 둬야 한다.

## 실제 결과와 연동 진단 순서

```text
OpenSSL 3.6.3 9 Jun 2026
RSA PKCS1/PKCS8 public-key equality=ok
RSA public-key wrappers normalize to same SPKI=ok
EC SEC1/PKCS8 public-key equality=ok
PBES2/PBKDF2-HMAC-SHA256/AES-256-CBC iterations=200000
encrypted-key roundtrip=ok; wrong password=rejected
PBKDF2: changed password bytes or salt produce different keys=ok
```

형식이 맞지 않으면 API 입력이 PEM인지 DER인지부터 확인한다. 암호화된 파일이면 보호 알고리즘과 KDF 파라미터를 확인한다. 열기에 성공한 뒤에는 공개 키를 같은 표현으로 비교한다. 서명 실패가 남으면 원문·해시·서명 인코딩 파라미터를 따로 검사한다.

1. **형식이 맞나?**
   - 아니오: API 입력이 PEM인지 DER인지부터 확인한다
   - 예: 다음 단계로
2. **암호화된 파일인가?**
   - 예: 보호 알고리즘과 KDF 파라미터를 확인한다
   - 아니오: 다음 단계로
3. **열기 성공 후** 공개 키를 같은 표현으로 비교한다
4. **서명 실패가 남나?**
   - 예: 원문·해시·서명 인코딩 파라미터를 따로 검사한다
{: .logic-flow data-title="키 파일 연동 진단 순서"}

키와 인증서를 함께 옮겨야 한다면 [PKCS #12 신원 묶음](/pki/pkcs12/)으로 이어진다. 개인 키 컨테이너를 읽는 데 성공해도 인증서와 짝인지, 그 인증서를 신뢰할지는 아직 결정되지 않았다.

## 참고

- [RFC 8017: RSA 키 문법과 인코딩](https://www.rfc-editor.org/rfc/rfc8017.html)
- [RFC 5958: Asymmetric Key Packages](https://www.rfc-editor.org/rfc/rfc5958.html)
- [RFC 8018: PBKDF2·PBES2·PBMAC1](https://www.rfc-editor.org/rfc/rfc8018.html)
- [RFC 7468: 텍스트 인코딩과 PEM 라벨](https://www.rfc-editor.org/rfc/rfc7468.html)
- [OpenSSL 3.6 pkcs8 옵션](https://docs.openssl.org/3.6/man1/openssl-pkcs8/)
- [OpenSSL 3.6 pkey 옵션](https://docs.openssl.org/3.6/man1/openssl-pkey/)
