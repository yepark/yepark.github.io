---
title: "PKCS #7 패딩 검증이 CBC 변조를 막지 못하는 이유"
parent: "보안"
study_group: crypto
nav_order: 3
permalink: /pki/padding/
last_modified_at: 2026-12-04
seo:
  type: BlogPosting
date: 2026-11-01
description: "패딩 길이와 블록 경계를 실행하고, 정상 패딩을 유지하는 CBC IV 변조와 AES-GCM의 암호문·태그·nonce·AAD 검증을 비교합니다."
first_written: 2026-11-01
last_modified_date: 2026-12-04
tags: [Cryptography, Padding, PKCS7, AES]
---

# PKCS #7 패딩 검증이 CBC 변조를 막지 못하는 이유
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/b9ac83a4-dcb3-4caf-b693-cfd935ae5172/artifact/56338794-6525-44ed-9ffc-15f948eb2b40" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 16분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

{: .note }
2021년 4월에 쓰다 만 초안을 2026년 11월에 새로 써서 처음 공개했다.

CBC 복호화가 성공했고 패딩도 정상이면 원문이 안전할까? 이 글의 실험에서는 암호문을 다시 만들지 않고 IV만 바꿔 `role=user`를 `role=root`로 복원시킨다. 패딩 검사는 통과한다. **패딩이 맞다는 사실은 메시지가 변조되지 않았다는 증거가 아니다.**

PKCS #7 방식의 패딩은 블록 길이를 맞추고 제거 위치를 알게 하는 인코딩 규칙이다. 인증 태그나 MAC과 역할이 다르다. 길이 계산, 복호화 성공, 무결성 검증을 구분해야 암호 API의 결과를 잘못 해석하지 않는다.

## 바이트 길이로 계산한다

AES의 블록 크기는 키가 128비트인지 256비트인지와 관계없이 16바이트다. 블록 크기를 `B`, 원문의 바이트 길이를 `L`이라 하면 붙일 길이는 `N = B - (L mod B)`다. 뒤에 값이 `N`인 바이트를 `N`개 붙인다. `N`은 1부터 B까지다.

원문이 정확히 16바이트여도 `0x10`을 16개 붙여 전체가 32바이트가 된다. 원문 끝에 원래부터 `0x01`이 있던 경우와 패딩으로 붙은 `0x01`을 구분하려면, 언제나 적어도 한 바이트의 패딩이 있어야 한다. 빈 입력도 한 블록이 된다.

CMS의 이 규칙은 블록 크기가 256바이트 미만일 때 모호하지 않게 제거할 수 있다. AES에는 이 조건이 맞는다. RSA의 OAEP나 PKCS #1 v1.5 인코딩은 같은 이름의 padding을 사용해도 이 규칙과 별개다.

## 라이브러리의 단위를 확인한다

[전체 소스 다운로드](/assets/examples/pki/padding-integrity.zip)를 풀고 실행한다. Python 3.13.18, cryptography 51.0.0에서 확인했다. 예제는 매번 임시 키를 생성하며 실제 비밀 키를 출력하지 않는다.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python padding_lab.py
```

```python
def pad(data):
    context = padding.PKCS7(128).padder()
    return context.update(data) + context.finalize()


def unpad(data):
    context = padding.PKCS7(128).unpadder()
    return context.update(data) + context.finalize()
```

`padding.PKCS7(128)`의 인자는 바이트가 아니라 **비트 수**다. AES 블록에 맞추려면 128을 사용한다. AES-256의 키 길이를 이 자리에 넣으면 다른 패딩 단위를 지정하게 된다. 블록 크기와 키 길이를 혼동하지 않아야 한다.

`update`는 입력 일부를 처리하고 `finalize`가 마지막 조각과 패딩을 처리한다. 두 반환값을 모두 합쳐야 한다. 패딩 제거가 끝나기 전에 반환된 중간 조각도 아직 메시지 전체의 유효성을 증명하지 않는다. 예제는 검증이 끝난 결과만 반환한다.

## 마지막 한 바이트만 잘라서는 안 된다

블록 크기가 16일 때 마지막 값 `N`이 0이거나 16보다 크면 올바른 패딩이 아니다. 마지막 N개의 바이트도 모두 N이어야 한다. `04 04 03 04`는 마지막 값이 4여도 거부해야 한다.

1. **마지막 값 읽기** 블록 크기가 16일 때 마지막 바이트를 `N`으로 읽는다
2. **`N`이 1부터 16 사이인가?**
   - 아니오: 0이거나 16보다 크면 올바른 패딩이 아니다
   - 예: 다음 단계로
3. **마지막 N개 바이트가 모두 N인가?**
   - 아니오: `04 04 03 04`처럼 마지막 값이 4여도 거부한다
   - 예: 다음 단계로
4. **제거** 패딩을 떼어 낸 원문을 돌려준다
{: .logic-flow data-title="패딩 제거 전에 꼬리를 검사하는 흐름"}

실험은 길이 0, 1, 15, 16, 17, 31, 32의 왕복을 확인하고, 잘못된 꼬리 두 가지를 거부했다. 다만 제품 코드에서 이 검사를 직접 구현하지 않고 검증된 라이브러리를 사용한다. 꼬리만 검사해도 충분하다는 식의 자체 복호화 API를 만들지 않는다.

## IV를 바꿔도 패딩이 정상인 사례

CBC 첫 블록의 복호화는 `P1 = D(K, C1) XOR IV`다. IV의 특정 비트를 뒤집으면 첫 평문 블록의 같은 비트가 뒤집힌다. 이 성질은 키를 알지 못해도 성립한다. 공격자가 원문의 해당 부분을 알고 있다면 원하는 변경의 XOR 차이를 계산할 수 있다.

이 실험에서는 정확히 한 블록인 `role=user;uid=7;` 뒤에 패딩 한 블록이 추가된다. 첫 평문 블록의 역할 문자열만 바꾸고, 두 번째 블록에 있는 패딩은 건드리지 않는다.

```python
key = os.urandom(32)
iv = os.urandom(16)
plain = b"role=user;uid=7;"
encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
ciphertext = encryptor.update(pad(plain)) + encryptor.finalize()
changed_iv = bytearray(iv)
for index, (before, after) in enumerate(zip(b"user", b"root"), start=5):
    changed_iv[index] ^= before ^ after
decryptor = Cipher(algorithms.AES(key), modes.CBC(bytes(changed_iv))).decryptor()
changed_plain = unpad(decryptor.update(ciphertext) + decryptor.finalize())
assert changed_plain == b"role=root;uid=7;"
print(f"CBC valid padding, altered plaintext={changed_plain!r}")
```

기존 IV에 `user XOR root`를 적용했다. 복호화와 패딩 제거를 끝낸 결과는 `role=root;uid=7;`이었다. 이는 자기 실습 데이터의 변조를 재현한 것이며, 외부 서비스에 요청을 보내지 않는다.

1. **원문** 한 블록인 `role=user;uid=7;` 뒤에 패딩 한 블록이 붙는다
2. **IV 변경** 역할 문자열 위치에 `user XOR root`를 적용한다. 키는 몰라도 된다
3. **복호화** `P1 = D(K, C1) XOR IV`이므로 첫 평문 블록의 같은 비트가 뒤집힌다
4. **패딩 검사를 통과하나?**
   - 통과: 두 번째 블록의 패딩은 건드리지 않았다
5. **결과** `role=root;uid=7;`이 오류 없이 나온다
{: .logic-flow data-title="IV만 바꿔 평문을 변조하는 흐름"}

이 결과가 보여 주는 것은 CBC의 기밀성만으로는 메시지 인증이 되지 않는다는 점이다. 잘못된 패딩을 잘 거부하더라도 정상 패딩을 유지하는 변조는 남는다. 단순히 패딩 오류 메시지를 통일하는 것만으로 위 변경이 차단되지 않는다.

## padding oracle은 오류 관측 가능성까지 포함한다

공격자가 암호문을 바꿔 복호화를 반복 요청하고 패딩의 성공 여부를 구별할 수 있다면, 그 응답이 원문에 관한 정보를 줄 수 있다. 오류 문구뿐 아니라 상태 코드, 응답 크기와 시간 차이도 검토 대상이다.

레거시 CBC 프로토콜에서는 인증을 먼저 확인하고 검증된 메시지만 복호화하는 Encrypt-then-MAC 같은 구성을 해당 규격에 맞게 사용해야 한다. IV, 암호문과 필요한 문맥이 인증 범위에 포함되는지, 키를 어떻게 나누는지까지 규격의 일부다. CBC와 해시 함수를 임의로 이어 붙이는 것으로 해결되지 않는다.

이 실험은 padding oracle을 이용한 원문 복구를 구현하지 않는다. 서비스의 시간 차이나 외부 프로토콜의 안전성을 측정한 결과도 아니다.

## AEAD에서는 검증 실패를 호출자에게 돌려준다

AES-GCM은 암호문과 부가 인증 데이터(AAD)의 무결성을 함께 검증하는 AEAD다. AAD는 암호화되지는 않지만 메시지에 묶어 검증하는 정보다. 예를 들어 프로토콜 버전이나 레코드 종류를 포함해 다른 문맥의 메시지가 그대로 받아들여지는 것을 막는 데 사용할 수 있다.

예제는 12바이트 nonce를 새로 생성하고 `AESGCM.encrypt`를 한 번 호출한다. 이 API의 반환값에는 16바이트 인증 태그가 붙는다. 원문의 길이를 블록 배수로 만들기 위한 PKCS #7 패딩은 붙이지 않는다.

```python
aead = AESGCM(AESGCM.generate_key(bit_length=256))
nonce = os.urandom(12)
aad = b"profile:v1"
sealed = aead.encrypt(nonce, plain, aad)
assert len(sealed) == len(plain) + 16
assert aead.decrypt(nonce, sealed, aad) == plain
```

암호문, 태그, nonce, AAD를 각각 바꾼 네 경우 모두 `InvalidTag`로 실패했다. 이 고수준 `decrypt` 호출에서는 검증된 평문을 반환받지 못했다. 제품에서는 실패를 처리하고 그 데이터를 업무 로직에 넣지 않는다.

{: .warning }
GCM에서는 같은 키로 nonce를 재사용하면 안 된다. 이 실습의 난수 nonce 한 번 생성이 대규모 서비스의 키·nonce 운영 정책까지 검증한 것은 아니다. 키 수명, 호출량, 재시작과 여러 인스턴스의 고유성 관리가 별도로 필요하다.

## 실제 실행 결과

```text
bytes= 0, padded=16, tail=10
bytes= 1, padded=16, tail=0f
bytes=15, padded=16, tail=01
bytes=16, padded=32, tail=10
bytes=17, padded=32, tail=0f
bytes=31, padded=32, tail=01
bytes=32, padded=48, tail=10
malformed padding: rejected=2
CBC valid padding, altered plaintext=b'role=root;uid=7;'
GCM rejected=ciphertext
GCM rejected=tag
GCM rejected=nonce
GCM rejected=AAD
GCM roundtrip=ok, tampering rejected=4
```

표의 `tail=10`은 십진수 10이 아니라 16을 뜻하는 16진수 바이트다. 입력 16과 32에서도 전체 블록이 추가된다. 바로 뒤의 CBC 변조는 올바른 패딩을 유지했고, GCM은 바뀐 입력을 거부했다.

{% include viz/bars.html title="원문 길이별 패딩 후 길이" data="0바이트:16|1바이트:16|15바이트:16|16바이트:32|17바이트:32|31바이트:32|32바이트:48" unit="바이트" note="padding_lab.py 실행 결과, AES 블록 16바이트" %}

## 어떤 API를 선택할까

새 메시지 형식을 설계한다면 검증된 AEAD API와 그에 맞는 키·nonce 관리 방식을 검토한다. 기존 CBC 형식과 상호 운용해야 한다면 해당 프로토콜의 인증 순서와 오류 처리를 그대로 분석해야 한다. 패딩 옵션만 바꿔서는 프로토콜의 무결성이 생기지 않는다.

패딩은 바이트 경계, 암호화는 내용의 기밀성, 인증은 변조 탐지라는 서로 다른 요구를 다룬다. [AES-GCM의 nonce와 AAD]({{ '/pki/aes-gcm/' | relative_url }})와 [HMAC의 인증 범위]({{ '/pki/hash-hmac/' | relative_url }})에서 나머지 설계 조건을 이어서 읽을 수 있다.

- **패딩** 바이트 경계
- **암호화** 내용의 기밀성
- **인증** 변조 탐지
{: .card-grid}

## 참고

- [RFC 5652 §6.3: CMS의 패딩 규칙](https://www.rfc-editor.org/rfc/rfc5652.html#section-6.3)
- [cryptography: Symmetric Padding](https://cryptography.io/en/latest/hazmat/primitives/padding/)
- [cryptography: AESGCM](https://cryptography.io/en/latest/hazmat/primitives/aead/#cryptography.hazmat.primitives.ciphers.aead.AESGCM)
- [NIST SP 800-38D: GCM](https://csrc.nist.gov/pubs/sp/800/38/d/final)
