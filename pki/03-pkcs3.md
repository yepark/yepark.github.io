---
title: "Diffie–Hellman 키 합의: 공유 비밀 일치와 상대 인증의 차이"
description: "작은 수식 예제에서 ffdhe2048 실제 키 합의로 진행하고, 공개 키가 바뀌어도 합의가 성공하는 실험으로 인증·KDF·순방향 비밀성의 조건을 구분합니다."
parent: "보안"
study_group: crypto
nav_order: 6
permalink: /pki/pkcs3/
date: 2026-11-17
last_modified_at: 2026-12-04
seo:
  type: BlogPosting
last_modified_date: 2026-12-04
tags: [PKI, PKCS3, Diffie-Hellman]
redirect_from:
  - /pki/pkcs/pkcs3/
---

# Diffie–Hellman 키 합의: 공유 비밀 일치와 상대 인증의 차이
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/87683c7b-ef9f-40a5-a291-b269ddcf77bc/artifact/c5028204-e336-487d-8939-60cf99fa6f29" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 14분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

두 프로그램이 같은 공유 비밀을 계산했다. 그것만으로 상대가 원래 접속하려던 서버라는 뜻일까? Diffie–Hellman은 **상대의 공개값과 자신의 비밀값으로 같은 값을 계산하는 방법**이며, 기본 계산만으로 상대의 신원을 확인하지 않는다.

PKCS #3는 유한체 DH를 다룬 초기 문서다. 현재 코드를 읽을 때는 수학적 관계, 그룹과 키 표현, KDF, 상대 인증을 구분해야 한다. 같은 DH 계열이라는 이유로 PKCS #3·RFC 2631·TLS의 파라미터와 키 유도 절차를 그대로 서로 바꿔 쓸 수는 없다.

## 먼저 공개값과 비밀값을 구분한다

공개 파라미터가 p, g이고 Alice의 비밀 지수가 a, Bob의 비밀 지수가 b라고 하자. 각자 `A = g^a mod p`, `B = g^b mod p`를 교환하면 Alice는 `B^a mod p`, Bob은 `A^b mod p`를 계산한다. 둘 다 `g^(ab) mod p`다.

1. **공개 파라미터** p, g
2. **공개값 교환** `A = g^a mod p`, `B = g^b mod p`
3. **각자 계산** Alice는 `B^a mod p`, Bob은 `A^b mod p`
4. **공유값** 둘 다 `g^(ab) mod p`
{: .flow}

작은 학습용 수 `p=23, g=5, a=6, b=15`에서는 공개값이 8과 19이고 공유값은 2다. 비밀 지수 자체를 전송하지 않았다는 관계를 보는 예제다. 이 정도 크기는 후보를 모두 시험할 수 있어 실제 암호 통신에는 사용하지 않는다.

## OpenSSL의 정해진 그룹에서 키를 만든다

[전체 재현 소스 다운로드](/assets/examples/pki/interoperability.zip)를 풀고 다음을 실행한다. OpenSSL 3.6.3과 Python 3.13.18에서 확인했다. Python 외부 의존성은 이 DH 파일에는 없다.

```bash
OPENSSL=/opt/homebrew/opt/openssl@3/bin/openssl python3 dh_agreement.py
```

실험은 RFC 7919의 이름 있는 그룹 ffdhe2048을 사용한다. 직접 작은 소수나 생성자를 골라 안전하다고 가정하지 않는다. 실제 TLS 그룹 협상이나 TLS 키 스케줄을 구현하는 예제는 아니며, OpenSSL 키 합의 연산만 분리해 본다.

```python
with TemporaryDirectory(prefix="dh-agreement-") as folder:
    run(folder, "genpkey", "-genparam", "-algorithm", "DH", "-pkeyopt", "group:ffdhe2048",
        "-out", "parameters.pem")
    for peer in ("alice", "bob", "eve"):
        run(folder, "genpkey", "-paramfile", "parameters.pem", "-out", f"{peer}.key")
        run(folder, "pkey", "-in", f"{peer}.key", "-pubout", "-out", f"{peer}.pub")
    derive = lambda local, remote: run(folder, "pkeyutl", "-derive", "-inkey", f"{local}.key",
                                       "-peerkey", f"{remote}.pub").stdout
    alice_bob = derive("alice", "bob")
    bob_alice = derive("bob", "alice")
    alice_eve = derive("alice", "eve")
    eve_alice = derive("eve", "alice")
    bob_eve = derive("bob", "eve")
    eve_bob = derive("eve", "bob")
    assert alice_bob == bob_alice and 0 < len(alice_bob) <= 256
    assert alice_eve == eve_alice and alice_bob != alice_eve
    assert bob_eve == eve_bob and alice_eve != bob_eve
    print(f"ffdhe2048: Alice/Bob shared-secret equality=ok; bytes={len(alice_bob)}")
    print("peer replacement: Alice/Eve and Bob/Eve each agree on different secrets=ok")
    print("peer identity authentication and application KDF are not implemented")
```

파라미터 파일을 공유하고 Alice·Bob·Eve의 개인 키와 공개 키를 각각 만든다. 상대에게 전달할 것은 공개 키다. `pkeyutl -derive`는 로컬 개인 키와 상대 공개 키를 받아 원시 공유 비밀을 계산한다. 결과는 메모리에서만 비교하고 출력하지 않는다.

위 스크립트가 따라가는 순서는 이렇다.

1. **파라미터 생성** ffdhe2048 그룹으로 파라미터 파일을 만든다
2. **키 생성** Alice·Bob·Eve의 개인 키와 공개 키를 각각 만든다
3. **원시 공유 비밀 계산** `pkeyutl -derive`가 로컬 개인 키와 상대 공개 키로 계산한다
4. **Alice/Bob 양쪽 결과가 같은가?**
   - 일치: 다음 단계로
   - 불일치: `assert`에서 멈춘다
5. **Eve의 공개 키로도 합의가 되나?**
   - 성공: Alice/Eve, Bob/Eve 각각 같은 값을 얻지만 두 연결의 결과는 서로 다르다
6. **결과** 상대 인증과 애플리케이션 KDF는 구현하지 않았다고 출력한다
{: .logic-flow data-title="dh_agreement.py가 합의를 확인하는 흐름"}

## 상대 공개 키가 바뀌어도 합의는 성립한다

Alice/Bob 양쪽 계산은 같은 256바이트 결과를 냈다. 그다음 Alice와 Bob이 각각 Eve의 공개 키를 받았다고 놓고 계산한다. Alice/Eve는 같은 값을, Bob/Eve도 같은 값을 얻었지만 두 연결의 결과는 서로 달랐다.

256바이트는 이번 실행에서 관찰한 길이다. 원시 DH 정수의 출력 길이는 선행 0 채움 설정에 영향을 받을 수 있으므로, 그룹 이름만으로 모든 API의 바이트 표현이 같다고 가정하지 않는다. 스크립트도 정확히 256바이트여야 한다는 조건 대신 이 그룹의 범위 안인지와 양쪽 일치를 검사한다.

```text
ffdhe2048: Alice/Bob shared-secret equality=ok; bytes=256
peer replacement: Alice/Eve and Bob/Eve each agree on different secrets=ok
peer identity authentication and application KDF are not implemented
```

이 실험은 공격자가 실제 네트워크 패킷을 가로채는 구현이 아니다. 인증되지 않은 공개 키를 허용했을 때 **연산 성공이 잘못된 상대를 걸러 주지 않는다는 사실**을 확인한다. 원시 DH 결과의 일치 검사만으로 서버 인증을 대체할 수 없는 이유다.

실제 인증된 프로토콜은 인증서와 서명, 사전 공유 키 등으로 교환 값과 통신 문맥을 인증한다. 공개 키의 신뢰뿐 아니라 어떤 핸드셰이크에 사용된 값인지도 연결해야 한다. 이미 검증된 TLS 구현을 사용하는 선택과 애플리케이션에서 DH만 조합하는 선택의 차이가 여기에 있다.

## 공유 비밀과 애플리케이션 키를 나눈다

이번 결과가 256바이트라는 사실이 AES-256 키가 나왔다는 뜻은 아니다. 원시 DH 결과의 바이트 길이, 알고리즘이 요구하는 키 길이, 추정 보안 강도는 서로 다른 수치다. 실제 프로토콜은 정해진 KDF와 문맥 입력으로 암호화 키·IV·다른 용도의 키를 나눠 만든다.

원시 결과의 앞 32바이트를 자르는 규칙을 임의로 추가하지 않는다. KDF의 salt·라벨·트랜스크립트·출력 길이도 양쪽의 계약이다. 같은 공유 비밀을 얻어도 이 계약이 다르면 최종 키는 맞지 않는다. 이번 실험은 애플리케이션 KDF를 구현하지 않으며 TLS 상호 운용을 검증하지 않는다.

## 그룹 검증과 순방향 비밀성은 별도 조건이다

상대 공개값이 그룹의 유효 범위와 프로토콜의 검증 조건을 만족해야 한다. 이 테스트는 라이브러리에서 생성한 정상 공개 키만 사용했으므로 잘못된 그룹·작은 부분군 입력의 전체 거부 규칙을 검사한 결과는 아니다. 제품에서는 라이브러리의 키 검사와 프로토콜 정책을 확인한다.

연결마다 새 비밀값을 쓰는 DHE/ECDHE는 인증된 프로토콜에서 순방향 비밀성에 기여할 수 있다. 과거 연결의 임시 비밀값을 보관하거나 재사용하면 그 조건이 바뀐다. 세션 재개·PSK·0-RTT까지 포함한 보장은 [TLS 1.3](/pki/tls13/)의 실제 협상 조건과 함께 판단한다.

유한체 DH와 X25519는 키 합의라는 역할은 비슷해도 그룹·키 표현과 검증 규칙이 다르다. 기존 PKCS #3 파라미터 파일을 X25519 입력처럼 읽지 않는다. 서명 알고리즘 Ed25519와 키 합의 X25519도 구분한다.

## 실무 판단 기준

서버 통신이라면 인증된 표준 프로토콜과 검증된 라이브러리를 먼저 선택한다. 연동 문서의 DH를 분석해야 한다면 그룹 식별, 공개 키 표현, 상대 인증, KDF의 문맥을 각각 찾는다. 작은 수식의 일치나 정상 키 두 개의 합의 성공은 이 네 항목의 검증을 대신하지 못한다.

## 참고

- [RFC 7919: TLS의 이름 있는 유한체 DH 그룹](https://www.rfc-editor.org/rfc/rfc7919.html)
- [RFC 2631: CMS 문맥의 DH 계산과 키 유도](https://www.rfc-editor.org/rfc/rfc2631.html)
- [RFC 7748: X25519·X448](https://www.rfc-editor.org/rfc/rfc7748.html)
- [OpenSSL 3.6 pkeyutl](https://docs.openssl.org/3.6/man1/openssl-pkeyutl/)
- [OpenSSL DH key exchange의 pad 파라미터](https://docs.openssl.org/3.6/man7/EVP_KEYEXCH-DH/)
