---
title: "보안"
nav_order: 7
has_children: true
permalink: /pki/
has_toc: false
last_modified_date: 2026-12-04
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

키를 만드는 것, 데이터를 보호하는 것, 상대를 검증하는 것을 차례로 익힌다. 규격 번호보다 구현하려는 기능을 먼저 고른 뒤 해당 형식과 검증 조건을 확인한다.

## 파일과 검증 문제에서 시작하기

| 해결할 문제 | 먼저 읽을 글 |
| --- | --- |
| PEM 키를 가져오지 못하거나 암호화된 개인 키를 열지 못한다 | [키 형식과 PBES2 보호](/pki/pkcs8/) |
| P12는 열리지만 인증서를 신원으로 사용할 수 없다 | [PKCS #12의 키 일치와 신뢰 검사](/pki/pkcs12/) |
| 서명이 있는데 원문·속성·서명자 중 무엇이 틀렸는지 모른다 | [CMS 서명과 속성 검증](/pki/pkcs7/) |
| 인증서가 파싱되지만 TLS 연결에서 거부된다 | [X.509의 이름·용도·critical 확장](/pki/x509/) |
| 양쪽 키 합의는 성공했는데 상대를 신뢰할 근거가 없다 | [DH 키 합의와 상대 인증](/pki/pkcs3/) |
| 복호화와 패딩 검사가 성공했는데 메시지가 바뀔 수 있다 | [패딩과 무결성의 차이](/pki/padding/) |

{% include series-list.html heading="학습 경로" %}
