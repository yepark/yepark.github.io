---
title: "OpenID Connect의 ID 토큰 확인하기"
description: "로컬에서 서명 키와 JWKS를 만들어 ID 토큰을 발급하고 검증한다. 잘못된 iss·aud·exp·nonce, 다른 키의 서명, alg none과 alg 혼동 토큰이 어느 검사에서 막히는지 Python 실행 결과로 확인한다."
parent: "보안"
study_group: login
nav_order: 14
permalink: /pki/openid-connect/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
seo:
  type: BlogPosting
tags: [Security, OAuth, OIDC, JWT, Python]
---

# OpenID Connect의 ID 토큰 확인하기
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/32e91c65-fd6c-405c-9096-5b0f11b4b356/artifact/50937cd7-936c-4ccf-9ee1-b3f7902a1c2e" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 23분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

노트 앱이 외부 로그인 제공자에서 ID 토큰을 받았다고 하자. 앱은 토큰에 쓰인 사용자 ID를 계정과 연결하기 전에 서명, 발급자, 받을 앱, 만료 시각, 로그인 요청과의 연결을 확인한다.

**OpenID Connect**, 줄여서 OIDC는 OAuth 2.0 위에 로그인 정보를 주고받는 규칙을 더한 표준이다. 액세스 토큰은 리소스 서버의 API에 접근할 때 쓰고, ID 토큰은 로그인하는 앱이 사용자의 인증 결과를 확인할 때 쓴다. ID 토큰은 JWT 형식이다. 아래의 **클레임**은 JWT 안에 들어 있는 이름과 값의 쌍을 말한다.

| 클레임 | 검증할 내용 |
| --- | --- |
| `iss` | 이 토큰의 발급자가 앱에서 설정한 로그인 제공자와 정확히 일치한다 |
| `sub` | 발급자가 부여한 사용자 식별자가 들어 있다 |
| `aud` | 이 토큰을 사용할 클라이언트에 앱의 `client_id`가 들어 있다 |
| `iat`, `exp` | 발급 시각과 만료 시각이 들어 있고 토큰의 유효 기간 안이다 |
| `nonce` | 앱이 이번 인증 요청을 시작할 때 보낸 값과 같다 |
{: .compare}

계정을 연결할 때는 `(iss, sub)`를 함께 쓴다. 서로 다른 발급자가 각자의 사용자에게 같은 `sub` 문자열을 부여할 수 있기 때문이다.

이 글은 네트워크와 실제 로그인 제공자 없이, 한 파일 안에서 발급자와 앱 역할을 모두 만든다. 정상 토큰 하나와 잘못된 토큰 여러 개를 넣어 어느 검사가 무엇을 막는지 실행 결과로 본다.

## 실습 파일

[예제 파일](/assets/examples/pki/oidc/oidc_demo.py)을 받아 실행한다. Python 3.13.18, PyJWT 2.15.0, cryptography 50.0.1에서 실행했다. alg 혼동을 보여 주는 잘못된 검증기는 표준 라이브러리 `hmac`, `hashlib`, `base64`, `json`으로만 짰다.

```bash
python3 -m pip install "PyJWT[crypto]"
python3 oidc_demo.py
```

키, `nonce`, 시각은 실행할 때마다 새로 만들어지므로 출력의 일부 값은 매번 다르다.

## 발급자 역할: 키 두 개와 JWKS

실제 제공자는 Discovery 문서의 `jwks_uri`로 공개 키 목록(JWKS)을 내놓는다. 예제는 RSA 2048비트 키 두 개를 만들고, `kid`라는 키 이름을 붙여 같은 형식의 dict로 만든다. 하나는 지난달 키, 하나는 이번 달 키라고 생각한다.

```python
issuer_keys = {
    "2026-11": rsa.generate_private_key(public_exponent=65537, key_size=2048),
    "2026-12": rsa.generate_private_key(public_exponent=65537, key_size=2048),
}
jwks_document = {"keys": [public_jwk(kid, key) for kid, key in issuer_keys.items()]}
```

```text
kid=2026-11 kty=RSA alg=RS256 e=AQAB n=qD0u9R-f5fX6h27a...
kid=2026-12 kty=RSA alg=RS256 e=AQAB n=ytgZigEcOT69lAfZ...
```

`e`와 `n`은 RSA 공개 키의 지수와 모듈러스다. 개인 키는 발급자만 가진다. 발급자는 `kid`를 헤더에 넣고 개인 키로 서명한다.

```text
헤더: {"alg":"RS256","kid":"2026-12","typ":"JWT"}
페이로드: {"iss": "https://login.example.test", "sub": "user-123", "aud": "notes-client", "iat": 1797510272, "exp": 1797510572, "nonce": "i4VLVP_8..."}
서명: 256바이트
```

JWT는 헤더, 페이로드, 서명을 base64url로 인코딩해 점으로 이은 문자열이다. 헤더와 페이로드는 암호화되지 않아서 누구나 읽을 수 있다. 서명이 256바이트인 것은 2048비트 RSA 키로 서명했기 때문이다.

## 앱 역할: verify_id_token

앱은 인증 요청을 시작할 때 `state`와 `nonce`를 만들어 로그인 세션에 보관한다. 토큰이 돌아오면 다음 함수로 검증한다.

```python
def verify_id_token(token, state, leeway=0):
    header = jwt.get_unverified_header(token)
    kid = header.get("kid")
    if kid not in trusted_keys:
        raise ValueError("unknown kid")

    claims = jwt.decode(
        token,
        trusted_keys[kid],
        algorithms=["RS256"],
        issuer=ISSUER,
        audience=CLIENT_ID,
        leeway=leeway,
        options={
            "require": ["iss", "sub", "aud", "iat", "exp", "nonce"],
            "strict_aud": True,
        },
    )
    if "azp" in claims and claims["azp"] != CLIENT_ID:
        raise ValueError("unexpected azp")

    expected_nonce = pending_logins.pop(state, None)  # 한 번 쓰면 없앤다
    if expected_nonce is None:
        raise ValueError("no pending login for state")
    nonce = claims["nonce"]
    if not isinstance(nonce, str) or not secrets.compare_digest(nonce.encode(), expected_nonce.encode()):
        raise ValueError("nonce mismatch")

    return claims["iss"], claims["sub"]
```

서명을 확인하기 전에 헤더에서 읽는 값은 `kid` 하나뿐이다. `kid`는 신뢰하는 키 목록에서 키를 고르는 데만 쓴다. 어떤 알고리즘으로 검증할지는 헤더가 아니라 앱이 `algorithms=["RS256"]`으로 정한다. 이 예제의 정책은 `aud`가 앱 하나를 나타내는 문자열인 경우만 받는다.

```text
검증: 통과 ('https://login.example.test', 'user-123')
같은 토큰을 다시 제출: 거부 ValueError: no pending login for state
```

`pending_logins.pop()`이 로그인 상태를 한 번 쓰고 없애므로, 같은 토큰을 다시 보내면 거부된다. OIDC Core는 `nonce`를 클라이언트 세션과 ID 토큰을 묶고 재전송 공격을 줄이는 값으로 설명한다.

1. **`kid`로 키 선택** 헤더의 `kid`가 신뢰하는 JWKS에 없으면 거부한다
2. **서명과 표준 클레임** `jwt.decode()`가 `RS256` 서명, `iss`, `aud`, `iat`, `exp`를 검증하고 필수 클레임을 요구한다
   - 실패: `InvalidSignatureError`, `InvalidIssuerError` 같은 `InvalidTokenError`
   - 통과: 다음 단계로
3. **`azp`가 있다면 `client_id`와 같은가?**
   - 다름: `ValueError`로 거부한다
   - 같음: 다음 단계로
4. **로그인 상태 소비** `state`로 보관한 `nonce`를 꺼내고 지운다
   - 없음: 이미 쓴 요청이거나 모르는 요청이므로 거부한다
5. **`nonce` 비교** `compare_digest`로 비교한다
   - 불일치: `ValueError`로 거부한다
   - 일치: `(iss, sub)`를 돌려준다
{: .logic-flow data-title="verify_id_token이 ID 토큰을 검증하는 흐름"}

## 잘못된 토큰을 하나씩 넣는다

예제는 정상 클레임에서 한 가지만 바꾼 토큰을 만들어 검증한다. 공격자 키를 쓴 두 줄과 서명 뒤에 페이로드를 바꾼 마지막 줄을 빼면, 모두 발급자의 진짜 개인 키로 서명한 토큰이다.

```text
이전 키(kid 2026-11)로 서명한 정상 토큰: 통과 ('https://login.example.test', 'user-123')
다른 발급자: 거부 InvalidIssuerError: Invalid issuer
끝에 / 하나 붙은 발급자: 거부 InvalidIssuerError: Invalid issuer
다른 앱용: 거부 InvalidAudienceError: Audience doesn't match (strict)
aud 배열에 다른 앱도 있음: 거부 InvalidAudienceError: Invalid claim format in token (strict)
azp가 다른 앱: 거부 ValueError: unexpected azp
10초 전에 만료: 거부 ExpiredSignatureError: Signature has expired
10초 전에 만료, leeway 30초: 통과 ('https://login.example.test', 'user-123')
iat가 1시간 뒤: 거부 ImmatureSignatureError: The token is not yet valid (iat)
nonce 없음: 거부 MissingRequiredClaimError: Token is missing the "nonce" claim
다른 로그인 요청의 nonce: 거부 ValueError: nonce mismatch
공격자 키로 서명, kid는 발급자 것: 거부 InvalidSignatureError: Signature verification failed
JWKS에 없는 kid: 거부 ValueError: unknown kid
서명은 그대로 두고 sub만 admin으로: 거부 InvalidSignatureError: Signature verification failed
```

첫 줄은 실패 사례가 아니라 키 교체 상황이다. JWKS에 지난달 키가 남아 있는 동안에는 그 키로 서명한 토큰도 받는다. 제공자가 키를 바꾸는 중에도 로그인이 끊기지 않는 이유다.

서명이 올바르다는 것은 "이 발급자가 만들었다"는 뜻일 뿐이다. 같은 발급자가 다른 앱에 준 토큰, 이미 만료된 토큰, 다른 로그인 요청에서 나온 토큰도 서명은 올바르다. 그래서 클레임 검사가 따로 필요하다.

`iss`는 문자열 그대로 비교한다. 끝에 `/` 하나만 붙어도 거부된다. OIDC Core도 발급자 식별자가 `iss`와 정확히 일치해야 한다고 적고 있다. 설정에 넣는 발급자 값은 Discovery 문서의 `issuer` 값을 그대로 쓴다.

`leeway`는 서버 사이의 시계 차이를 봐주는 여유 시간이다. 30초를 주자 10초 전에 만료된 토큰이 통과했다. RFC 7519는 이 여유를 보통 몇 분 이내로 둔다고 설명한다. 크게 잡을수록 만료된 토큰을 받는 시간도 길어진다.

## 검사마다 막는 공격

| 검사 | 실습에서 거부된 토큰 | 막는 상황 |
| --- | --- | --- |
| 서명 (`RS256`, 신뢰한 키) | 공격자 키로 서명, `sub`만 바꾼 토큰 | 누군가 클레임을 지어내거나 고친다 |
| `kid`가 JWKS에 있음 | 모르는 `kid` | 공격자가 고른 키로 검증하게 만든다 |
| `algorithms` 고정 | `alg: none`, `alg: HS256` 토큰 | 헤더로 검증 방식을 바꾼다 |
| `iss` 정확히 일치 | 다른 발급자, 끝에 `/`가 붙은 발급자 | 다른 제공자가 낸 토큰을 받는다 |
| `aud`, `azp` | 다른 앱용, 다른 앱이 섞인 배열 | 다른 앱에 발급된 토큰을 이 앱에 쓴다 |
| `exp`, `iat` | 만료된 토큰, 발급 시각이 미래인 토큰 | 유출된 오래된 토큰을 다시 쓴다 |
| `nonce`, 로그인 상태 소비 | 다른 요청의 `nonce`, 같은 토큰 재제출 | 다른 로그인 흐름의 토큰을 끼워 넣거나 재전송한다 |
| 필수 클레임 | `nonce`가 없는 토큰 | 검사할 값이 없어 검사가 조용히 건너뛰어진다 |
{: .compare}

## 헤더의 alg를 믿으면 생기는 일

JWT 헤더의 `alg`는 서명 전에 읽을 수 있고, 공격자가 마음대로 쓸 수 있다. 예제에는 헤더가 시키는 대로 검증하는 함수를 일부러 넣었다. 따라 하면 안 되는 코드다.

```python
def naive_verify(token, public_key_pem):
    h, p, s = token.split(".")
    alg = json.loads(b64url_decode(h))["alg"]
    signing_input = f"{h}.{p}".encode()
    if alg == "none":
        pass
    elif alg == "HS256":
        expected = hmac.new(public_key_pem, signing_input, hashlib.sha256).digest()
        if not hmac.compare_digest(expected, b64url_decode(s)):
            raise ValueError("bad HMAC")
    elif alg == "RS256":
        ...  # 공개 키로 RSA 서명 검증
    return json.loads(b64url_decode(p))["sub"]
```

공격자는 개인 키 없이 두 가지 토큰을 만든다. 하나는 `alg`를 `none`으로 두고 서명을 비운 토큰이다. 다른 하나는 `alg`를 `HS256`으로 두고, **누구나 받을 수 있는 공개 키 PEM 바이트**를 HMAC 비밀로 써서 서명한 토큰이다. 둘 다 `sub`를 `admin`으로 바꿨다.

```text
alg none -> 잘못된 검증기: 통과 admin
alg none -> verify_id_token: 거부 InvalidAlgorithmError: The specified alg value is not allowed
alg HS256, 공개 키를 HMAC 비밀로 -> 잘못된 검증기: 통과 admin
alg HS256, 공개 키를 HMAC 비밀로 -> verify_id_token: 거부 InvalidAlgorithmError: The specified alg value is not allowed
PyJWT에 HS256까지 허용하고 PEM을 키로 준 경우: 거부 InvalidKeyError: The specified key is an asymmetric key or x509 certificate and should not be used as an HMAC secret.
```

잘못된 검증기는 두 위조 토큰을 모두 `admin`으로 받아들였다. `verify_id_token()`은 `algorithms=["RS256"]` 때문에 둘 다 서명 계산 전에 거부했다. RFC 8725는 이 두 공격을 약한 서명 검증의 예로 들고, 라이브러리가 호출자에게 허용할 알고리즘을 지정하게 하고 그 밖의 알고리즘을 쓰지 말아야 한다고 정한다.

마지막 줄은 PyJWT가 한 번 더 막아 준 경우다. 허용 목록에 `HS256`을 잘못 넣어도 PyJWT 2.15.0은 PEM 형식의 공개 키를 HMAC 비밀로 쓰기를 거부했다. 다만 이것은 라이브러리의 추가 방어다. 허용 목록에는 제공자가 실제로 쓰는 알고리즘만 넣는다. OIDC Core는 ID 토큰의 `alg` 기본값을 `RS256`으로, 또는 클라이언트 등록 때 정한 값으로 둔다.

## 라이브러리를 써도 생기는 실수

검증 라이브러리를 써도 호출 방법에 따라 결과가 달라진다.

```text
공개 키 객체를 주고 algorithms 인자를 뺌: 거부 DecodeError: It is required that you pass in a value for the "algorithms" argument when calling decode().
서명 검증을 끄고 읽음 (alg none 토큰): 통과 admin
```

PyJWT 2.15.0은 공개 키 객체를 넘길 때 `algorithms`를 빼면 아예 실행을 거부한다. 반면 `verify_signature: False`로 읽으면 위조한 `alg: none` 토큰의 `sub`도 그대로 나온다. 디버깅용으로 토큰 내용을 볼 때만 쓰고, 그 결과를 로그인 판단에 쓰지 않는다.

실습 중에 본 다른 동작도 하나 있다. 키 자리에 JWKS에서 만든 `PyJWK` 객체를 넘기면 `algorithms`를 빼도 JWK의 `alg` 값으로 검증해 통과했다. 그래도 예제는 `algorithms`를 명시한다. JWKS의 키마다 `alg`가 들어 있다는 보장이 없고, 허용 알고리즘이 코드에 보이는 편이 검토하기 쉽다.

## 실제 로그인에서는 제공자의 공개 키를 가져온다

Authorization Code Flow에서는 사용자가 제공자에서 로그인한 뒤 앱이 코드 하나를 돌려받는다. 앱은 그 코드를 제공자의 토큰 엔드포인트에 보내 토큰을 받는다. `nonce`를 인증 요청에 실었다면 응답에도 같은 값이 있어야 한다. 서버의 로그인 세션에 요청 당시 값을 보관하고, 인증 요청이 성공하면 그 요청의 상태를 소비한다.

실제 앱에서 공개 키의 출처는 설정한 제공자의 Discovery 문서다. 문서의 `issuer`를 설정과 대조하고 문서의 `jwks_uri`에서 검증용 공개 키 목록을 읽는다. 제공자는 키를 바꿀 수 있다. 처음 보는 `kid`가 오면 키 교체 직후일 수 있으므로 JWKS를 다시 받아 확인하되, 다시 받는 빈도는 제한한다. 운영에서는 제공자 설정과 키 교체를 처리하는 OIDC 클라이언트 라이브러리를 사용한다.

1. **인증 요청** 앱이 `state`와 `nonce`를 실어 보내고 요청 당시 값을 서버의 로그인 세션에 보관한다
2. **코드 수신** 사용자가 제공자에서 로그인한 뒤 앱이 코드 하나를 돌려받는다
3. **토큰 교환** 앱이 코드를 제공자의 토큰 엔드포인트에 보내 토큰을 받는다
4. **공개 키 준비** Discovery 문서의 `issuer`를 설정과 대조하고 `jwks_uri`에서 공개 키 목록을 읽는다
5. **ID 토큰 검증** `kid`로 키를 고르고 서명, `iss`, `aud`, `exp`를 확인한다
6. **응답의 `nonce`가 요청 때 값과 같은가?**
   - 다름: 로그인을 거부한다
   - 같음: 그 요청의 상태를 소비하고 `(iss, sub)`로 계정을 찾는다
{: .logic-flow data-title="Authorization Code Flow에서 토큰을 받는 흐름"}

{: .note }
OIDC 표준은 `aud`가 여러 앱의 배열인 형태도 정의한다. 해당 형태를 지원한다면 자신의 클라이언트 ID가 들어 있는지, 추가 대상이 모두 신뢰할 수 있는지 확인한다. `azp`를 사용하는 경우에는 그 값이 이 앱의 클라이언트 ID와 맞는지도 확인한다. 예제는 단일 대상만 받도록 `strict_aud`를 사용해서 배열을 거부했다.

## 흔한 실수

| 실수 | 결과 | 대신 할 일 |
| --- | --- | --- |
| 헤더의 `alg`대로 검증한다 | `alg: none`, 공개 키로 만든 `HS256` 토큰이 `admin`으로 통과 | 허용 알고리즘을 코드에서 고정한다 |
| `verify_signature: False`로 읽은 값을 쓴다 | 위조 토큰의 `sub`가 그대로 나온다 | 로그인 판단에는 검증된 결과만 쓴다 |
| 서명만 보고 클레임은 안 본다 | 다른 앱용, 만료된 토큰도 서명은 올바르다 | `iss`, `aud`, `exp`, `nonce`를 모두 확인한다 |
| `nonce`를 필수로 두지 않는다 | 실습은 `require`에 넣어 두어 `MissingRequiredClaimError`로 거부했다 | 요청에 보냈다면 필수 클레임으로 지정한다 |
| 로그인 상태를 지우지 않는다 | 같은 토큰을 다시 내도 `nonce`가 맞는다. 실습은 지워서 재제출을 거부했다 | `nonce`를 한 번 쓰고 없앤다 |
| `iss`를 대충 비교한다 | 끝의 `/` 하나로도 달라진다 | Discovery 문서의 `issuer`를 그대로 설정에 쓴다 |
| `leeway`를 크게 잡는다 | 30초에 10초 전 만료 토큰이 통과 | 시계 차이만큼만 짧게 둔다 |
| `sub`만으로 계정을 찾는다 | 다른 발급자의 같은 `sub` 문자열이 같은 계정에 연결될 수 있다 | `(iss, sub)`를 함께 쓴다 |
{: .compare}

## 정리

- 서명은 발급자가 만들었다는 것만 보장한다. 다른 앱용, 만료된 토큰, 다른 로그인 요청의 토큰도 서명은 올바르다.
- 검증할 알고리즘은 앱이 정한다. 헤더의 `alg`를 따르면 `alg: none`과 alg 혼동 토큰이 통과한다.
- 헤더에서는 `kid`만 읽어 신뢰하는 JWKS에서 키를 고른다. JWKS에 이전 키를 남겨 두면 키 교체 중에도 로그인이 이어진다.
- `iss`는 정확히, `aud`와 `azp`는 이 앱의 `client_id`로, `exp`와 `iat`는 짧은 `leeway`로 확인한다.
- `nonce`는 필수로 요구하고, 로그인 상태와 함께 한 번 쓰고 지운다. 계정은 `(iss, sub)`로 연결한다.
{: .summary}

다음에는 신뢰한 공개 키로 서명을 확인한다는 원리가 HTTPS 인증서에 어떻게 쓰이는지 이어서 볼 수 있다. [X.509 인증서와 신뢰 체인]({{ '/pki/x509/' | relative_url }})

## 참고

- [OpenID Connect Core 1.0, 3.1.3.7절 ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation)
- [OpenID Connect Discovery 1.0, 제공자 메타데이터와 공개 키](https://openid.net/specs/openid-connect-discovery-1_0.html#ProviderMetadata)
- [RFC 7519: JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html)
- [RFC 7515: JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515.html)
- [RFC 8725: JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html)
- [PyJWT 검증 API](https://pyjwt.readthedocs.io/en/stable/api.html#jwt.decode)
