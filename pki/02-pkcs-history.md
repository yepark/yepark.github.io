---
title: "오래된 PKCS #2·#4 문서를 현재 RSA 형식으로 읽기"
description: "폐기된 PKCS #2·#4의 내용을 현재 RSA 표준과 연결하고, OpenSSL로 PKCS #1·PKCS #8 개인 키와 두 공개 키 형식을 변환해 같은 키인지 확인합니다."
parent: "보안"
study_group: historical
nav_order: 24
permalink: /pki/pkcs2/
redirect_from:
  - /pki/pkcs/pkcs2/
  - /pki/pkcs4/
  - /pki/pkcs/pkcs4/
date: 2026-11-17
first_written: 2026-11-17
last_modified_at: 2026-12-02
last_modified_date: 2026-12-02
seo:
  type: BlogPosting
tags: [PKI, PKCS2, PKCS4, RSA, OpenSSL, PEM]
---

# 오래된 PKCS #2·#4 문서를 현재 RSA 형식으로 읽기
{: .no_toc }

{% include article-toc.md %}

RSA 개인 키를 받았는데 한 파일은 `BEGIN RSA PRIVATE KEY`, 다른 파일은 `BEGIN PRIVATE KEY`로 시작한다. 둘 다 RSA 키일 수 있지만 안쪽 구조는 다르다. 확장자를 바꾸거나 머리글만 고쳐서는 상대 프로그램이 기대하는 형식으로 변환되지 않는다.

오래된 문서에 나오는 PKCS #2와 #4도 이 구분과 연결된다. 현재 구현에서는 두 번호의 규격을 새로 선택하지 않고, RSA 서명과 키 구조를 다루는 PKCS #1과 키를 담는 PKCS #8을 확인한다.

## 폐기된 번호를 현재 문서에 연결한다

| 오래된 이름 | 다루던 영역 | 현재 확인할 문서 |
| --- | --- | --- |
| PKCS #2 | RSA와 함께 사용하는 메시지 다이제스트 | PKCS #1의 서명 인코딩과 해당 해시 표준 |
| PKCS #4 | RSA 키의 표현 문법 | PKCS #1의 `RSAPublicKey`, `RSAPrivateKey` |

RSA Laboratories의 1993년 기술 문서 *An Overview of the PKCS Standards*는 첫 페이지 각주에서 PKCS #2와 #4가 PKCS #1로 통합됐다고 설명한다. RFC 8017 부록 A.1에는 현재 RSA 키 문법이, §8에는 서명 방식이 있다. 번호의 대응 관계만으로 오래된 시스템과의 호환성을 판단할 수는 없다. 실제 파일 구조, 알고리즘 식별자와 파라미터를 확인해야 한다.

메시지 다이제스트는 해시 함수로 계산한 값이다. 누구나 계산할 수 있어 해시 일치만으로 작성자를 확인하지 못한다. 서명 방식과 키 신뢰 확인은 [RSA와 PKCS #1](/pki/rsa/)에서 이어 읽는다.

## PEM 머리글과 안쪽 구조를 구분한다

**ASN.1**은 필드의 타입과 순서를 적는 언어다. **DER**는 그 구조를 바이트로 인코딩하는 규칙이다. **PEM**은 바이트를 Base64 텍스트와 머리글로 감싼 표현이다.

이번 실습에서 만들 파일은 다음 네 가지다. 모두 같은 RSA 키 쌍에서 나온다.

| 파일 머리글 | 안쪽 구조 | 담는 값 |
| --- | --- | --- |
| `BEGIN PRIVATE KEY` | PKCS #8 | 알고리즘 식별자와 개인 키 |
| `BEGIN RSA PRIVATE KEY` | PKCS #1 | RSA 개인 키의 정수 필드 |
| `BEGIN PUBLIC KEY` | SubjectPublicKeyInfo | 알고리즘 식별자와 공개 키 |
| `BEGIN RSA PUBLIC KEY` | PKCS #1 | 모듈러스 `n`과 공개 지수 `e` |

PKCS #1 개인 키에는 `n`, `e`, 개인 지수 `d`, 소수 `p`, `q`와 CRT 연산용 값이 들어간다. CRT는 개인 키 연산을 나눠 계산하는 방법이다. 이 값들도 개인 키와 함께 보호해야 한다. 여기서는 개인 키의 정수 값을 출력하지 않는다.

## 같은 키를 네 가지 파일로 만든다

macOS에서 OpenSSL 3.6.3으로 아래 명령을 실행했다. `openssl version`으로 버전을 확인한다. macOS에 기본으로 있는 LibreSSL 대신 OpenSSL 3.x를 사용하는 실습이다.

{: .warning }
아래 명령은 암호화하지 않은 실습용 개인 키를 만든다. 운영 키를 넣지 않는다. 명령 전체를 괄호 안의 별도 셸에서 실행하고, 종료할 때 임시 폴더를 삭제한다.

```bash
(
  set -eu
  umask 077
  key_dir=$(mktemp -d)
  trap 'rm -rf "$key_dir"' EXIT
  cd "$key_dir"

  openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out pkcs8.pem
  openssl rsa -in pkcs8.pem -traditional -out pkcs1.pem
  openssl pkey -in pkcs8.pem -pubout -out spki.pem
  openssl rsa -in pkcs8.pem -RSAPublicKey_out -out rsa-public.pem

  for key_file in pkcs8.pem pkcs1.pem spki.pem rsa-public.pem; do
    head -n 1 "$key_file"
  done

  openssl asn1parse -in spki.pem -i
  openssl asn1parse -in rsa-public.pem -i

  openssl pkey -in pkcs8.pem -pubout -outform DER -out before.der
  openssl pkey -in pkcs1.pem -pubout -outform DER -out after.der
  cmp before.der after.der
)
```

키 생성 진행 표시와 `writing RSA key` 안내를 제외한 머리글 출력은 다음과 같았다.

```text
-----BEGIN PRIVATE KEY-----
-----BEGIN RSA PRIVATE KEY-----
-----BEGIN PUBLIC KEY-----
-----BEGIN RSA PUBLIC KEY-----
```

`-traditional`은 RSA 전용 PKCS #1 개인 키 구조로 내보내게 한다. `-pubout`은 공개 키만 내보낸다. `-RSAPublicKey_out`은 RSA 공개 키를 PKCS #1 구조로 내보낸다. 이 옵션을 빼고 머리글만 바꾸면 안 된다.

## 공개 키의 바깥 구조를 확인한다

`spki.pem`의 `asn1parse` 출력에는 `rsaEncryption` 알고리즘 식별자와 공개 키를 담은 `BIT STRING`이 있었다. `rsa-public.pem`에는 모듈러스와 공개 지수를 나타내는 `INTEGER` 두 개가 있었다. 실제 출력에서 읽은 구조를 정리하면 다음과 같다.

```text
spki.pem
  SEQUENCE
    SEQUENCE
      OBJECT: rsaEncryption
      NULL
    BIT STRING

rsa-public.pem
  SEQUENCE
    INTEGER: 모듈러스 n
    INTEGER: 공개 지수 e (010001, 십진수 65537)
```

두 파일은 공개 키를 담지만 바깥 구조가 다르다. `PUBLIC KEY`를 기대하는 API와 `RSA PUBLIC KEY`를 기대하는 API를 구분해야 하는 이유다. SubjectPublicKeyInfo는 X.509 인증서에서도 사용하는 공개 키 구조지만, 이 파일 자체가 인증서는 아니다. 소유자의 이름이나 CA 서명은 없다.

마지막 두 `openssl pkey` 명령은 서로 다른 개인 키 파일에서 공개 키를 같은 DER 형식으로 추출한다. `cmp`는 출력 없이 종료했고 전체 셸의 종료 코드는 `0`이었다. 이 실행에서는 변환 전후의 공개 키 바이트가 같았다.

매번 새 키를 만들기 때문에 개인 키 파일과 공개 키 값은 달라진다. 서로 다른 실행의 키 값을 비교하는 실습이 아니라, 한 번의 실행 안에서 형식 변환이 키를 유지하는지 확인하는 실습이다.

## 연동에 실패하면 파일의 층을 차례로 확인한다

1. 머리글이 개인 키인지 공개 키인지 확인한다. 인증서와도 구분한다.
2. 호출할 API가 PEM 텍스트, DER 바이트, 원시 키 바이트 중 무엇을 받는지 확인한다.
3. PKCS #8이면 알고리즘 식별자를 확인하고, 그 안의 RSA 개인 키 구조와 구분한다.
4. 변환 전후에 같은 형식의 공개 키를 추출해 비교한다.
5. 서명 실패라면 파일 형식 확인 뒤 원문 바이트, 해시, MGF1 해시와 salt 길이를 대조한다.

확장자나 오래된 규격 이름만으로 파일을 해석하지 않는다. 개인 키 DER·PEM을 로그에 남기지 않고, 암호화하지 않은 파일의 접근 권한을 제한한다. 운영에서는 사용하는 Keychain이나 보안 하드웨어의 키 생성·가져오기·연산 API도 함께 확인한다.

## 정리

PKCS #2와 #4는 현재 RSA 구현에서 별도로 선택할 규격이 아니다. 오래된 이름을 PKCS #1의 서명·키 구조에 연결하고, 파일을 읽을 때는 PKCS #8과 SubjectPublicKeyInfo 같은 바깥 구조까지 구분한다.

다음에는 [PKCS #8의 개인 키 컨테이너](/pki/pkcs8/)를 읽으며 RSA 외의 알고리즘을 같은 파일 구조에 담는 방법을 확인한다.

## 참고

- [RSA Laboratories, An Overview of the PKCS Standards, 1993년 기술 문서 사본](https://www.yumpu.com/en/document/view/22482093/an-overview-of-the-pkcs-standards)
- [RFC 8017, PKCS #1 v2.2](https://www.rfc-editor.org/rfc/rfc8017.html)
- [RFC 7468, PKIX·PKCS·CMS의 텍스트 인코딩](https://www.rfc-editor.org/rfc/rfc7468.html)
- [RFC 5958, Asymmetric Key Packages](https://www.rfc-editor.org/rfc/rfc5958.html)
- [OpenSSL 3.6의 rsa 명령과 출력 옵션](https://docs.openssl.org/3.6/man1/openssl-rsa/)
- [OpenSSL 3.6의 pkey 명령](https://docs.openssl.org/3.6/man1/openssl-pkey/)
