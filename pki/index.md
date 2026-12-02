---
title: "보안"
nav_order: 7
has_children: true
permalink: /pki/
has_toc: false
last_modified_date: 2026-12-02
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
    description: "폐기되거나 발표되지 않은 규격은 현재 형식과의 관계를 중심으로 읽는다."
---

# 보안

키를 만드는 것, 데이터를 보호하는 것, 상대를 검증하는 것을 차례로 익힌다. 규격 번호보다 구현하려는 기능을 먼저 고른 뒤 해당 형식과 검증 조건을 확인한다.

{% include series-list.html heading="학습 경로" %}
