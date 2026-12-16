---
title: "OpenID Connect의 ID 토큰 확인하기"
description: "OAuth 2.0과 OpenID Connect가 맡는 일, ID 토큰과 액세스 토큰의 용도, issuer·audience·만료 시각·nonce 검증을 Python으로 재현한다."
parent: "보안"
study_group: login
nav_order: 14
permalink: /pki/openid-connect/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [Security, OAuth, OIDC, JWT, Python]
---

# OpenID Connect의 ID 토큰 확인하기
{: .no_toc }

{% include article-toc.md %}

노트 앱이 외부 로그인 제공자에서 ID 토큰을 받았다고 하자. 앱은 토큰에 쓰인 사용자 ID를 계정과 연결하기 전에 서명, 발급자, 받을 앱, 만료 시각, 로그인 요청과의 연결을 확인한다.

**OpenID Connect**, 줄여서 OIDC는 OAuth 2.0 위에 로그인 정보를 주고받는 규칙을 더한 표준이다. 액세스 토큰은 리소스 서버의 API에 접근할 때 쓰고, ID 토큰은 로그인하는 앱이 사용자의 인증 결과를 확인할 때 쓴다. ID 토큰은 JWT 형식이다. 아래의 **클레임**은 JWT 안에 들어 있는 이름과 값의 쌍을 말한다.

| 클레임 | 검증할 내용 |
| --- | --- |
| `iss` | 이 토큰의 발급자가 앱에서 설정한 로그인 제공자와 일치한다 |
| `sub` | 발급자가 부여한 사용자 식별자가 들어 있다 |
| `aud` | 이 토큰을 사용할 클라이언트에 앱의 `client_id`가 들어 있다 |
| `iat`, `exp` | 발급 시각과 만료 시각이 들어 있고 토큰의 유효 기간 안이다 |
| `nonce` | 앱이 이번 인증 요청을 시작할 때 보낸 값과 같다 |
{: .compare}

계정을 연결할 때는 `(iss, sub)`를 함께 쓴다. 서로 다른 발급자가 각자의 사용자에게 같은 `sub` 문자열을 부여할 수 있기 때문이다.

## 받을 앱과 로그인 요청이 맞는지 실행해 본다

아래를 `oidc_demo.py`로 저장한다. 실습은 네트워크 없이 서명된 토큰을 만든다. 예제의 발급자는 실행할 때 만든 RSA 개인 키로 서명하고, 앱 역할인 `verify_id_token()`은 대응하는 공개 키로 검증한다. 이 예제의 정책은 `aud`가 앱 하나를 나타내는 문자열인 경우만 받는다.

```python
import secrets
import time

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

ISSUER = "https://login.example.test"
CLIENT_ID = "notes-client"


def verify_id_token(token, public_key, expected_nonce):
    claims = jwt.decode(
        token,
        public_key,
        algorithms=["RS256"],
        issuer=ISSUER,
        audience=CLIENT_ID,
        options={
            "require": ["iss", "sub", "aud", "iat", "exp", "nonce"],
            "strict_aud": True,
        },
    )
    if "azp" in claims and claims["azp"] != CLIENT_ID:
        raise ValueError("unexpected authorized party")

    nonce = claims["nonce"]
    if not isinstance(nonce, str) or not secrets.compare_digest(
        nonce.encode(), expected_nonce.encode()
    ):
        raise ValueError("nonce mismatch")

    return claims["iss"], claims["sub"]


# 외부 로그인 서버 대신 이 실행에서만 쓰는 키로 응답을 만든다.
private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
public_key = private_key.public_key()
request_nonce = secrets.token_urlsafe(32)
now = int(time.time())

claims = {
    "iss": ISSUER,
    "sub": "user-123",
    "aud": CLIENT_ID,
    "iat": now,
    "exp": now + 300,
    "nonce": request_nonce,
}


def sign(claims):
    return jwt.encode(claims, private_key, algorithm="RS256")


print("정상:", verify_id_token(sign(claims), public_key, request_nonce))

examples = {
    "다른 앱용": {**claims, "aud": "another-client"},
    "만료됨": {**claims, "iat": now - 300, "exp": now - 1},
    "다른 로그인 요청": {**claims, "nonce": secrets.token_urlsafe(32)},
}

for label, sample in examples.items():
    try:
        verify_id_token(sign(sample), public_key, request_nonce)
    except (jwt.InvalidTokenError, ValueError) as error:
        print(f"{label}: {type(error).__name__}")
    else:
        raise AssertionError(f"검증에 실패해야 함: {label}")
```

Python 3.13.18과 PyJWT 2.15.1에서 실행했다.

```bash
uv run --no-project --python 3.13 --with 'PyJWT[crypto]==2.15.1' python oidc_demo.py
```

```text
정상: ('https://login.example.test', 'user-123')
다른 앱용: InvalidAudienceError
만료됨: ExpiredSignatureError
다른 로그인 요청: ValueError
```

세 실패 사례에도 발급자 키로 만든 올바른 서명이 붙어 있다. 앱은 서명을 검증한 뒤에도 각 클레임을 확인해야 한다. 예제에서는 `jwt.decode()`가 서명, `iss`, `aud`, 시간 정보를 검증한다. 호출 코드는 신뢰할 알고리즘을 `RS256`으로 지정하고, 로그인 요청에 묶어 둔 `nonce`까지 직접 비교한다.

`verify_id_token()`이 따라가는 순서는 이렇다.

1. **서명과 표준 클레임** `jwt.decode()`가 `RS256` 서명, `iss`, `aud`, 시간 정보를 검증하고 필수 클레임을 요구한다
2. **`decode`를 통과했나?**
   - 실패: `InvalidAudienceError`, `ExpiredSignatureError` 같은 `InvalidTokenError`가 난다
   - 통과: 다음 단계로
3. **`azp`가 있다면 `client_id`와 같은가?**
   - 다름: `ValueError`로 거부한다
   - 같음: 다음 단계로
4. **`nonce`가 이번 요청의 값과 같은가?** `compare_digest`로 비교한다
   - 불일치: `ValueError`로 거부한다
   - 일치: 다음 단계로
5. **결과** `(iss, sub)`를 돌려준다
{: .logic-flow data-title="verify_id_token이 ID 토큰을 검증하는 흐름"}

## 실제 로그인에서는 제공자의 공개 키를 가져온다

Authorization Code Flow에서는 사용자가 제공자에서 로그인한 뒤 앱이 코드 하나를 돌려받는다. 앱은 그 코드를 제공자의 토큰 엔드포인트에 보내 토큰을 받는다. `nonce`를 인증 요청에 실었다면 응답에도 같은 값이 있어야 한다. 서버의 로그인 세션에 요청 당시 값을 보관하고, 인증 요청이 성공하면 그 요청의 상태를 소비한다.

실제 앱에서 공개 키의 출처는 설정한 제공자의 Discovery 문서다. 문서의 `issuer`를 설정과 대조하고 문서의 `jwks_uri`에서 검증용 공개 키 목록을 읽는다. 제공자는 키를 바꿀 수 있으므로 운영에서는 제공자 설정을 관리하고 키 교체를 처리하는 OIDC 클라이언트 라이브러리를 사용한다.

1. **인증 요청** 앱이 `nonce`를 실어 보내고 요청 당시 값을 서버의 로그인 세션에 보관한다
2. **코드 수신** 사용자가 제공자에서 로그인한 뒤 앱이 코드 하나를 돌려받는다
3. **토큰 교환** 앱이 코드를 제공자의 토큰 엔드포인트에 보내 토큰을 받는다
4. **공개 키 준비** Discovery 문서의 `issuer`를 설정과 대조하고 `jwks_uri`에서 공개 키 목록을 읽는다
5. **응답의 `nonce`가 요청 때 값과 같은가?**
   - 일치: 인증 요청이 성공하면 그 요청의 상태를 소비한다
{: .logic-flow data-title="Authorization Code Flow에서 토큰을 받는 흐름"}

{: .note }
OIDC 표준은 `aud`가 여러 앱의 배열인 형태도 정의한다. 해당 형태를 지원한다면 자신의 클라이언트 ID가 들어 있는지, 추가 대상이 모두 신뢰할 수 있는지 확인한다. `azp`를 사용하는 경우에는 그 값이 이 앱의 클라이언트 ID와 맞는지도 확인한다. 예제는 단일 대상만 받도록 `strict_aud`를 사용한다.

## 정리

- ID 토큰을 계정에 연결하기 전에 신뢰할 제공자의 키와 설정을 기준으로 서명과 클레임을 검증한다.
- 로그인 요청에 `nonce`를 보냈다면 응답의 `nonce`가 그 요청과 일치해야 한다.
- 여러 로그인 제공자를 쓸 때는 `(iss, sub)` 조합으로 계정을 연결한다.
{: .summary}

다음에는 신뢰한 공개 키로 서명을 확인한다는 원리가 HTTPS 인증서에 어떻게 쓰이는지 이어서 볼 수 있다. [X.509 인증서와 신뢰 체인]({{ '/pki/x509/' | relative_url }})

## 참고

- [OpenID Connect Core 1.0, ID 토큰과 검증](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation)
- [OpenID Connect Discovery 1.0, 제공자 메타데이터와 공개 키](https://openid.net/specs/openid-connect-discovery-1_0.html#ProviderMetadata)
- [PyJWT 검증 API](https://pyjwt.readthedocs.io/en/stable/api.html#jwt.decode)
