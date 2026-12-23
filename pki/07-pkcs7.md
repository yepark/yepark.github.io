---
title: "CMS 서명과 PKCS #9 속성: 원문 무결성과 인증서 신뢰 검증"
description: "attached·detached CMS 서명을 만들고 원문·signed attributes 변조, 줄바꿈 차이와 신뢰 앵커 부재를 재현해 서명 검증의 세 경계를 구분합니다."
parent: "보안"
study_group: formats
nav_order: 16
permalink: /pki/pkcs7/
date: 2026-11-17
last_modified_at: 2026-12-04
seo:
  type: BlogPosting
last_modified_date: 2026-12-04
tags: [PKI, PKCS7, CMS, RFC5652]
redirect_from:
  - /pki/pkcs/pkcs7/
  - /pki/pkcs9/
  - /pki/pkcs/pkcs9/
---

# CMS 서명과 PKCS #9 속성: 원문 무결성과 인증서 신뢰 검증
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/362bd1a5-8001-4ace-adaf-ae68edd5ae81/artifact/cb1e5706-1b0a-4c46-9860-39392ba19b20" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 14분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

CMS 파일의 서명이 맞으면 보낸 사람도 믿을 수 있을까? 파일 안에 인증서가 들어 있어도 그 인증서를 신뢰하기로 결정한 것은 아니다. 반대로 인증서를 신뢰하더라도 지금 받은 **정확한 원문 바이트**가 그 서명에 연결되는지는 별도 확인해야 한다.

CMS는 원문과 알고리즘·서명·인증서 같은 보호 정보를 담는 메시지 형식이다. PKCS #7을 바탕으로 발전했으며 현재 기본 문서는 RFC 5652다. PKCS #9는 그 안에서 사용하는 contentType, messageDigest 같은 속성의 식별자와 타입을 제공한다. 컨테이너와 속성 목록을 따로 외우기보다 한 번의 검증 흐름에서 읽어 보자.

## 구조 해석·서명·신뢰를 나눈다

| 단계 | 확인하는 것 | 통과해도 남는 문제 |
| --- | --- | --- |
| 구조 해석 | contentType과 해당 내부 구조 | 이 바이트가 변조되지 않았는가 |
| 콘텐츠·서명 검증 | 원문 해시, signed attributes와 서명 | 이 서명 키를 믿는가 |
| 인증서 검증 | 발급 경로·신뢰 앵커·기간·용도 등 | 상위 프로토콜의 업무 권한과 정책 |
{: .compare}

`ContentInfo`는 OID로 내용 종류를 표시한다. `SignedData`는 서명과 관련 정보를, `EnvelopedData`는 수신자가 열 수 있도록 보호한 콘텐츠 키와 암호문을 담는다. 후자는 큰 콘텐츠를 수신자 수만큼 반복 암호화하기보다 콘텐츠 키를 각 수신자에게 맞게 보호하는 구조다. 이번 실행 실험은 SignedData에 한정한다.

## 같은 원문으로 attached와 detached를 만든다

[전체 재현 소스 다운로드](/assets/examples/pki/interoperability.zip)를 풀고 실행한다. OpenSSL 3.6.3과 Python 3.13.18에서 확인했다. 임시 CA와 서명자 인증서를 생성하며, 시스템 신뢰 저장소는 바꾸지 않는다. 실제 메일 전송이나 전자서명 서비스의 법적 효력을 검증하는 예제는 아니다.

```bash
OPENSSL=/opt/homebrew/opt/openssl@3/bin/openssl python3 cms_signatures.py
```

서명자는 `emailProtection` 용도로 발급한 실습 인증서다. CA가 실제 신원을 심사하는 과정은 구현하지 않았다. 아래 `run`, `folder`와 파일 생성 부분은 전체 소스에 있다.

```python
sign_args = ("cms", "-sign", "-binary", "-in", "content.txt", "-signer", "signer.pem",
             "-inkey", "signer.key", "-md", "sha256", "-outform", "DER")
run(folder, *sign_args, "-out", "detached.der")
run(folder, *sign_args, "-nodetach", "-out", "attached.der")
verify_args = ("cms", "-verify", "-binary", "-inform", "DER")
detached = run(folder, *verify_args, "-in", "detached.der", "-content", "content.txt",
               "-CAfile", "ca.pem")
attached = run(folder, *verify_args, "-in", "attached.der", "-CAfile", "ca.pem")
assert detached.stdout == attached.stdout == original
print("CMS attached/detached verified output equality=ok")
```

`-nodetach`가 없는 서명에서는 원문을 별도 `-content` 파일로 제공한다. `-nodetach`를 넣은 서명은 원문도 메시지 안에 담는다. 둘을 검증한 출력이 처음 원문과 같은지 비교했다.

이 실험의 `-binary`는 원문을 그대로 다루기 위한 선택이다. CMS 자체와 별개로 S/MIME 같은 상위 형식은 텍스트 정규화 규칙을 가질 수 있다. 어떤 API가 줄바꿈을 바꾸는지 알지 못한 채 파일의 화면상 내용만 비교하면 원인을 놓친다.

## PKCS #9 속성은 위치와 타입을 함께 읽는다 {#pkcs9-attributes}

속성은 OID와 값의 집합을 가진다. 공통 뿌리 `1.2.840.113549.1.9` 아래에서도 쓰이는 구조와 검증 의미가 다르다.

RFC 5652 §5.3의 속성 구조는 다음과 같다. 실행 프로그램이 아니라 규격의 데이터 구조를 읽기 위한 ASN.1 정의다.

```asn1
Attribute ::= SEQUENCE {
    attrType OBJECT IDENTIFIER,
    attrValues SET OF AttributeValue
}
AttributeValue ::= ANY
```

`ANY`는 모든 값을 임의의 문자열로 받아들이라는 뜻이 아니다. attrType OID가 각 값의 ASN.1 타입을 정하고, 해당 속성과 상위 프로토콜이 값의 개수와 중복 허용 여부를 제한한다. 아래 타입은 값을 해석하는 첫 기준이다.

| 속성 | OID 끝 번호 | 값의 ASN.1 타입 | 위치와 의미 |
| --- | --- | --- | --- |
| emailAddress | .1 | IA5String | 레거시 이름 속성, 현재 TLS 이름 검증의 대체물이 아님 |
| contentType | .3 | OBJECT IDENTIFIER | CMS의 콘텐츠 타입 연결 |
| messageDigest | .4 | OCTET STRING | CMS 원문의 해시 연결 |
| signingTime | .5 | Time | UTCTime 또는 GeneralizedTime으로 적는 시각 주장 |
| extensionRequest | .14 | Extensions | CSR에서 요청하는 X.509 확장 |
| friendlyName | .20 | BMPString | PKCS #12의 표시 이름 |
| localKeyId | .21 | OCTET STRING | PKCS #12 안에서 항목 연결을 돕는 식별값 |
{: .compare}

예를 들어 이 CMS SignedData의 signed attributes에서 contentType과 messageDigest는 각각 속성 하나·값 하나여야 한다. SET OF라는 바깥 문법만 보고 값이 없거나 여러 개인 경우를 허용하면 안 된다. 같은 OID가 중복됐을 때 임의의 첫 값을 고르는 정책으로 규격 검사를 대신하지 않는다. 다른 PKCS #9 속성에도 모두 같은 개수 규칙을 적용하는 것은 아니다.

signed attributes가 있으면 콘텐츠 해시를 messageDigest와 비교하고, 규격이 정한 속성 집합의 DER 인코딩에 대한 서명도 확인해야 한다. 속성의 태그와 정렬 규칙을 임의로 바꾸는 자체 서명 코드를 만들지 않는다.

`signingTime`이 서명으로 보호돼도 실제 그 시각에 서명했다는 시간 증명은 아니다. `friendlyName=production`도 승인된 운영 키라는 증거가 아니다. 서명으로 연결된 주장, 외부에서 확인한 사실, 화면용 별칭을 나눠 해석해야 한다.

CSR의 extensionRequest는 발급 요청이지 CA가 그대로 승인해야 하는 확정 권한이 아니다. CA가 부여한 실제 확장은 [X.509 검증](/pki/x509/#x509-extensions)에서 확인한다. PKCS #12의 키 연결은 localKeyId만 믿지 않고 [공개 키 일치 검사](/pki/pkcs12/)로 확인한다.

## 원문 변경과 속성 변경을 따로 재현한다

첫 실험은 detached 원문의 `amount=100`을 `amount=900`으로 바꿨다. 두 번째는 같은 텍스트의 LF를 CRLF로 바꿨다. 둘 다 바이너리 원문 검증에서 거부됐다. 문장이 같아 보이는지와 서명 대상 바이트가 같은지는 다른 조건이다.

세 번째는 원문을 그대로 두고 CMS 안의 messageDigest 한 바이트만 바꾼다. 이 고정 fixture에서 원문 SHA-256 바이트가 한 번 나타나는지 확인한 뒤 교체하므로, 일반 ASN.1 편집기로 사용할 코드는 아니다.

```python
encoded = (Path(folder) / "detached.der").read_bytes()
digest = sha256(original).digest()
assert encoded.count(digest) == 1
changed = encoded.replace(digest, bytes([digest[0] ^ 1]) + digest[1:], 1)
(Path(folder) / "changed-attribute.der").write_bytes(changed)
run(folder, *verify_args, "-in", "changed-attribute.der", "-content", "content.txt",
    "-CAfile", "ca.pem", success=False)
print("changed signed messageDigest attribute=rejected")
```

이 파일도 검증이 실패했다. 실제 수신기는 오류 문자열 한 가지만 매칭하는 대신 라이브러리가 반환하는 실패를 정상적인 거부 경로로 처리해야 한다. 콘텐츠 해시 검사와 속성 서명 중 하나를 옵션으로 생략해 통과시키는 방식으로 수정하지 않는다.

## 인증서가 포함돼 있어도 신뢰 앵커는 별도다

스크립트는 서명자 인증서가 포함된 동일한 CMS를, 신뢰 CA를 제공하지 않고 검증했다. 인증서 검증에 실패했다. 학습용 CA를 `-CAfile`로 지정하면 원래 파일이 통과했다. 파일 안의 인증서를 자동으로 신뢰 앵커에 넣으면 공격자가 만든 인증서도 같은 방법으로 받아들일 수 있다.

그다음 `-noverify`를 넣으면 원문과 서명 검사는 수행하면서 서명자 인증서 신뢰 검증을 생략해 통과했다. 이 옵션은 “더 강하게 검증”한다는 뜻이 아니다. 도구에서 진단 목적으로 신뢰 단계를 분리할 수 있음을 확인한 것이며, 수신 시스템의 인증서 정책을 대신하지 않는다.

내부에 인증서 체인을 담았더라도 경로를 만들 재료와 신뢰 결정은 구분한다. 실제 사용에서는 목적·기간·폐지 정책과 상위 서비스의 서명자 권한을 함께 확인한다. 이번 실험은 CRL·OCSP나 신뢰 가능한 타임스탬프를 조회하지 않는다.

## 실제 실행 결과

```text
CMS attached/detached verified output equality=ok
signed attributes: contentType, messageDigest, signingTime=present
changed detached content=rejected
LF to CRLF with binary verification=rejected
changed signed messageDigest attribute=rejected
embedded certificate without trusted CA=rejected
noverify: signature/content checked, certificate trust skipped=ok
```

파일 해석이 실패하면 ASN.1·contentType부터 본다. 원문이나 속성이 맞지 않으면 바이트 보존과 서명 입력을 확인한다. 서명이 맞고 인증서에서 실패하면 신뢰 경로와 목적을 확인한다. 이 순서를 나누면 `-noverify`로 오류를 숨기는 대신 실패한 경계를 설명할 수 있다.

1. **파일 해석이 되나?**
   - 실패: ASN.1·contentType부터 본다
   - 성공: 다음 단계로
2. **원문과 속성이 서명과 맞나?**
   - 불일치: 바이트 보존과 서명 입력을 확인한다
   - 일치: 다음 단계로
3. **인증서 검증을 통과하나?**
   - 실패: 신뢰 경로와 목적을 확인한다
   - 통과: 다음 단계로
4. **결과** `-noverify`로 숨기지 않고 실패한 경계를 설명할 수 있다
{: .logic-flow data-title="CMS 검증 실패를 좁혀 가는 순서"}

CMS 메시지 형식의 PKCS #7과 블록 길이를 맞추는 [PKCS #7 패딩](/pki/padding/)은 구분한다. 메시지 컨테이너를 사용했다는 사실만으로 모든 콘텐츠가 인증 암호로 보호되는 것도 아니다.

## 참고

- [RFC 5652 §5.4–5.6: signed attributes와 검증](https://www.rfc-editor.org/rfc/rfc5652.html#section-5.4)
- [RFC 2985: PKCS #9 속성](https://www.rfc-editor.org/rfc/rfc2985.html)
- [OpenSSL 3.6 cms](https://docs.openssl.org/3.6/man1/openssl-cms/)
