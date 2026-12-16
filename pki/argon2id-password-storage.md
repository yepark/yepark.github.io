---
title: "Argon2id로 비밀번호 저장하고 로그인 때 갱신하기"
description: "비밀번호를 Argon2id로 해시하고 무작위 salt를 확인한다. 이전 설정으로 저장한 해시를 검증한 뒤 새 설정으로 갱신하는 Python 예제를 실행한다."
parent: "보안"
study_group: login
nav_order: 13
permalink: /pki/argon2id-password-storage/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-01
last_modified_date: 2026-12-01
seo:
  type: BlogPosting
tags: [Security, Argon2id, Password-Storage, Python]
---

# Argon2id로 비밀번호 저장하고 로그인 때 갱신하기
{: .no_toc }

{% include article-toc.md %}

비밀번호를 저장할 때는 가입 시 만든 해시 문자열을 보관한다. 로그인에서는 사용자가 그때 입력한 비밀번호로 저장된 해시를 검증한다. 해시를 만드는 데 더 많은 계산을 쓰도록 설정을 바꿨다면, 다음 로그인에 성공했을 때 새 설정으로 해시를 갱신할 수 있다.

**Argon2id**는 비밀번호 해시를 만들 때 정해 둔 양의 메모리와 계산을 사용한다. 덕분에 유출된 해시와 비교할 비밀번호 후보를 많이 시험하는 데 비용이 든다.

## 같은 비밀번호도 저장 문자열이 달라진다

아래를 `argon2_demo.py`로 저장한다. 데이터를 담는 `stored_hash` 변수가 DB에서 읽은 해시를 대신한다.

```python
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

previous = PasswordHasher(time_cost=2, memory_cost=19 * 1024, parallelism=1)
current = PasswordHasher(time_cost=3, memory_cost=19 * 1024, parallelism=1)


def check_password(password, stored_hash):
    try:
        current.verify(stored_hash, password)
    except VerifyMismatchError:
        return False, None

    if current.check_needs_rehash(stored_hash):
        return True, current.hash(password)

    return True, None


sample_password = "only-a-local-example"
stored_hash = previous.hash(sample_password)
same_password_hash = previous.hash(sample_password)
print("이전 설정:", "$".join(stored_hash.split("$")[1:4]))
print("salt가 다른가:", stored_hash.split("$")[4] != same_password_hash.split("$")[4])
print("오답:", check_password("wrong-password", stored_hash))

ok, replacement = check_password(sample_password, stored_hash)
assert ok and replacement is not None
stored_hash = replacement
print("정답:", ok)
print("갱신 설정:", "$".join(stored_hash.split("$")[1:4]))
print("다시 로그인:", check_password(sample_password, stored_hash))
```

Python 3.13.18과 `argon2-cffi` 25.1.0에서 실행했다.

```bash
uv run --no-project --python 3.13 --with 'argon2-cffi==25.1.0' python argon2_demo.py
```

```text
이전 설정: argon2id$v=19$m=19456,t=2,p=1
salt가 다른가: True
오답: (False, None)
정답: True
갱신 설정: argon2id$v=19$m=19456,t=3,p=1
다시 로그인: (True, None)
```

`salt`는 해시를 만들 때 비밀번호와 함께 넣는 무작위 값이다. 라이브러리가 `hash()`를 호출할 때마다 새 값을 만든다. 같은 비밀번호를 넣어도 salt가 달라 결과가 달라진다. DB에는 알고리즘과 설정, salt, 해시가 함께 들어 있는 전체 문자열을 저장한다. 검증에도 그 전체 문자열을 넘긴다.

## 검증에 성공한 순간 새 해시를 만든다

`current.verify()`는 저장 문자열에 기록된 설정과 salt를 사용한다. `PasswordHasher`의 현재 설정을 `t=3`으로 바꿔도 이전 설정 `t=2`로 만든 해시를 검증할 수 있는 이유다.

`check_needs_rehash()`는 저장 문자열의 설정이 현재 설정과 다른지 확인한다. 다르면 방금 검증한 비밀번호로 새 해시를 만든다. 다음 로그인에서 설정이 같으면 다시 쓸 값이 없어서 `(True, None)`을 반환한다.

실제 DB에서는 새 해시를 저장할 때 방금 검증한 해시가 아직 저장되어 있는지 확인한다. 예를 들어 업데이트 조건에 사용자 ID와 이전 해시를 모두 넣는다. 검증을 마친 사이에 비밀번호가 바뀌면 이 조건에 맞는 행이 없어져 새 비밀번호를 덮어쓰지 않는다.

1. **로그인 요청** 사용자가 입력한 비밀번호와 DB에 저장한 해시 문자열을 준비한다
2. **`current.verify(stored_hash, password)`** 저장 문자열에 기록된 설정과 salt로 검증한다
   - 불일치: `VerifyMismatchError`, `(False, None)`을 반환한다
   - 손상: 저장 문자열 자체가 손상됐다면 검증 처리 오류로 기록하고 로그인 실패
   - 일치: 다음 단계로
3. **`check_needs_rehash(stored_hash)`** 저장 문자열의 설정이 현재 설정과 다른지 본다
   - 설정이 같음: 다시 쓸 값이 없어 `(True, None)`을 반환한다
   - 설정이 다름: 방금 검증한 비밀번호로 새 해시를 만든다
4. **새 해시 저장** 업데이트 조건에 사용자 ID와 이전 해시를 모두 넣는다
   - 행이 있음: 새 해시로 바꾼다
   - 행이 없음: 그 사이 비밀번호가 바뀐 것이므로 덮어쓰지 않는다
{: .logic-flow data-title="로그인 때 검증하고 해시를 갱신하는 흐름"}

{: .note }
`verify()`의 첫째 인자는 서버가 저장한 해시다. 요청에서 받는 값은 사용자가 입력한 비밀번호다. 저장 문자열 자체가 손상된 경우에는 검증 처리 오류로 기록하고 로그인을 실패로 처리한다. 해시 문자열과 입력 비밀번호는 로그에 적지 않는다.

## m, t, p를 고른다

| 값 | 뜻 |
| --- | --- |
| `m` | 해시 한 번에 사용할 메모리. 단위는 KiB다 |
| `t` | 메모리를 처리하는 반복 횟수 |
| `p` | 내부 계산을 나누는 병렬도 |

예제의 이전 설정은 OWASP가 제시한 최소값 조합 중 하나인 19 MiB, 2회, 병렬도 1이다. 새 설정은 실습에서 바뀐 값을 확인하기 위해 반복 횟수를 3으로 올렸다. 서비스 설정은 서버에서 동시에 로그인 요청을 처리할 때의 지연과 메모리 사용량을 측정해 고른다. 모든 서버가 같은 정책을 사용해야 요청이 다른 서버로 갈 때마다 서로의 설정으로 다시 해시하는 일을 피할 수 있다.

## 정리

- 새 비밀번호는 `hash()`로 저장 문자열을 만들고, 로그인 때는 `verify()`에 저장 문자열과 입력 비밀번호를 준다.
- 과거 설정으로 저장한 해시도 그 설정과 함께 검증한다. 검증 성공 후 현재 설정과 다를 때만 새 해시를 만든다.
- 저장 해시 변경은 검증 당시 해시가 여전히 저장되어 있을 때만 적용한다.

외부 로그인 제공자가 사용자를 인증하는 경우에는 앱이 받는 ID 토큰을 검증한다. [OpenID Connect의 ID 토큰 확인하기]({{ '/pki/openid-connect/' | relative_url }})

## 참고

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [RFC 9106, Argon2 권장 설정](https://www.rfc-editor.org/rfc/rfc9106.html#section-7.4)
- [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html#argon2.PasswordHasher)
