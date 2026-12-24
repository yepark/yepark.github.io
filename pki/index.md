---
title: "보안"
description: "해시·AES-GCM·RSA부터 X.509 인증서와 TLS 1.3, PKCS 규격, 패스키, 양자 내성 암호까지 다루는 보안 글 묶음입니다. OpenSSL과 Python으로 만든 파일을 바꿔 보며 어디에서 거부되는지 확인합니다."
nav_order: 7
has_children: true
permalink: /pki/
adsense_exclude: true
has_toc: false
last_modified_at: 2026-12-22
last_modified_date: 2026-12-22
study_groups:
  - id: crypto
    title: "암호의 기초와 선택"
    description: "해시, 대칭 암호, RSA와 키 합의를 읽고 입력·키·nonce의 조건을 확인한다."
  - id: certificates
    title: "인증서 발급과 TLS"
    description: "CSR로 발급을 요청하고 인증서 체인과 TLS, 피닝의 검증 범위를 확인한다."
  - id: login
    title: "로그인과 비밀번호"
    description: "비밀번호 해시의 저장·갱신과 외부 로그인 토큰의 검증을 실행한다."
  - id: formats
    title: "키와 서명 메시지의 형식"
    description: "PKCS 규격을 실제 키 파일, CMS 메시지와 하드웨어 인터페이스에 연결한다."
  - id: identity
    title: "분산 원장과 신원"
    description: "블록체인에서 지갑 서명과 신원 증명으로 이어진다."
  - id: historical
    title: "이전 규격과 번호 읽기"
    description: "미발표 번호와 현재 ECC·난수·토큰 정보 표준의 역할을 구분한다."
---

# 보안

키를 만드는 것, 데이터를 보호하는 것, 상대를 검증하는 것은 서로 다른 일이다. 암호화에 성공해도 상대가 가짜일 수 있고, 서명이 맞아도 믿을 수 없는 인증서일 수 있다. 이 묶음은 OpenSSL과 Python으로 파일을 직접 만들고, 한 바이트를 바꾸거나 다른 키를 넣어 **어디에서 거부되는지** 확인한다.

## 처음 읽는 순서

1. [해시와 HMAC](/pki/hash-hmac/), [AES-GCM](/pki/aes-gcm/)으로 "내용이 바뀌지 않았다"와 "남이 읽을 수 없다"를 구분한다.
2. [RSA](/pki/rsa/)와 [키 합의](/pki/pkcs3/)에서 공개 키가 필요한 까닭과, 키만으로는 상대를 알 수 없다는 점을 본다.
3. [X.509 인증서](/pki/x509/)와 [TLS 1.3](/pki/tls13/)에서 앞의 조각이 HTTPS 연결 하나로 모인다.
4. 앱에 적용할 때는 [인증서 검증과 피닝](/pki/ssl-pinning/), 로그인을 만든다면 [Argon2id](/pki/argon2id-password-storage/), [TOTP 2단계 인증](/pki/totp/), [OpenID Connect](/pki/openid-connect/)로 간다.
{: .steps}

파일 형식을 다루는 PKCS 글은 번호 순서대로 읽을 필요가 없다. 손에 든 파일이나 오류 메시지에 맞는 글을 아래 표에서 고른다.

## 파일과 검증 문제에서 시작하기

| 해결할 문제 | 먼저 읽을 글 |
| --- | --- |
| PEM 키를 가져오지 못하거나 암호화된 개인 키를 열지 못한다 | [키 형식과 PBES2 보호](/pki/pkcs8/) |
| P12는 열리지만 인증서를 신원으로 사용할 수 없다 | [PKCS #12의 키 일치와 신뢰 검사](/pki/pkcs12/) |
| 서명이 있는데 원문·속성·서명자 중 무엇이 틀렸는지 모른다 | [CMS 서명과 속성 검증](/pki/pkcs7/) |
| 인증서가 파싱되지만 TLS 연결에서 거부된다 | [X.509의 이름·용도·critical 확장](/pki/x509/) |
| 양쪽 키 합의는 성공했는데 상대를 신뢰할 근거가 없다 | [DH 키 합의와 상대 인증](/pki/pkcs3/) |
| 키 합의 결과를 어떻게 AES 키로 바꿀지 모르겠다 | [HKDF로 용도별 키 나누기](/pki/hkdf/) |
| 복호화와 패딩 검사가 성공했는데 메시지가 바뀔 수 있다 | [패딩과 무결성의 차이](/pki/padding/) |

{% include series-list.html heading="학습 경로" %}
