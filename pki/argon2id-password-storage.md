---
title: "Argon2id로 비밀번호 저장하고 로그인 때 갱신하기"
description: "Argon2id 저장 문자열을 분해해 salt와 설정으로 같은 해시를 다시 계산하고, 오답과 변조된 해시가 내는 오류, 로그인 때 새 설정으로 갱신하는 흐름, 설정별 시간과 메모리 측정값을 Python으로 확인한다."
parent: "보안"
study_group: login
nav_order: 13
permalink: /pki/argon2id-password-storage/
date: 2026-12-01
first_written: 2026-12-01
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
seo:
  type: BlogPosting
tags: [Security, Argon2id, Password-Storage, Python]
---

# Argon2id로 비밀번호 저장하고 로그인 때 갱신하기
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/ec8a839f-4f00-4829-b101-c1037cf40386/artifact/ee753027-0e60-4f94-b9a7-f26665028a46" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 22분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

비밀번호를 저장할 때는 가입 시 만든 해시 문자열을 보관한다. 로그인에서는 사용자가 그때 입력한 비밀번호로 저장된 해시를 검증한다. 해시를 만드는 데 더 많은 계산을 쓰도록 설정을 바꿨다면, 다음 로그인에 성공했을 때 새 설정으로 해시를 갱신할 수 있다.

**Argon2id**는 비밀번호 해시를 만들 때 정해 둔 양의 메모리와 계산을 사용한다. 덕분에 유출된 해시와 비교할 비밀번호 후보를 많이 시험하는 데 비용이 든다.

이 글은 저장 문자열을 직접 분해하고, 어떤 입력이 어떤 오류로 끝나는지 본다. 이어서 설정을 바꿨을 때 DB의 값이 어떻게 갱신되는지, 설정마다 시간과 메모리가 얼마나 드는지를 실행 결과로 확인한다.

## 실습 파일

[예제 파일](/assets/examples/pki/argon2id/argon2id_demo.py)을 받아 실행한다. Python 3.13.18, `argon2-cffi` 25.1.0, `argon2-cffi-bindings` 26.2.0으로 x86_64 Linux(CPU 코어 4개)에서 실행했다. DB 실습은 표준 라이브러리 `sqlite3`의 메모리 DB를 쓴다.

```bash
python3 -m pip install argon2-cffi
python3 argon2id_demo.py          # 측정 포함, 이 기계에서 약 10초
python3 argon2id_demo.py --quick  # 측정 생략
```

메모리 측정은 Linux의 `/proc/self/status`를 읽는다. 다른 OS에서는 `--quick`으로 앞부분만 실행한다. salt는 매번 새로 만들어지므로 저장 문자열과 시간 값은 실행할 때마다 조금씩 다르다.

## 저장 문자열을 뜯어 본다

`argon2-cffi`의 `PasswordHasher`는 `hash()`가 돌려준 문자열 하나에 검증에 필요한 정보를 모두 담는다. 아래는 OWASP가 제시한 최소 설정 중 하나인 19 MiB, 반복 2회, 병렬도 1로 만든 결과다.

```python
owasp_min = PasswordHasher(time_cost=2, memory_cost=19 * 1024, parallelism=1)
stored = owasp_min.hash(PASSWORD)
_, variant, ver, params, salt_b64, hash_b64 = stored.split("$")
```

```text
저장 문자열: $argon2id$v=19$m=19456,t=2,p=1$/FSWN6vEhcnmlw/xWFBGVQ$F57fZEOhRZ1uJu/wPSivO/rcjdzshmKs1NYbeKA4d6Q
알고리즘: argon2id
버전: v=19
설정: m=19456,t=2,p=1
salt: base64 22자 -> 16바이트
해시: base64 43자 -> 32바이트
문자열의 salt와 설정으로 다시 계산한 값이 같은가: True
같은 비밀번호를 한 번 더 hash()한 결과와 같은가: False
```

| 부분 | 예시 값 | 뜻 |
| --- | --- | --- |
| 알고리즘 | `argon2id` | Argon2의 세 변형 중 id |
| 버전 | `v=19` | Argon2 1.3, 16진수로 0x13 |
| 설정 | `m=19456,t=2,p=1` | 메모리(KiB), 반복 횟수, 병렬도 |
| salt | 22자 | 패딩 없는 base64, 16바이트 |
| 해시 | 43자 | 패딩 없는 base64, 32바이트 |
{: .compare}

예제는 문자열에서 꺼낸 salt와 설정을 저수준 함수 `hash_secret_raw()`에 넣어 32바이트를 다시 계산한다. 결과가 문자열의 해시 부분과 같다. 검증은 이 계산을 다시 하는 일이다.

반대로 같은 비밀번호로 `hash()`를 다시 부르면 결과가 다르다. `hash()`는 부를 때마다 새 salt를 만든다. 그래서 로그인 검증을 `hash(입력) == 저장값`으로 짜면 정답도 항상 실패한다. 검증에는 `verify(저장값, 입력)`을 쓴다.

RFC 9106은 비밀번호 해시의 salt로 16바이트를 권장한다. 라이브러리 기본값도 이 길이다.

```text
time_cost=3 memory_cost=65536 parallelism=4 hash_len=32 salt_len=16 type=ID
```

이 기본값은 RFC 9106의 두 번째 권장 설정인 64 MiB, 반복 3회, 병렬도 4와 같다.

## 어떤 입력이 어떤 오류로 끝나는가

예제는 정답, 오답, 저장 문자열의 여러 부분을 바꾼 값을 `verify()`에 넣는다.

```text
정답: 통과
오답: VerifyMismatchError
해시 부분 한 글자 변경: VerifyMismatchError
salt 부분 한 글자 변경: VerifyMismatchError
t=2를 t=1로 변경: VerifyMismatchError
argon2id를 argon2i로 변경: VerifyMismatchError
뒤쪽이 잘린 문자열: VerificationError (Decoding failed)
빈 문자열: InvalidHashError
```

salt나 설정을 바꾸면 다시 계산한 값이 저장된 해시와 달라진다. 그래서 오답과 같은 `VerifyMismatchError`가 난다. 비밀번호를 모르면 바꾼 salt나 설정에 맞는 해시를 새로 만들 수 없다.

문자열 형식이 망가진 경우에는 다른 예외가 난다. 세 예외의 관계는 다음과 같다.

| 예외 | 부모 클래스 | 이 실습에서 난 경우 |
| --- | --- | --- |
| `VerifyMismatchError` | `VerificationError` | 오답, salt·해시·설정 변경 |
| `VerificationError` | `Argon2Error` | 잘린 문자열 (`Decoding failed`) |
| `InvalidHashError` | `ValueError` | 빈 문자열 |
{: .compare}

`VerifyMismatchError`만 잡으면 손상된 저장값에서 나는 나머지 두 예외가 그대로 올라가 서버 오류가 된다. 로그인 코드는 불일치를 "비밀번호가 틀림"으로, 나머지 둘을 "저장값 이상"으로 나눠 처리한다. 사용자에게는 둘 다 같은 로그인 실패 응답을 주고, 저장값 이상만 따로 기록한다.

실습을 여러 번 돌리는 중에 salt의 **마지막** 글자를 바꾼 경우가 한 번은 `VerificationError (Decoding failed)`로 끝났다. 16바이트를 담은 22자 base64의 마지막 글자는 6비트 중 2비트만 값에 쓰인다. 바꾼 글자에 따라 디코더가 형식 오류로 거부한다. 예제는 결과가 매번 같도록 첫 글자를 바꾼다.

{: .warning }
`verify()`는 저장 문자열에 적힌 `m`, `t`, `p`를 그대로 믿고 계산한다. `argon2-cffi`의 API 문서도 호출자가 해시 문자열을 완전히 통제한다고 가정한다고 적고 있다. 다른 시스템에서 해시 문자열을 들여올 때는 설정 값이 정해 둔 범위 안인지 먼저 확인한다. 메모리 값을 크게 적은 문자열 하나가 검증 서버의 메모리를 그만큼 쓰게 만들 수 있기 때문이다.

## 검증에 성공한 순간 새 해시를 만든다

`current.verify()`는 저장 문자열에 기록된 설정과 salt를 사용한다. `PasswordHasher`의 현재 설정을 `t=3`으로 바꿔도 이전 설정 `t=2`로 만든 해시를 검증할 수 있는 이유다. `check_needs_rehash()`는 저장 문자열의 설정이 현재 설정과 다른지 확인한다.

예제는 `sqlite3` 메모리 DB에 사용자 한 명을 이전 설정으로 저장하고 로그인 함수를 부른다. 새 해시를 저장하는 쿼리는 사용자 ID와 **검증에 쓴 이전 해시**를 모두 조건에 넣는다.

```python
def login(user_id, password, between=None):
    row = db.execute("SELECT pw_hash FROM users WHERE id = ?", (user_id,)).fetchone()
    stored_hash = row[0]
    try:
        current.verify(stored_hash, password)
    except VerifyMismatchError:
        return "실패"
    if not current.check_needs_rehash(stored_hash):
        return "성공, 갱신 필요 없음"
    replacement = current.hash(password)
    if between:
        between()  # 검증과 저장 사이에 다른 요청이 끼어드는 상황을 흉내 낸다
    cursor = db.execute(
        "UPDATE users SET pw_hash = ? WHERE id = ? AND pw_hash = ?",
        (replacement, user_id, stored_hash),
    )
    return f"성공, 갱신 시도 -> 바뀐 행 {cursor.rowcount}개"
```

```text
저장된 설정: m=19456,t=2,p=1
오답 로그인: 실패
저장된 설정: m=19456,t=2,p=1
첫 정답 로그인: 성공, 갱신 시도 -> 바뀐 행 1개
저장된 설정: m=19456,t=3,p=1
다음 정답 로그인: 성공, 갱신 필요 없음
검증 뒤 다른 요청이 비밀번호를 바꿈: 성공, 갱신 시도 -> 바뀐 행 0개
새 비밀번호가 남아 있는가: 성공, 갱신 필요 없음
```

오답은 저장값을 건드리지 않는다. 첫 정답 로그인에서 설정이 `t=3`으로 바뀌고, 다음 로그인부터는 다시 쓰지 않는다.

마지막 두 줄이 조건부 갱신을 쓰는 이유다. 이전 비밀번호로 검증을 마친 직후 다른 탭에서 비밀번호를 바꿨다고 하자. 조건에 이전 해시가 들어 있으므로 `UPDATE`는 맞는 행을 찾지 못하고 0행을 바꾼다. 새 비밀번호는 그대로 남는다. `WHERE id = ?`만 썼다면 방금 바꾼 비밀번호를 이전 비밀번호의 해시로 덮어썼을 것이다.

1. **로그인 요청** 사용자가 입력한 비밀번호와 DB에 저장한 해시 문자열을 준비한다
2. **`current.verify(stored_hash, password)`** 저장 문자열에 기록된 설정과 salt로 검증한다
   - 불일치: `VerifyMismatchError`, 로그인 실패
   - 손상: `VerificationError`나 `InvalidHashError`, 저장값 이상으로 기록하고 로그인 실패
   - 일치: 다음 단계로
3. **`check_needs_rehash(stored_hash)`** 저장 문자열의 설정이 현재 설정과 다른지 본다
   - 설정이 같음: 로그인 성공, 다시 쓸 값이 없다
   - 설정이 다름: 방금 검증한 비밀번호로 새 해시를 만든다
4. **조건부 저장** `WHERE id = ? AND pw_hash = 이전 해시`로 갱신한다
   - 1행: 새 설정의 해시로 바뀌었다
   - 0행: 그 사이 비밀번호가 바뀐 것이므로 덮어쓰지 않는다
{: .logic-flow data-title="로그인 때 검증하고 해시를 갱신하는 흐름"}

갱신은 로그인하는 사용자에게만 일어난다. OWASP 치트시트도 작업 비용을 올릴 때 사용자가 다음에 인증하는 시점에 다시 해시하는 방식을 설명한다. 오래 로그인하지 않은 계정의 해시는 이전 설정으로 남는다.

## 서버마다 설정이 다르면 해시가 오간다

배포 중에 서버 A는 `t=2`, 서버 B는 `t=3`인 상태로 같은 DB를 쓴다고 하자. 같은 사용자의 로그인이 두 서버로 번갈아 간다.

```text
로그인 1 -> 서버 B: 다시 해시, 저장 설정 m=19456,t=3,p=1
로그인 2 -> 서버 A: 다시 해시, 저장 설정 m=19456,t=2,p=1
로그인 3 -> 서버 B: 다시 해시, 저장 설정 m=19456,t=3,p=1
로그인 4 -> 서버 A: 다시 해시, 저장 설정 m=19456,t=2,p=1
```

`check_needs_rehash()`는 현재 설정과 다른지만 본다. 더 약한지 강한지는 따지지 않는다. 그래서 두 서버가 서로의 결과를 계속 되돌리고, 로그인마다 해시를 한 번 더 계산해 DB에 쓴다. 설정 값은 모든 서버가 같은 곳에서 읽게 하고, 바꿀 때는 한 번에 바꾼다.

## 없는 사용자에게도 같은 시간을 쓴다

로그인 함수가 사용자가 없을 때 바로 실패를 돌려주면 응답 시간이 달라진다. 예제는 각 경우를 15번 재서 중앙값을 낸다.

```text
확인 없이 바로 반환: 없는 사용자 0.000 ms, 있는 사용자 25.131 ms
더미 해시로도 검증: 없는 사용자 23.787 ms, 있는 사용자 26.694 ms
```

첫 줄은 25 ms 정도 차이가 난다. 응답 문구를 똑같이 맞춰도 시간으로 가입 여부가 드러날 수 있다. 두 번째 줄은 없는 사용자일 때 미리 만들어 둔 더미 해시로 `verify()`를 한 번 돌린 결과다. 두 값이 같은 범위로 모인다. 더미 해시는 현재 설정으로 만들어야 실제 계정과 계산량이 같다.

이 측정은 한 기계 안에서 함수 호출 시간만 잰 것이다. 실제 서비스에서는 DB 조회, 계정 잠금, 비밀번호 재설정 같은 다른 경로에서도 차이가 생길 수 있다.

## m, t, p를 고른다

| 값 | 뜻 |
| --- | --- |
| `m` | 해시 한 번에 사용할 메모리. 단위는 KiB다 |
| `t` | 메모리를 처리하는 반복 횟수 |
| `p` | 내부 계산을 나누는 병렬도 |
{: .compare}

기준이 되는 설정은 두 문서에 있다. OWASP Password Storage Cheat Sheet는 최소 설정으로 `m=47104(46 MiB), t=1`, `m=19456(19 MiB), t=2`, `m=12288(12 MiB), t=3`, `m=9216(9 MiB), t=4`, `m=7168(7 MiB), t=5`를 들고, 모두 `p=1`이다. RFC 9106은 첫 번째 권장으로 `t=1, p=4, m=2 GiB`, 메모리가 그보다 적을 때 쓰는 두 번째 권장으로 `t=3, p=4, m=64 MiB`를 든다.

이 설정들을 이 글의 실행 기계에서 재 봤다. 시간은 해시 1회의 중앙값이다. 메모리는 해시 직전 RSS와 해시 중 최대 RSS의 차이다.

| 설정 | 해시 1회 중앙값 | 해시 중 늘어난 RSS |
| --- | --- | --- |
| OWASP `m=19MiB t=2 p=1` | 23.9 ms | 19.0 MiB |
| OWASP `m=46MiB t=1 p=1` | 63.5 ms | 46.0 MiB |
| OWASP `m=7MiB t=5 p=1` | 23.0 ms | 7.0 MiB |
| RFC 9106 둘째 `m=64MiB t=3 p=4` | 80.8 ms | 64.3 MiB |
| RFC 9106 첫째 `m=2GiB t=1 p=4` | 1196.2 ms | 2048.4 MiB |
{: .compare}

{: .note }
이 숫자는 x86_64 Linux, 4코어, Python 3.13.18, `argon2-cffi-bindings` 26.2.0에서 잰 이 기계의 값이다. 다른 서버에서는 달라지며, 어느 서버에나 맞는 권장값이 아니다. 같은 기계에서도 실행마다 몇 ms씩 흔들렸다.

메모리는 `m`에 적은 만큼 거의 그대로 늘었다. 시간은 19 MiB × 2회와 7 MiB × 5회가 비슷했고, 46 MiB × 1회는 그보다 두 배 넘게 걸렸다. 이 기계에서는 반복 횟수보다 메모리 크기가 시간에 더 크게 작용했다. 2 GiB 설정은 한 번에 1초 넘게 걸렸고, 로그인 하나가 2 GiB를 잡았다.

실제 부담은 동시에 몰린 로그인에서 드러난다. 같은 19 MiB 설정으로 해시 32건을 스레드 수를 바꿔 처리했다.

```text
CPU 코어 4개
스레드  1개: 초당 37건, 해시 중 늘어난 RSS 최대 19.4 MiB
스레드  4개: 초당 110건, 해시 중 늘어난 RSS 최대 76.4 MiB
스레드 16개: 초당 87건, 해시 중 늘어난 RSS 최대 275.5 MiB
```

스레드를 코어 수만큼 늘리자 처리량이 약 3배가 됐다. 코어 수를 넘겨 16개로 늘리자 처리량은 오히려 줄고, 메모리는 동시 실행 수만큼 커졌다. 로그인 요청이 몰리면 메모리는 `m × 동시 해시 수`만큼 필요하다. 설정을 고를 때는 해시 1회 시간과 함께 동시에 허용할 해시 수와 그때의 메모리를 정한다. 해시 작업을 코어 수 근처의 작업자로 제한하면 메모리 상한도 정해진다.

## 흔한 실수

| 실수 | 결과 | 대신 할 일 |
| --- | --- | --- |
| `hash(입력) == 저장값`으로 비교한다 | 같은 비밀번호도 `False` | `verify(저장값, 입력)`을 쓴다 |
| 해시 부분만 DB에 저장한다 | salt와 설정이 없어 다시 계산할 수 없다 | `$argon2id$`로 시작하는 전체 문자열을 저장한다 |
| `VerifyMismatchError`만 잡는다 | 잘린 문자열은 `VerificationError`, 빈 문자열은 `InvalidHashError` | 세 예외를 모두 처리하고 저장값 이상은 따로 기록한다 |
| `WHERE id = ?`만으로 갱신한다 | 검증 사이에 바뀐 새 비밀번호를 덮어쓴다 | 이전 해시를 조건에 넣고 바뀐 행 수를 본다 |
| 서버마다 설정이 다르다 | 로그인마다 `t=2`와 `t=3`을 오간다 | 모든 서버가 한 설정을 공유한다 |
| 없는 사용자에게 바로 실패를 돌려준다 | 0 ms와 25 ms로 갈린다 | 더미 해시로도 `verify()`를 돌린다 |
| 들여온 해시 문자열의 `m`을 그대로 믿는다 | `verify()`는 문자열에 적힌 설정만큼 메모리를 쓴다 | 허용 범위를 벗어난 설정은 검증 전에 거부한다 |
| 동시 해시 수를 제한하지 않는다 | 16스레드에서 275 MiB, 처리량은 감소 | 작업자 수를 코어 수 근처로 묶는다 |
{: .compare}

## 정리

- 저장 문자열에는 알고리즘, 버전, `m`·`t`·`p`, 16바이트 salt, 32바이트 해시가 모두 들어 있다. 이 전체를 저장하고 `verify()`에 넘긴다.
- 같은 비밀번호도 `hash()`할 때마다 salt가 달라진다. 비교는 `verify()`로만 한다.
- 오답과 salt·설정 변조는 `VerifyMismatchError`, 손상된 문자열은 `VerificationError`나 `InvalidHashError`로 끝난다. 셋 다 처리한다.
- 설정을 올렸다면 로그인에 성공했을 때 다시 해시하고, 이전 해시를 조건에 넣어 저장한다.
- 설정은 실제 서버에서 해시 시간과 `m × 동시 해시 수`의 메모리를 재서 고른다. 이 글의 숫자는 한 기계의 측정값이다.
{: .summary}

외부 로그인 제공자가 사용자를 인증하는 경우에는 앱이 받는 ID 토큰을 검증한다. [OpenID Connect의 ID 토큰 확인하기]({{ '/pki/openid-connect/' | relative_url }})

## 참고

- [RFC 9106: Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications, 4절 Parameter Choice](https://www.rfc-editor.org/rfc/rfc9106.html#section-4)
- [RFC 9106 7.4절: Recommendations](https://www.rfc-editor.org/rfc/rfc9106.html#section-7.4)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html#argon2.PasswordHasher)
