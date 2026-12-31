---
title: "TOTP 2단계 인증 직접 구현하기: HOTP 절단부터 시계 오차, 재사용 거절, 시도 제한까지"
description: "인증 앱의 6자리 코드가 만들어지는 RFC 4226 HOTP의 동적 절단과 RFC 6238 TOTP의 시간 단계를 표준 라이브러리 Python으로 구현해 RFC 시험 벡터로 확인하고, 서버 쪽에서 시계 오차 허용, 같은 코드 재사용 거절, 앞자리 0, 시도 제한을 실행 결과로 정리합니다."
parent: "보안"
study_group: login
nav_order: 13.5
permalink: /pki/totp/
date: 2026-12-22
first_written: 2026-12-22
last_modified_at: 2026-12-31
last_modified_date: 2026-12-31
seo:
  type: BlogPosting
tags: [Security, TOTP, HOTP, 2FA, HMAC, Python]
---

# TOTP 2단계 인증 직접 구현하기: HOTP 절단부터 시계 오차, 재사용 거절, 시도 제한까지
{: .no_toc }

{% include article-toc.md %}

로그인 화면에서 비밀번호 다음에 "인증 앱의 6자리 코드를 입력하세요"가 나온다. 휴대폰의 인증 앱은 인터넷이 끊겨 있어도 30초마다 새 코드를 보여 주고, 서버는 그 코드가 맞는지 안다. 둘은 처음 등록할 때 QR 코드로 비밀값 하나를 나눠 가졌을 뿐, 그 뒤로는 아무것도 주고받지 않는다.

이 방식이 TOTP(Time-based One-Time Password)다. 규격은 두 RFC로 나뉜다. RFC 4226의 HOTP가 "비밀값과 카운터로 숫자 코드를 만드는 법"을 정하고, RFC 6238의 TOTP가 "카운터 자리에 현재 시각을 30초 단위로 넣는 법"을 정한다. 이 글은 둘을 표준 라이브러리 Python으로 구현해 RFC의 시험 벡터로 확인하고, 서버가 코드를 받을 때 지켜야 할 규칙을 실행 결과로 정리한다.

## 예제를 실행한다

[totp 전체 소스 다운로드](/assets/examples/pki/totp.zip)를 풀고 실행한다. Python 3.13.18에서 확인했고 표준 라이브러리만 쓴다.

```bash
python3 -m unittest -v
python3 demo.py
```

| 파일 | 내용 |
| --- | --- |
| `otp.py` | `hotp()`, `totp()`, 서버 쪽 `Verifier`, 비밀값 생성, 등록용 `otpauth://` 주소 |
| `test_otp.py` | RFC 4226 부록 D, RFC 6238 부록 B의 시험 벡터와 확인기 규칙 테스트 6개 |
| `demo.py` | 절단 과정, 시간 단계, 시계 오차·재사용 처리, 앞자리 0, 맞혀 볼 확률을 출력 |
{: .compare}

예제의 비밀값은 RFC 시험용 문자열 `12345678901234567890`이다. 공개된 값이니 실제 서비스에서는 `new_secret()`으로 새로 만든다.

## HOTP: 카운터에서 6자리 숫자로

HOTP는 세 단계로 코드를 만든다.

```python
def hotp(key: bytes, counter: int, digits: int = 6, algorithm: str = "SHA1") -> str:
    mac = hmac.new(key, struct.pack(">Q", counter), ALGORITHMS[algorithm]).digest()
    offset = mac[-1] & 0x0F                       # 마지막 바이트의 하위 4비트
    code = struct.unpack(">I", mac[offset:offset + 4])[0] & 0x7FFFFFFF  # 맨 앞 비트를 버린다
    return str(code % 10 ** digits).zfill(digits)  # 앞자리 0을 살린다
```

1. **HMAC** 카운터를 8바이트 빅엔디언 정수로 만들어 비밀값으로 HMAC-SHA1을 계산한다. 20바이트가 나온다
2. **동적 절단** 마지막 바이트의 하위 4비트를 오프셋으로 삼아, 그 위치부터 4바이트를 꺼낸다. 오프셋이 HMAC 결과에 따라 매번 달라져서 "동적"이다
3. **부호 비트 제거** 4바이트를 정수로 읽고 맨 앞 비트를 버려 31비트 양수로 만든다. RFC는 부호 있는 정수와 없는 정수를 다르게 계산하는 구현 차이를 피하려는 것이라고 설명한다
4. **자릿수 맞추기** 10의 6제곱으로 나눈 나머지를 6자리로 채운다
{: .logic-flow data-title="HOTP가 6자리 코드를 만드는 과정"}

`demo.py`의 첫 부분이 카운터 0에서 이 과정을 그대로 찍는다.

```text
1) 동적 절단 (카운터 0)
  HMAC-SHA1   cc93cf18508d94934c64b65d8ba7667fb7cde4b0
  offset      마지막 바이트 0xb0의 하위 4비트 = 0
  4바이트     cc93cf18 → 맨 앞 비트 제거 → 1284755224
  6자리       1284755224 mod 10^6 = 755224  (hotp() 결과 755224)
```

`755224`는 RFC 4226 부록 D의 카운터 0 값과 같다. 테스트는 카운터 0부터 9까지 열 개를 모두 대조한다. HMAC 자체가 처음이라면 [해시와 HMAC](/pki/hash-hmac/)을 먼저 읽는다.

## TOTP: 카운터 자리에 시간을 넣는다

TOTP는 HOTP의 카운터를 현재 시각으로 바꾼 것이다. RFC 6238의 기본값은 단계 길이 X = 30초, 시작 시각 T0 = 0(유닉스 시간의 시작)이다.

```python
def time_step(unix_time: float, period: int = 30, t0: int = 0) -> int:
    return int((unix_time - t0) // period)

def totp(key, unix_time, digits=6, period=30, algorithm="SHA1"):
    return hotp(key, time_step(unix_time, period), digits, algorithm)
```

그래서 같은 30초 안에서는 언제 계산해도 같은 코드가 나온다.

```text
2) 같은 30초 안에서는 같은 코드
  t=1111111080  단계 37037036  코드 081804
  t=1111111109  단계 37037036  코드 081804
  t=1111111110  단계 37037037  코드 050471
  t=1111111139  단계 37037037  코드 050471
  t=1111111140  단계 37037038  코드 266759
```

RFC 6238 부록 B는 SHA-1, SHA-256, SHA-512 각각에 대해 시각 여섯 개의 8자리 코드를 시험 벡터로 준다. 세 알고리즘의 비밀값 길이가 20, 32, 64바이트로 다르다는 점만 맞추면 `test_rfc6238_appendix_b`가 18개를 모두 통과한다. 위의 `081804`는 부록 B의 `07081804`(8자리)에서 뒤 6자리다.

이 시험 벡터에는 앞자리가 0인 코드가 들어 있다. 코드를 정수로 다루면 이 0이 사라진다.

```text
4) 앞자리 0
  RFC 시험 벡터  07081804
  정수로 저장했다 문자열로 바꾸면 7081804 → 같은가? False
```

열 번에 한 번꼴로 앞자리가 0인 코드가 나오므로, 정수로 저장하거나 입력칸을 숫자형으로 받아 다시 문자열로 바꾸면 그때마다 로그인이 실패한다. 코드는 처음부터 끝까지 문자열로 다루고, 만들 때 `zfill`로 자릿수를 채운다.

## 서버가 코드를 받을 때

코드를 만드는 것보다 받는 쪽이 어렵다. 휴대폰과 서버의 시계는 정확히 맞지 않고, 사용자가 코드를 보고 입력하는 사이에 30초 경계를 넘기도 한다. 반대로 너무 너그러우면 공격자가 맞힐 기회가 늘어난다. RFC 6238 5.2절은 다음을 요구한다.

- 네트워크 지연 때문에 과거 단계까지 비교할 수 있지만, 허용하는 지연은 **최대 한 단계**를 권한다.
- 한 번 통과한 코드는 **두 번째 시도에서 받으면 안 된다**(MUST NOT).

6절은 시계가 점점 어긋나는 기기를 위해 앞뒤로 몇 단계까지 볼지 한도를 정해 두라고 권한다. 예제의 `Verifier`는 앞뒤 한 단계씩(`window=1`)을 보고, 마지막으로 통과한 단계를 기억한다.

```python
def verify(self, code: str, unix_time: float) -> tuple[bool, str]:
    if len(code) != self.digits or not code.isdigit():
        return False, "형식 오류"
    now = time_step(unix_time, self.period)
    for step in range(now - self.window, now + self.window + 1):
        expected = hotp(self.key, step, self.digits)
        if hmac.compare_digest(expected, code):
            if step <= self.last_step:
                return False, f"재사용 거절 (단계 {step - now:+d})"
            self.last_step = step
            return True, f"통과 (단계 {step - now:+d})"
    return False, "불일치"
```

서버 시각을 고정하고, 휴대폰 시계가 어긋난 여러 경우를 차례로 넣은 결과다.

```text
3) 서버 시각 1111111111에서 받은 코드 (window=1)
  휴대폰이 50초 느림          코드 731029 → 불일치
  휴대폰이 20초 느림          코드 081804 → 통과 (단계 -1)
  방금 받은 코드를 다시 보냄      코드 081804 → 재사용 거절 (단계 -1)
  정상                   코드 050471 → 통과 (단계 +0)
  휴대폰이 40초 빠름          코드 266759 → 통과 (단계 +1)
```

- 50초 느린 휴대폰의 코드는 두 단계 전 것이라 거절된다.
- 같은 코드를 다시 보내면, 그 코드가 아직 허용 범위 안이어도 거절된다. 누군가 어깨너머로 본 코드나, 피싱 페이지가 가로챈 코드를 30초 안에 다시 쓰는 경우를 막는 장치다.
- `last_step`보다 **이전** 단계도 거절한다. 0단계 코드로 로그인한 뒤에 -1단계 코드가 오면, 그것도 이미 지나간 코드다.

`last_step`은 예제에서는 객체에 들어 있지만, 실제 서비스에서는 사용자별로 데이터베이스에 저장해야 한다. 서버가 여러 대라면 한 서버에서 통과한 단계를 다른 서버도 알아야 재사용을 막을 수 있다.

{: .note }
코드 비교에 `==` 대신 `hmac.compare_digest`를 쓴다. `==`는 첫 글자가 다르면 바로 끝나므로 비교에 걸린 시간이 몇 글자까지 맞았는지에 따라 달라질 수 있다. 6자리 코드는 30초면 바뀌어 실제 공격으로 이어지기는 어렵지만, 비밀과 관련된 값은 항상 같은 방식으로 비교하는 습관이 안전하다.

## 맞혀 볼 확률과 시도 제한

6자리 코드는 100만 가지다. 그런데 `window=1`이면 서버는 세 단계의 코드를 받아 주므로, 아무 숫자나 넣어도 맞을 확률이 100만 분의 3이 된다. 시도 횟수를 제한하지 않으면 얼마나 걸릴까.

```text
5) 맞혀 볼 확률 (6자리, window=1이면 한 번에 3개 코드가 정답)
  시도 제한 없음, 50% 확률까지             231049번 → 성공 확률 50.00%
  15분에 5번 제한, 하루                    480번 → 성공 확률 0.14%
  15분에 5번 제한, 30일                 14400번 → 성공 확률 4.23%
```

자동화하면 23만 번은 금방이다. 그래서 RFC 4226 7.3절은 시도 제한을 요구하고, 제한은 **로그인 세션을 넘어서** 적용해야 한다고 적는다(MUST). 세션을 새로 열 때마다 횟수가 초기화되면 제한이 없는 것과 같다. 위 계산처럼 15분에 5번으로 묶어도 한 달 동안 두드리면 4% 넘게 뚫린다. 그래서 실패가 이어지면 계정 소유자에게 알리고, 일정 횟수가 넘으면 다른 확인 절차를 요구하는 장치를 함께 둔다.

window를 넓히면 사용자는 편해지지만, 정답 코드 수가 늘어 맞힐 확률이 그만큼 커진다. 시계가 크게 어긋나는 사용자에게는 window를 넓히기보다, 기기 시간을 자동으로 맞추라고 안내하는 편이 낫다.

## 등록과 비밀값 보관

### QR 코드에 담기는 주소

인증 앱은 QR 코드에 담긴 `otpauth://` 주소를 읽어 비밀값을 저장한다.

```text
6) 인증 앱 등록 주소
  otpauth://totp/Example%3Ayep%40example.com?secret=GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ&issuer=Example
```

Google Authenticator 저장소의 Key Uri Format 문서가 이 형식을 설명한다. 비밀값은 Base32로 쓰고 끝의 `=` 패딩은 빼며, 라벨은 `발급자:계정` 꼴이고 `issuer` 파라미터와 라벨의 발급자는 같아야 한다. 같은 문서에는 알고리즘, 자릿수, 주기 파라미터를 Google Authenticator 구현이 무시한다는 설명도 적혀 있다. 인증 앱마다 지원 범위가 다르므로, 기본값인 SHA-1, 6자리, 30초를 쓰는 편이 가장 많은 앱에서 그대로 동작한다.

{: .warning }
TOTP의 SHA-1은 HMAC 안에서 쓰인다. 충돌 공격으로 문제가 된 것은 SHA-1 해시를 서명이나 인증서의 지문으로 쓸 때다. HMAC-SHA1은 그와 같은 방식으로 깨지지 않으므로, 호환성을 위해 TOTP 기본값으로 남아 있다.

### 비밀값은 해시로 저장할 수 없다

비밀번호는 해시로 저장한다. TOTP 비밀값은 그럴 수 없다. 서버가 매번 같은 비밀값으로 HMAC을 계산해야 하므로 원래 값을 꺼낼 수 있어야 한다. 그래서 데이터베이스에는 암호화해서 넣고, 암호화 키는 데이터베이스와 다른 곳(키 관리 서비스, 환경 변수 주입)에 둔다. 데이터베이스만 유출됐을 때 모든 사용자의 코드를 만들 수 있게 되는 일을 막기 위해서다. 암호화 방법은 [AES-GCM](/pki/aes-gcm/)에서 다뤘다.

비밀값은 RFC 4226이 요구하는 128비트 이상, 권장하는 160비트(20바이트)로 `secrets.token_bytes()`처럼 암호학적으로 안전한 난수에서 만든다. 사용자 정보나 시각으로 만들면 안 된다.

등록 때 함께 주는 복구 코드는 TOTP와 달리 서버가 원래 값을 알 필요가 없다. 사용자가 입력한 값과 맞는지만 보면 되므로 비밀번호처럼 해시해서 저장한다. 방법은 [Argon2id로 비밀번호 저장하기](/pki/argon2id-password-storage/)와 같다.

## TOTP가 막지 못하는 것

TOTP는 비밀번호가 유출됐을 때 그것만으로는 로그인하지 못하게 한다. 하지만 사용자가 가짜 로그인 페이지에 비밀번호와 코드를 함께 입력하면, 공격자는 그 코드를 30초 안에 진짜 서버로 넘겨 로그인할 수 있다. 코드에는 어느 사이트에 입력했는지가 담기지 않기 때문이다. 재사용 거절은 같은 코드를 두 번 쓰는 것을 막을 뿐, 공격자가 먼저 쓰는 것은 막지 못한다.

패스키는 이 문제를 다르게 푼다. 서명에 사이트 주소가 묶여 있어서 가짜 사이트에서는 진짜 사이트용 서명이 만들어지지 않는다. 자세한 구조는 [패스키](/pki/passkey/)에서 다뤘다.

## 흔한 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| 시도 제한을 세션마다 초기화한다 | 세션을 새로 열며 무한히 시도할 수 있다 | 계정 단위로 제한하고 실패가 이어지면 알린다 |
| 서버 시계를 맞추지 않는다 | 모든 사용자의 코드가 한꺼번에 어긋난다 | NTP로 서버 시간을 맞춘다 |
{: .compare}

## 참고

- [RFC 4226: HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226.html)
- [RFC 6238: TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238.html)
- [Google Authenticator: Key Uri Format](https://github.com/google/google-authenticator/wiki/Key-Uri-Format)
- [Python: hmac.compare_digest](https://docs.python.org/3/library/hmac.html#hmac.compare_digest)
- [Python: secrets](https://docs.python.org/3/library/secrets.html)
