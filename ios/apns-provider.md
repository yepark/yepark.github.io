---
title: "APNs 서버 쪽 구현: ES256 공급자 토큰과 응답 코드 처리"
description: "APNs 토큰 인증의 ES256 JWT를 직접 만들고 로컬 모의 서버로 서명 형식, 1시간 만료, 20분 갱신 규칙, 400·403·410·413·429 응답을 재현합니다. 응답마다 재시도할지, 기기 토큰을 지울지 정하는 기준도 Apple 문서와 맞춰 정리합니다."
parent: iOS
study_group: storage-network
nav_order: 23
permalink: /ios/apns-provider/
date: 2026-12-25
first_written: 2026-12-25
last_modified_at: 2026-12-25
last_modified_date: 2026-12-25
seo:
  type: BlogPosting
tags: [iOS, APNs, Push-Notification, JWT, ES256, Server]
---

# APNs 서버 쪽 구현: ES256 공급자 토큰과 응답 코드 처리
{: .no_toc }

{% include article-toc.md %}

앱에서 원격 알림을 받으려면 서버가 Apple Push Notification service(APNs)에 요청을 보내야 한다. 이 블로그의 [MDM 글]({{ '/ios/mdm/enrollment/' | relative_url }})은 MDM 푸시 인증서로 기기를 깨우는 경우만 다뤘다. 일반 앱 알림을 보내는 서버는 인증서 대신 **토큰 기반 인증**을 많이 쓴다. 이 글은 그 서버 쪽만 본다.

토큰을 만드는 코드는 몇 줄이지만, 실패는 대부분 그 몇 줄에서 난다. 서명 바이트 형식, 토큰을 언제 다시 만들지, 응답을 받고 무엇을 할지가 그렇다. 그래서 Apple 문서의 규칙을 흉내 내는 로컬 모의 서버를 만들고, 일부러 틀린 요청을 보내 어떤 응답이 오는지 확인했다.

## 실습 환경과 범위

[apns-provider 전체 소스 다운로드](/assets/examples/ios/apns-provider.zip)를 풀면 파일 넷이 있다.

| 파일 | 하는 일 |
| --- | --- |
| `provider_token.py` | ES256 JWT를 만들고, 토큰을 재사용하는 `TokenCache`와 응답별 다음 행동을 고르는 `decide`를 담는다 |
| `mock_apns.py` | 문서에 적힌 검사 일부만 하는 로컬 서버. 실제 APNs가 아니다 |
| `run_demo.py` | 모의 서버를 띄우고 요청 11개를 보내 결과를 출력한다 |
| `check_pyjwt.py` | 직접 만든 토큰을 PyJWT로 검증해 서명 형식을 교차 확인한다 |

2026년 12월 25일 Linux에서 Python 3.13.18, cryptography 50.0.1, PyJWT 2.15.0으로 실행했다. 키는 실행할 때마다 새로 만든 P-256 키라서, 개발자 계정에서 받은 `.p8` 키와 Key ID, Team ID는 쓰지 않았다.

실행하지 않은 것도 분명히 해 둔다.

- **실제 Apple 서버로는 보내지 않았다.** 실제 기기 토큰과 키가 없고, 결과는 모의 서버가 문서 규칙대로 만든 응답이다.
- **모의 서버는 HTTP/1.1이다.** 실제 APNs는 HTTP/2와 TLS 1.2 이상을 요구하므로 스트림 수, HPACK, `GOAWAY`는 이 실습에서 확인하지 않았다.

```bash
cd apns-provider
python3 run_demo.py
python3 check_pyjwt.py
```

## 토큰은 헤더 둘, 클레임 둘

Apple 문서가 정한 토큰의 키는 넷뿐이다. 헤더에 `alg`와 `kid`, 클레임에 `iss`와 `iat`가 들어간다.

| 위치 | 키 | 값 |
| --- | --- | --- |
| 헤더 | `alg` | `ES256`. APNs는 이 알고리즘만 받는다 |
| 헤더 | `kid` | 개발자 계정에서 받은 10자리 Key ID |
| 클레임 | `iss` | 10자리 Team ID |
| 클레임 | `iat` | 발급 시각. UTC 기준 Epoch 초 |

요청에는 `authorization: bearer <토큰>` 형태로 붙인다. `exp` 클레임은 넣지 않는다. 만료는 APNs가 `iat`를 보고 판단하고, 1시간이 넘은 토큰에는 `ExpiredProviderToken`(403)을 돌려준다.

## ECDSA 서명은 DER이 아니라 64바이트다

`provider_token.py`의 `make_token`은 라이브러리 없이 토큰을 만든다. 핵심은 서명 부분이다.

```python
der = private_key.sign(signing_input.encode(), ec.ECDSA(hashes.SHA256()))
r, s = decode_dss_signature(der)
sig = r.to_bytes(32, "big") + s.to_bytes(32, "big")
```

cryptography의 `sign()`은 ASN.1 DER로 감싼 서명을 돌려준다. JWS 규격(RFC 7518 3.4절)은 ES256 서명을 r과 s를 각각 32바이트로 붙인 64바이트로 정한다. DER을 그대로 Base64URL로 붙이면 토큰 모양은 멀쩡해 보이지만 검증에 실패한다.

`check_pyjwt.py`로 두 형식을 PyJWT 2.15.0에 넣어 봤다.

```text
raw=True 서명 64바이트: PyJWT 검증 통과 {'iss': 'DEF123GHIJ', 'iat': 1766540000}
raw=False 서명 71바이트: PyJWT 검증 실패(InvalidSignatureError)
헤더: {'alg': 'ES256', 'kid': 'ABC123DEFG'}
```

DER 서명 길이는 r과 s의 앞자리 값에 따라 70~72바이트로 달라진다. 이번 실행에서는 71바이트였다. 모의 서버도 64바이트가 아니면 `InvalidProviderToken`(403)으로 거절한다. Apple 문서의 403 설명은 "토큰이 유효하지 않거나 서명을 검증할 수 없다"는 한 줄이라, 서명 형식이 원인이라는 걸 응답만으로는 알 수 없다. PyJWT 같은 JWT 라이브러리를 쓰면 이 변환을 대신해 준다. 직접 만든다면 64바이트인지 먼저 확인한다.

## 토큰은 20분과 60분 사이에 한 번 바꾼다

Apple 문서의 갱신 규칙은 두 방향이다.

- 60분이 지나기 전에 새로 만든다. `iat`가 1시간을 넘으면 `ExpiredProviderToken`(403)이다.
- 같은 연결에서는 20분보다 자주 바꾸지 않는다. 어기면 `TooManyProviderTokenUpdates`(429)다.

`run_demo.py`가 모의 서버에 보낸 요청과 응답이다. 화살표 뒤는 `decide` 함수가 고른 다음 행동이다. 시각은 시험용 헤더로 흉내 냈다.

```text
1 정상 요청                            200 -                            -> done
2 DER 서명을 그대로 넣음                   403 InvalidProviderToken         -> fix-then-retry
3 iat가 1시간 넘게 지난 토큰                403 ExpiredProviderToken         -> new-provider-token
4 같은 연결에서 5분 만에 새 토큰               429 TooManyProviderTokenUpdates  -> keep-current-token
5 새 연결에서는 같은 새 토큰                  200 -                            -> done
6 첫 연결에서 25분 뒤 새 토큰                200 -                            -> done
7 같은 iat로 토큰을 다시 서명                429 TooManyProviderTokenUpdates  -> keep-current-token
```

4번과 5번은 같은 토큰을 연결만 바꿔 보낸 것이다. 20분 규칙은 연결 단위라서, 처음 쓰는 연결에서는 통과한다. 6번은 첫 연결에서 25분이 지나 새 토큰으로 바꿨으므로 통과한다.

7번은 실습을 만들다가 처음 실패한 경우다. `iat`를 바꾸지 않고 `make_token`을 다시 불렀을 뿐인데 429가 났다. ECDSA 서명에는 매번 새 난수가 들어가서, 같은 헤더와 클레임이라도 토큰 문자열이 달라진다. 모의 서버는 토큰 문자열이 바뀌면 새 토큰으로 본다. 실제 APNs가 무엇을 기준으로 "새 토큰"을 판단하는지는 문서에 없다. 그래도 요청마다 토큰을 새로 서명하는 코드는 규칙을 어길 위험이 있으니, 만든 문자열을 그대로 재사용하는 편이 안전하다.

그래서 `TokenCache`는 토큰 문자열을 기억했다가 50분이 지나면 새로 만든다.

```text
TokenCache   0분: 지금까지 만든 토큰 1개
TokenCache  10분: 지금까지 만든 토큰 1개
TokenCache  49분: 지금까지 만든 토큰 1개
TokenCache  50분: 지금까지 만든 토큰 2개
TokenCache  99분: 지금까지 만든 토큰 2개
TokenCache 100분: 지금까지 만든 토큰 3개
```

서버를 여러 대 띄우면 서버마다 토큰을 따로 만든다. Apple 문서는 같은 토큰을 여러 서버에서 써도 된다고 하지만, 20분 규칙은 연결마다 적용되므로 서버별 캐시로도 규칙을 지킬 수 있다.

## 요청 헤더에서 자주 틀리는 것

본문은 JSON이고 압축하지 않는다. 최대 4KB(4096바이트)이고, VoIP 알림만 5KB(5120바이트)다. 경로는 `/3/device/<기기 토큰>`이다. 헤더는 Apple 문서 "Sending notification requests to APNs" 기준으로 정리했다.

| 헤더 | 필수 여부 | 놓치기 쉬운 점 |
| --- | --- | --- |
| `apns-topic` | 필수 | 보통 번들 ID. `voip`, `liveactivity` 같은 푸시 유형은 번들 ID 뒤에 정해진 접미사를 붙인다 |
| `apns-push-type` | watchOS 6 이상 필수, iOS 권장 | 본문 내용과 맞아야 한다. `background`는 우선순위 `5`만 쓴다 |
| `apns-priority` | 선택(기본 `10`) | `10` 즉시, `5` 기기 전력 고려, `1` 기기를 깨우지 않음 |
| `apns-expiration` | 선택 | `0`이면 한 번만 시도하고 저장하지 않는다. 생략하면 APNs 저장 정책을 따른다 |
| `apns-id` | 선택 | 소문자 UUID. 넣지 않으면 APNs가 만들어 응답에 돌려준다. 로그에 남겨 두면 추적이 쉽다 |
| `apns-collapse-id` | 선택 | 같은 값의 알림을 하나로 합친다. 64바이트를 넘으면 `BadCollapseId` |

## 응답마다 다음 행동이 다르다

나머지 요청 네 개의 결과다.

```text
8 apns-topic이 다름                   400 BadTopic                     -> fix-then-retry
9 앱을 지운 기기 토큰                      410 Unregistered                 -> drop-token timestamp=1766534400000
10 잘린 기기 토큰                        400 BadDeviceToken               -> give-up
11 본문 4122바이트                      413 PayloadTooLarge              -> give-up
```

`decide`는 Apple 문서 "Handling notification responses from APNs"의 재시도 안내를 그대로 옮겼다.

| 응답 | 할 일 |
| --- | --- |
| 200 | 끝. 본문은 비어 있다 |
| 410 (`Unregistered`, `ExpiredToken`) | 그 기기 토큰을 저장소에서 지운다. 앱이 같은 토큰을 다시 등록하기 전에는 보내지 않는다 |
| 403 `ExpiredProviderToken` | 공급자 토큰을 새로 만들어 다시 보낸다 |
| 429 `TooManyProviderTokenUpdates` | 토큰을 바꾸지 말고 쓰던 토큰을 계속 쓴다 |
| 429 `TooManyRequests` | 같은 기기 토큰에 너무 자주 보냈다. 늦춰서 다시 보낸다 |
| `BadDeviceToken`, `DeviceTokenNotForTopic`, `Forbidden`, `PayloadTooLarge` | 다시 보내지 않는다 |
| 5XX | 15분 뒤부터 백오프로 다시 보낸다 |
| 그 밖의 4XX | `reason`이 가리키는 값을 고친 뒤 다시 보낸다 |

410 응답의 `timestamp`는 APNs가 그 토큰이 더 이상 유효하지 않다고 확인한 시각(밀리초)이다. 이 값은 410일 때만 온다. 기기 토큰을 지울 때, 그 시각 뒤에 앱이 같은 토큰을 다시 등록했다면 지우지 않는 식으로 비교하는 데 쓸 수 있다.

`BadDeviceToken`은 토큰 문자열이 틀린 경우 말고도, 개발용 토큰을 운영 서버(`api.push.apple.com`)로 보낼 때도 난다. Apple 문서는 "토큰이 환경과 맞는지 확인하라"고 적는다. 개발 서버는 `api.sandbox.push.apple.com`, 운영 서버는 `api.push.apple.com`이다.

Apple 문서는 4XX 오류가 쌓이면 APNs가 연결을 끊는다고 적는다. `BadDeviceToken`처럼 일부 오류는 더 빨리 끊는다. 410은 오류로 치지 않는다. 지워야 할 기기 토큰을 계속 보내지 않는 것이 연결을 오래 유지하는 방법이기도 하다.

## 정리

- ES256 서명은 DER이 아니라 r‖s 64바이트다. 직접 만든다면 길이부터 확인한다.
- 토큰 문자열을 캐시해 20분과 60분 사이에 한 번 바꾼다. 요청마다 새로 서명하지 않는다.
- 410은 기기 토큰을 지우라는 신호이고, `BadDeviceToken`·`PayloadTooLarge` 같은 응답은 다시 보내도 같은 결과다.

## 참고

- [Apple: Establishing a token-based connection to APNs](https://developer.apple.com/documentation/usernotifications/establishing-a-token-based-connection-to-apns)
- [Apple: Sending notification requests to APNs](https://developer.apple.com/documentation/usernotifications/sending-notification-requests-to-apns)
- [Apple: Handling notification responses from APNs](https://developer.apple.com/documentation/usernotifications/handling-notification-responses-from-apns)
- [RFC 7518: JSON Web Algorithms, 3.4절 ECDSA](https://www.rfc-editor.org/rfc/rfc7518#section-3.4)
