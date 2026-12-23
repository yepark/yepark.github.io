---
title: "FIDO UAF 1.x와 U2F: 메시지와 검증을 바이트 단위로 따라가기"
description: "FIDO UAF 1.2의 구성 요소와 등록·인증·거래 확인·해제 메시지, AppID·FacetID, 정책, KRD·어서션 TLV, 증명과 메타데이터, U2F의 키 핸들과 카운터를 Python 예제로 만들고 실패 지점을 확인합니다."
parent: "보안"
study_group: login
nav_order: 14.6
permalink: /pki/fido-uaf/
date: 2026-12-17
first_written: 2026-12-17
last_modified_at: 2026-12-17
last_modified_date: 2026-12-17
seo:
  type: BlogPosting
tags: [PKI, FIDO, UAF, U2F, 인증, 생체인증]
---

# FIDO UAF 1.x와 U2F: 메시지와 검증을 바이트 단위로 따라가기
{: .no_toc }

<!-- NotebookLM 듣기 링크: yep 요청으로 유지한다. 지우지 않는다. -->
<p class="article-listen"><a href="https://notebook.google.com/notebook/08b9881f-9336-4a67-a42a-ed8b53500d99/artifact/4fa6379b-0c27-4cbb-a7ac-8b454d4e9340" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 29분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

비밀번호 로그인은 서버가 비밀을 저장하고, 사용자가 그 비밀을 네트워크로 보낸다. FIDO는 이 구조를 바꾼다. 비밀(개인 키)은 사용자 기기 안의 **인증기**에만 있고, 서버는 공개 키만 갖는다. 로그인할 때마다 서버가 보낸 챌린지에 인증기가 서명하고, 서버는 공개 키로 확인한다.

FIDO 얼라이언스가 처음 내놓은 규격은 두 갈래였다. 하나는 비밀번호를 없애는 **UAF**(Universal Authentication Framework), 다른 하나는 비밀번호 뒤에 보안 키 터치를 더하는 **U2F**(Universal 2nd Factor)다. 지금 웹에서 쓰는 패스키는 그 뒤에 나온 FIDO2 계열이지만, UAF도 별도 규격으로 1.2판까지 이어졌다. 앱이 기기의 생체 인증을 서버 로그인으로 연결하는 구조를 이해하기에 UAF가 가장 잘 드러난다. 이 글은 UAF 1.2와 U2F 1.2의 메시지를 Python으로 직접 만들고, 서버가 어떤 순서로 무엇을 확인하는지, 무엇이 어긋나면 어디서 거부되는지를 본다.

FIDO2의 CTAP 명령과 하드웨어 인증기, IoT 기기 온보딩(FDO)은 [FIDO2·CTAP과 임베디드 인증기](/pki/fido2-embedded/)에서, 웹의 WebAuthn 등록·로그인 절차는 [패스키](/pki/passkey/)에서 다룬다.

## FIDO 규격의 흐름

규격 다운로드 페이지와 발표 자료에서 확인한 날짜만 옮겼다.

```mermaid
flowchart LR
    A["2014-12<br/>FIDO 1.0 최종<br/>UAF·U2F"] --> B["2017-04<br/>U2F 1.2"]
    B --> C["2019-01·03<br/>CTAP 2.0<br/>WebAuthn L1"]
    C --> D["2020-10<br/>UAF 1.2"]
    D --> E["2021-04<br/>FDO 발표"]
    E --> F["2022-05<br/>패스키 확대 발표"]
    F --> G["2026-02<br/>CTAP 2.3"]
    G --> H["2026-04<br/>FDO 2.0"]
```

- **2014년 12월 9일** FIDO 1.0 규격(UAF와 U2F)이 최종본으로 공개됐다.
- **2017년 4월 11일** U2F 1.2가 Proposed Standard(제안 표준)로 나왔다. 다운로드 페이지에서 U2F 1.2 문서는 웹 아카이브 사본으로 연결된다.
- **2019년** 1월 30일 CTAP 2.0 제안 표준, 3월 4일 W3C WebAuthn Level 1 권고안이 나왔다. W3C 발표문은 FIDO2를 WebAuthn과 CTAP의 조합이라고 설명한다.
- **2020년 10월 20일** UAF 1.2가 제안 표준이 됐다. 다운로드 페이지 기준 UAF의 최신판이다.
- **2021년 4월 20일** 사물인터넷 기기 온보딩 규격 FDO가 제안 표준으로 발표됐다.
- **2022년 5월 5일** Apple, Google, Microsoft가 기기 사이를 옮겨 다니는 FIDO 자격 증명인 패스키 지원 확대를 함께 발표했다.
- **2026년** CTAP 2.3이 2월 26일, FDO 2.0이 4월 2일 제안 표준이 됐다.

여기서 제안 표준은 FIDO 얼라이언스 회원이 검토해 승인한 안정판을 뜻한다. 날짜는 문서 파일 이름과 발표문의 날짜다.

## UAF의 구성 요소

UAF 1.2 아키텍처 개요 문서는 다섯 구성 요소와 메타데이터로 시스템을 나눈다.

```mermaid
flowchart LR
    subgraph D["사용자 기기"]
        AU["인증기<br/>지문·PIN·키 보관"]
        ASM["ASM<br/>인증기 전용 모듈"]
        CL["FIDO UAF 클라이언트"]
        APP["앱 또는 브라우저"]
        AU --- ASM --- CL --- APP
    end
    subgraph S["서비스 쪽"]
        RP["RP 웹 서버"]
        FS["FIDO UAF 서버"]
        MD[("메타데이터<br/>증명 루트 인증서")]
        RP --- FS --- MD
    end
    APP <-->|"UAF 메시지(JSON)"| RP
```

- **인증기** 사용자 확인(지문, PIN 등)을 하고, 서비스별 키 쌍을 만들어 보관하며, 챌린지에 서명한다. 자신의 종류와 출처를 증명(attestation)할 수 있다.
- **ASM** Authenticator-Specific Module. 제조사마다 다른 인증기를 같은 방식으로 부를 수 있게 하는 플러그인 계층이다.
- **FIDO UAF 클라이언트** 기기에서 UAF 프로토콜의 클라이언트 쪽을 맡는다. 호출한 앱이 누구인지(FacetID) 확인하는 것도 여기서 한다.
- **RP 웹 서버** 서비스(Relying Party)의 서버. UAF 메시지를 클라이언트와 FIDO 서버 사이에서 나른다.
- **FIDO UAF 서버** 증명을 메타데이터로 검증하고, 인증기와 계정을 연결하며, 인증 응답을 판정한다. RP가 직접 운영할 수도, 외부 업체에 맡길 수도 있다.
{: .card-grid}

메타데이터는 인증기 모델별 정보와 증명 루트 인증서를 담은 문서다. 서버는 이 루트로 "이 키가 정말 그 모델의 인증기 안에서 만들어졌는가"를 확인한다.

## 네 가지 동작

UAF 메시지의 헤더(`OperationHeader`)는 `upv`(프로토콜 버전), `op`, `appID`, `serverData`, `exts`를 갖는다. `op` 값은 세 가지뿐이다.

| 동작 | `op` 값 | 하는 일 |
| --- | --- | --- |
| 등록 | `Reg` | 인증기의 증명을 확인하고, 새 키를 사용자 계정에 묶는다 |
| 인증 | `Auth` | 사용자가 기기에서 본인 확인을 하고 챌린지에 서명한다 |
| 거래 확인 | `Auth` (거래 내용 포함) | 인증기가 거래 내용을 보여 주고, 사용자가 확인한 그 내용에 서명한다 |
| 등록 해제 | `Dereg` | 계정 해지나 기기 분실 때 인증기의 키를 지우게 한다 |
{: .compare}

거래 확인은 별도의 `op`가 없다. 인증 요청에 `transaction`을 넣으면 된다. 규격은 `text/plain`이면 내용이 최대 200자의 UTF-8 텍스트여야 하고, 상호 운용을 위해 `text/plain`이나 `image/png`를 지원하라고 권한다. 이 기능의 목적은 "보이는 것에 서명한다(What You See Is What You Sign)"이다. 화면에 "홍길동에게 10만 원"이라고 보여 준 뒤 서명한 값이 그 내용의 해시여야, 악성 앱이 뒤에서 금액을 바꿔도 서버가 알아챈다.

## AppID와 FacetID: 피싱을 막는 이름표

UAF에서 피싱 방지는 두 이름의 대조로 이루어진다.

- **AppID** 서버가 메시지에 넣는 URL. 이 자격 증명을 쓸 수 있는 범위를 정한다.
- **FacetID** 실제로 호출한 쪽의 이름. 웹은 출처(`https://login.example.com`), iOS 앱은 `ios:bundle-id:` 뒤에 번들 ID, 안드로이드 앱은 `android:apk-key-hash-sha256:` 뒤에 서명 인증서의 SHA-256 해시(Base64, 패딩 없음)를 붙인다. 예전 형식 `android:apk-key-hash:`는 SHA-1이다.

AppID가 HTTPS URL이고 호출자가 같은 호스트의 웹이 아니면, 클라이언트는 AppID 주소에서 **신뢰 패싯 목록(Trusted Facet List)**을 받아 FacetID가 들어 있는지 본다. 목록의 형태는 다음과 같다.

```json
{
  "trustedFacets": [{
    "version": { "major": 1, "minor": 2 },
    "ids": [
      "https://login.example.com",
      "ios:bundle-id:com.example.bank",
      "android:apk-key-hash-sha256:REPLACE_WITH_REAL_HASH"
    ]
  }]
}
```

1. **AppID가 비었나?**
   - 예: 호출자의 FacetID를 AppID로 쓴다
   - 아니오: 다음 단계로
2. **호출자가 AppID와 같은 호스트의 HTTPS 웹인가?**
   - 예: 목록을 받지 않고 허용한다
   - 아니오: 다음 단계로
3. **목록 받기** 쿠키·인증 정보 없이 HTTPS로 요청한다. 응답 형식은 `application/fido.trusted-apps+json`, 리디렉션은 `FIDO-AppID-Redirect-Authorized: true` 헤더가 있을 때만 따른다
4. **목록을 받고 해석했나?**
   - 아니오: 동작을 중단한다
   - 예: 웹 출처는 같은 eTLD+1(등록 가능한 도메인)인 것만 남긴다
5. **FacetID가 `ids`에 있나?**
   - 예: 허용
   - 아니오: 거부
{: .logic-flow data-title="클라이언트의 AppID·FacetID 판정"}

규격은 와일드카드를 지원하지 않는다고 못박는다. 또 웹 출처를 신뢰하면 그 하위 도메인까지 사실상 신뢰하게 된다고 경고한다. 브라우저가 하위 도메인끼리 완전히 격리하지 못하기 때문이다.

클라이언트는 AppID, 서버 챌린지, FacetID, 채널 바인딩을 묶은 `FinalChallengeParams`를 만들어 base64url로 인코딩하고(`fcParams`), 그 해시를 인증기에 넘긴다. 인증기는 이 해시(`FinalChallengeHash`)에 서명하므로, 서버는 `fcParams`를 풀어 FacetID를 다시 확인할 수 있다.

## 정책: 어떤 인증기를 받을 것인가

등록 요청에는 서버의 정책(`policy`)이 들어간다.

- `accepted` 2차원 배열이다. 바깥 목록은 "또는", 안쪽 묶음은 "그리고"다. `[[지문], [PIN, 보안 키]]`는 "지문 하나, 또는 PIN과 보안 키 둘 다"를 뜻한다.
- `disallowed` `accepted`와 관계없이 거부할 인증기 목록이다. 취약점이 알려진 모델을 막을 때 쓴다.
- 각 조건(`MatchCriteria`)은 `aaid`, `vendorID`, `keyIDs`, `userVerification`, `keyProtection`, `attachmentHint`, `tcDisplay`, `authenticationAlgorithms`, `attestationTypes` 등으로 인증기를 고른다.

**AAID**(Authenticator Attestation ID)는 인증기 모델을 가리키는 문자열로, 형식은 `V#M`이다. 앞뒤 모두 16진수 4자리이며 앞은 제조사, 뒤는 모델이다. 예제는 `FFFF#0001`이라는 가상의 값을 쓴다.

## 등록 메시지와 TLV 구조

인증기가 돌려주는 결과는 JSON이 아니라 **TLV**(Tag-Length-Value) 바이너리다. UAF 인증기 명령 규격 1.2는 태그 2바이트, 길이 2바이트를 두고, 따로 정하지 않은 값은 모두 little-endian으로 쓴다. 태그 0x1000 비트는 다른 TLV를 품은 복합 태그를 뜻한다.

```mermaid
sequenceDiagram
    participant S as UAF 서버
    participant C as 클라이언트
    participant A as 인증기
    S->>C: RegistrationRequest (op=Reg, appID, challenge, policy)
    C->>C: FacetID 확인, fcParams 만들기
    C->>A: Register(appID, FinalChallengeHash)
    A->>A: 사용자 확인, 새 키 쌍 생성
    A->>C: TAG_UAFV1_REG_ASSERTION (KRD + 증명 서명)
    C->>S: fcParams + assertion
    S->>S: 챌린지·FacetID·정책·증명 검증 후 공개 키 저장
```

등록 결과의 핵심은 **KRD**(Key Registration Data)다. 새 공개 키와 키 ID, 카운터, 챌린지 해시를 담고, 증명 키가 이 KRD 전체(태그와 길이까지)에 서명한다.

| 태그 | 값 | 내용 |
| --- | --- | --- |
| `TAG_UAFV1_REG_ASSERTION` | 0x3E01 | 등록 어서션 전체 |
| `TAG_UAFV1_KRD` | 0x3E03 | 서명 대상인 키 등록 데이터 |
| `TAG_AAID` | 0x2E0B | 인증기 모델 |
| `TAG_ASSERTION_INFO` | 0x2E0E | 인증기 버전 2, 모드 1, 서명 알고리즘 2, 공개 키 형식 2바이트 |
| `TAG_FINAL_CHALLENGE_HASH` | 0x2E0A | `fcParams`의 해시 |
| `TAG_KEYID` | 0x2E09 | 인증기가 정한 키 ID |
| `TAG_COUNTERS` | 0x2E0D | 서명 카운터 4, 등록 카운터 4바이트 |
| `TAG_PUB_KEY` | 0x2E0C | 새 공개 키 |
| `ATTESTATION_BASIC_FULL` | 0x3E07 | 증명 개인 키 서명 + 증명 인증서 체인 |
| `ATTESTATION_BASIC_SURROGATE` | 0x3E08 | 새로 만든 사용자 키로 한 자기 서명 |
{: .compare}

증명 방식은 두 가지가 기본이다. **Basic Full**은 같은 모델의 여러 인증기가 공유하는 증명 키로 서명하고 `TAG_ATTESTATION_CERT`에 인증서를 붙인다. 첫 인증서가 증명 인증서이고, 뒤로 갈수록 앞 것을 발급한 인증서이며, 마지막은 메타데이터에 있는 루트로 이어져야 한다. **Basic Surrogate**는 증명 키가 없는 인증기가 방금 만든 사용자 키로 KRD에 서명한다. 메시지 형식은 맞는지 알 수 있지만, 그 키가 특정 하드웨어 안에 있다는 보증은 없다. 이 밖에 ECDAA 방식(0x3E09)이 규격에 정의돼 있다.

예제는 FIDO 레지스트리 값 그대로 서명 알고리즘 `ALG_SIGN_SECP256R1_ECDSA_SHA256_RAW`(0x0001)와 공개 키 형식 `ALG_KEY_ECC_X962_RAW`(0x0100)를 쓴다. RAW 서명은 r과 s를 32바이트씩 이어 붙인 64바이트, X9.62 RAW 공개 키는 `0x04 || x || y` 65바이트다.

## 예제 실행

[전체 소스 다운로드](/assets/examples/pki/fido-uaf.zip)를 풀고 `fido-uaf` 폴더에서 실행한다. Python 3.13.18, cryptography 50.0.1에서 확인했다.

```bash
python3 -m pip install -r requirements.txt
python3 uaf_demo.py
python3 u2f_demo.py
```

`uaf_demo.py`의 TLV 태그 값, 바이트 순서, 서명·공개 키 인코딩은 UAF 1.2 규격과 FIDO 레지스트리에서 확인한 값을 그대로 쓴다. 다만 UAF 메시지 JSON은 필요한 필드만 쓴 **단순화 형식**이고, 신뢰 패싯 목록은 HTTPS로 받지 않고 메모리의 JSON을 쓰며, 메타데이터는 MDS 대신 AAID별 루트 인증서 사전이다. 인증기, ASM, 클라이언트를 한 프로세스의 함수로 합쳤다. 키와 인증서는 실행할 때마다 새로 만든다. 증명 인증서의 DER 서명 길이가 달라 인증서·어서션 길이가 실행마다 1~2바이트 달라질 수 있다.

TLV를 만드는 함수는 두 줄이다.

```python
def tlv(tag: int, value: bytes) -> bytes:
    """태그 2바이트, 길이 2바이트, 모두 little-endian."""
    return struct.pack("<HH", tag, len(value)) + value
```

등록을 실행하면 서버가 받은 어서션의 TLV 구조가 출력된다.

```text
== 1. 등록 (Reg) ==
header.op=Reg upv=1.2 챌린지=32바이트
등록 어서션 584바이트, TLV 구조:
  TAG_UAFV1_REG_ASSERTION (0x3E01) 580바이트
    TAG_UAFV1_KRD (0x3E03) 177바이트
      TAG_AAID (0x2E0B) 9바이트
      TAG_ASSERTION_INFO (0x2E0E) 7바이트
      TAG_FINAL_CHALLENGE_HASH (0x2E0A) 32바이트
      TAG_KEYID (0x2E09) 32바이트
      TAG_COUNTERS (0x2E0D) 8바이트
      TAG_PUB_KEY (0x2E0C) 65바이트
    TAG_ATTESTATION_BASIC_FULL (0x3E07) 395바이트
      TAG_SIGNATURE (0x2E06) 64바이트
      TAG_ATTESTATION_CERT (0x2E05) 323바이트
  AAID=FFFF#0001 keyID=32바이트 signCounter=0 regCounter=1
등록 결과: 성공
```

{% include viz/bars.html title="등록 어서션 안의 크기" data="공개 키:65|서명:64|챌린지 해시:32|키 ID:32|카운터:8|인증 정보:7|증명 인증서:323" unit="바이트" note="uaf_demo.py 실행 결과, 각 TLV 값의 길이. 증명 인증서는 실행마다 1~2바이트 달라질 수 있다" %}

어서션 584바이트 가운데 증명 인증서가 323바이트로 가장 크다. KRD는 177바이트다. 서버는 이 KRD 원본 바이트(태그와 길이 포함)에 대해 증명 서명을 검증해야 한다. 파싱한 뒤 다시 직렬화한 바이트로 검증하면, 필드 순서가 다른 정상 응답을 거부하게 된다. 규격도 복합 태그 안의 순서는 규범이 아니며 서버가 어떤 순서든 받아야 한다고 적는다.

## 인증과 거래 확인

인증 결과는 `TAG_UAFV1_AUTH_ASSERTION`(0x3E02) 안에 `TAG_UAFV1_SIGNED_DATA`(0x3E04)와 `TAG_SIGNATURE`를 나란히 둔다. 서명 대상 안에는 AAID, 인증 정보, 인증기가 만든 8~64바이트 난수(`TAG_AUTHENTICATOR_NONCE`), 챌린지 해시, 거래 내용 해시(`TAG_TRANSACTION_CONTENT_HASH`), 키 ID, 4바이트 서명 카운터가 들어간다. 인증 정보의 모드는 일반 인증이면 0x01, 거래 내용을 화면에 보여 주고 확인받았으면 0x02다. 모드가 0x01이면 거래 내용 해시의 길이는 0이다.

서버의 판정 순서를 예제 코드대로 적으면 다음과 같다.

1. **fcParams 해석** `appID`가 서버의 것인가
   - 아니오: 거부
2. **FacetID가 신뢰 목록에 있나?**
   - 아니오: 거부 (클라이언트 검사를 우회한 경우를 막는다)
3. **챌린지를 발급했고 아직 안 썼나?**
   - 아니오: 거부 (재전송)
4. **keyID가 등록돼 있고, FinalChallengeHash가 fcParams 해시와 같나?**
   - 아니오: 거부
5. **저장된 공개 키로 SIGNED_DATA 원본 바이트의 서명이 맞나?**
   - 아니오: 거부
6. **거래 확인이면 모드가 0x02이고 내용 해시가 서버가 보낸 내용과 같나?**
   - 아니오: 거부
7. **서명 카운터가 저장값보다 큰가?**
   - 아니오: 거부 (복제 의심)
   - 예: 카운터를 갱신하고 성공
{: .logic-flow data-title="UAF 서버의 인증 응답 판정 (예제 기준)"}

```text
== 2. 인증 (Auth) ==
정상 인증: 성공 mode=0x01 signCounter=1
두 번째 인증: 성공 mode=0x01 signCounter=2

== 3. 거래 확인 (Auth + transaction) ==
표시된 내용 그대로 서명: 성공 mode=0x02 signCounter=3
다른 내용에 서명: 서버 거부: 거래 내용 해시 불일치
```

마지막 줄은 악성 코드가 인증기에 다른 거래 내용을 넘긴 상황을 흉내 낸다. 서명 자체는 정상이고 카운터도 올라가지만, 서버가 보낸 내용의 해시와 다르므로 거부된다. 이 방어가 의미 있으려면 내용을 보여 주는 화면 자체가 인증기 쪽에서 보호돼야 한다. 그래서 정책의 `tcDisplay` 조건으로 보호된 화면을 가진 인증기만 받도록 고를 수 있다.

## 실패 지점 확인

```text
== 4. 실패 사례 ==
목록에 없는 FacetID (클라이언트 검사): 클라이언트 거부: FacetID https://login.example.com.evil.test 가 AppID의 신뢰 목록에 없다
fcParams의 FacetID 바꿔치기 (서버 검사): 서버 거부: 신뢰하지 않는 FacetID https://evil.test
같은 응답 재전송: 서버 거부: 발급하지 않았거나 이미 쓴 챌린지
카운터 역행: 서버 거부: 카운터 역행 5 <= 6 (복제 의심)
서명 1비트 변조: 서버 거부: 서명 검증 실패
정책이 금지한 AAID 등록: 서버 거부: 정책이 금지한 AAID FFFF#0BAD
메타데이터 루트와 이어지지 않는 증명: 서버 거부: 증명 인증서가 메타데이터의 루트로 이어지지 않는다
```

| 사례 | 거부한 곳 | 확인한 것 |
| --- | --- | --- |
| 이름이 비슷한 피싱 출처 | 클라이언트 | `login.example.com.evil.test`는 목록의 문자열과 다르다 |
| fcParams의 FacetID 조작 | 서버 | 서명된 챌린지 해시와 별개로 FacetID 자체도 다시 확인한다 |
| 같은 응답 재전송 | 서버 | 챌린지는 한 번만 쓴다 |
| 카운터 역행 | 서버 | 키가 복제된 인증기에서 쓰였을 가능성 |
| 서명 1비트 변조 | 서버 | 서명 대상 원본 바이트 |
| 금지된 AAID | 서버 | 정책의 `disallowed` |
| 다른 루트의 증명 인증서 | 서버 | 메타데이터의 증명 루트 |
{: .compare}

카운터 역행 사례는 인증기의 카운터를 두 단계 되돌려, 예전 상태를 통째로 복사한 인증기를 흉내 낸다. 예제 서버는 저장값 이하이면 거부한다. 실제 서비스에서는 즉시 거부할지, 계정을 잠그고 확인할지를 정책으로 정한다. 카운터를 지원하지 않는 인증기는 0을 보낼 수 있으니, 메타데이터로 지원 여부를 확인한 뒤 적용한다.

등록 해제는 서버가 저장된 공개 키를 지우고 `op=Dereg` 메시지로 인증기에도 키를 지우게 하는 순서다.

```text
== 5. 등록 해제 (Dereg) ==
header.op=Dereg 대상 AAID=FFFF#0001
해제 후 인증: 인증기 거부: 해당 appID·keyID 등록이 없다
```

## 메타데이터 서비스(MDS)의 역할

예제는 AAID별 루트 인증서 사전을 메타데이터로 썼다. 실제로는 FIDO 얼라이언스의 **메타데이터 서비스**(MDS)가 이 정보를 하나의 서명된 JWT 파일(BLOB)로 배포한다. 다운로드 페이지에서 본 최신판은 MDS 3.1.1(2026년 1월 5일 제안 표준)이다.

- **항목 식별** UAF는 `aaid`, FIDO2는 `aaguid`, U2F처럼 전용 증명 인증서를 쓰는 경우는 `attestationCertificateKeyIdentifiers`로 인증기를 찾는다.
- **metadataStatement** 지원 알고리즘, 사용자 확인 방식, 키 보호 방식, 증명 루트 인증서 등 모델 정보.
- **statusReports** 인증 등급(`FIDO_CERTIFIED_L1` 등)과 사고 상태. `REVOKED`, `USER_VERIFICATION_BYPASS`, `ATTESTATION_KEY_COMPROMISE`, `USER_KEY_REMOTE_COMPROMISE`, `USER_KEY_PHYSICAL_COMPROMISE` 등이 있다.
- **no** BLOB 일련번호. 새 BLOB마다 정확히 1씩 커진다.
{: .card-grid}

서버는 BLOB의 서명과 인증서 경로를 먼저 검증한 뒤 내용을 믿는다. 가장 최근 상태 보고로 현재 상태를 판단하고, `REVOKED`나 키 유출 상태의 모델은 새 등록을 거부하거나 제한한다. 규격은 `nextUpdate` 필드에 의존하지 말라고 하며, 알 수 없는 상태 값은 조용히 무시하라고 적는다. 내려받는 주기는 각 서버가 정한다.

## U2F: 키 핸들과 카운터

U2F는 비밀번호 로그인 뒤에 보안 키를 한 번 터치하는 2단계 인증이다. 메시지가 UAF보다 훨씬 단순하고 고정 배치를 쓴다. U2F 원시 메시지 형식 1.2 기준이다.

| 메시지 | 배치 | 서명 대상 |
| --- | --- | --- |
| 등록 요청 | 챌린지 파라미터 32 + 애플리케이션 파라미터 32 | |
| 등록 응답 | `0x05` + 공개 키 65 + 키 핸들 길이 1 + 키 핸들 + 증명 인증서 + 서명 | `0x00` + 애플리케이션 파라미터 + 챌린지 파라미터 + 키 핸들 + 공개 키 |
| 인증 요청 | 제어 바이트 + 챌린지 파라미터 + 애플리케이션 파라미터 + 키 핸들 길이 + 키 핸들 | |
| 인증 응답 | 사용자 존재 1 + 카운터 4(big-endian) + 서명 | 애플리케이션 파라미터 + 사용자 존재 + 카운터 + 챌린지 파라미터 |
{: .compare}

- **애플리케이션 파라미터** AppID의 SHA-256. 피싱 사이트에서는 이 값이 달라진다.
- **챌린지 파라미터** 클라이언트 데이터(JSON 문자열)의 SHA-256.
- **키 핸들** 토큰이 등록 때 돌려주는 불투명한 값. 규격은 만드는 방법을 정하지 않는다. 저장 공간이 작은 토큰은 개인 키를 기기 비밀 키로 감싸 키 핸들에 넣어 두는 방식을 쓸 수 있다. 예제가 이 방식을 골랐고, 애플리케이션 파라미터를 AES-GCM의 추가 인증 데이터로 묶었다.
- **제어 바이트** `0x07`은 "이 키 핸들이 내 것인지 확인만", `0x03`은 "사용자 존재를 확인하고 서명", `0x08`은 "사용자 존재 확인 없이 서명"이다.
- **서명 형식** U2F 서명은 X9.62(DER) 인코딩이라 길이가 일정하지 않다. 규격은 71~73바이트라고 적고, 이 예제에서는 70~72바이트가 나왔다. UAF의 RAW 64바이트와 다르다.
{: .card-grid}

`0x07` 응답은 성공일 때도 오류 코드 "test-of-user-presence-required"를 돌려준다. 규격이 이 오류를 "내 키 핸들이 맞다"는 신호로 정했기 때문이다. 클라이언트는 이것으로 이미 등록된 토큰을 다시 등록하지 않게 한다.

```text
== 1. U2F 등록 ==
응답 503바이트 = 0x05(1) + 공개 키(65) + 키 핸들 길이(1) + 키 핸들(60) + 증명 인증서 + 서명(70)
증명 서명 검증: 성공

== 2. U2F 인증 ==
정상 로그인 (0x03): 성공 presence=0x01 counter=1
check-only (0x07): 토큰 응답: test-of-user-presence-required (check-only에서는 '내 키 핸들 맞음'이라는 뜻)
터치 없이 0x03: 토큰 응답: test-of-user-presence-required (터치 필요)
피싱 사이트 AppID: 토큰 응답: 잘못된 키 핸들 (다른 AppID이거나 다른 기기)

== 3. 카운터 역행 ==
서버 거부: 카운터 역행 1 <= 1
```

응답 길이와 서명 길이는 DER 서명 때문에 실행마다 1~2바이트 달라진다(반복 실행에서 서명 70, 71, 72바이트를 봤다). 키 핸들 60바이트는 AES-GCM nonce 12 + 암호화한 개인 키 32 + 태그 16이다.

피싱 사이트 사례가 U2F의 핵심이다. 사용자가 가짜 사이트에 속아도, 브라우저가 계산한 애플리케이션 파라미터가 진짜 사이트의 값과 달라 토큰이 키 핸들을 풀지 못한다. 사용자의 판단에 기대지 않고 기계적으로 막는다.

## UAF와 U2F 비교

| 항목 | UAF 1.2 | U2F 1.2 |
| --- | --- | --- |
| 목표 | 비밀번호 없는 로그인 | 비밀번호 + 2단계 |
| 사용자 확인 | 인증기 안의 지문·PIN 등 | 사용자 존재(터치)만 |
| 메시지 | JSON 봉투 + TLV 어서션 | 고정 바이트 배치 |
| 키 위치 | 인증기 안에 저장, keyID로 찾음 | 키 핸들을 서버가 보관하고 돌려줌 |
| 서명 형식 | 레지스트리 값으로 선택 (예: RAW 64바이트) | X9.62(DER) |
| 거래 확인 | 있음 (모드 0x02) | 없음 |
| 피싱 방지 | AppID·FacetID 목록 | AppID 해시를 서명에 포함 |
| 이후 | 1.2(2020-10-20)가 최신판 | CTAP1 방식으로 FIDO2 인증기가 함께 지원 (`U2F_V2`) |
{: .compare}

FIDO2 인증기는 `authenticatorGetInfo`의 `versions`에 `U2F_V2`를 넣어 U2F 방식(CTAP1)도 지원함을 알린다. 그 이야기는 [FIDO2·CTAP과 임베디드 인증기](/pki/fido2-embedded/)에서 이어진다.

## 흔한 실수

| 실수 | 왜 문제인가 | 대신 할 일 |
| --- | --- | --- |
| 서명 검증 전에 TLV를 파싱해 다시 직렬화한다 | 필드 순서가 다른 정상 응답을 거부하거나, 서명되지 않은 값을 믿게 된다 | 수신한 원본 바이트(KRD, SIGNED_DATA)로 서명을 검증한다 |
| 챌린지 해시만 보고 `fcParams`의 FacetID를 확인하지 않는다 | 수정된 클라이언트가 보낸 다른 출처의 요청을 받게 된다 | 서버에서도 FacetID를 신뢰 목록과 대조한다 |
| 신뢰 패싯 목록에 와일드카드나 넓은 도메인을 넣는다 | 규격은 와일드카드를 지원하지 않고, 하위 도메인은 사실상 함께 신뢰된다 | 실제 쓰는 출처와 앱 식별자만 정확히 나열한다 |
| Basic Surrogate 증명을 하드웨어 보증으로 취급한다 | 자기 서명이라 어느 기기에서 만든 키인지 알 수 없다 | 정책의 `attestationTypes`로 원하는 증명 방식을 요구한다 |
| 거래 확인에서 서버가 보낸 내용과 해시를 비교하지 않는다 | 서명이 맞아도 바뀐 금액을 승인하게 된다 | 모드 0x02와 내용 해시를 함께 확인한다 |
| 메타데이터를 한 번 받아 두고 갱신하지 않는다 | 폐기·키 유출 상태를 놓친다 | MDS BLOB를 주기적으로 받고 상태 보고를 반영한다 |
| U2F 키 핸들을 비밀로 보고 암호화해 저장하려 한다 | 키 핸들은 토큰만 풀 수 있는 값이다. 서버가 지켜야 할 것은 공개 키와 카운터의 무결성이다 | 계정별 공개 키, 키 핸들, 카운터를 함께 보관하고 변경을 감사한다 |
{: .compare}

## 정리

- UAF는 인증기, ASM, 클라이언트, RP 서버, FIDO 서버로 나뉘고, 서버는 메타데이터의 증명 루트로 인증기를 확인한다.
- 동작은 `Reg`, `Auth`, `Dereg` 세 가지이며, 거래 확인은 `Auth`에 거래 내용을 담아 모드 0x02로 서명한다.
- 피싱 방지는 AppID와 FacetID의 대조다. 클라이언트와 서버가 모두 확인한다.
- 등록 결과는 KRD를 증명 키로 서명한 TLV이고, 서명은 수신한 원본 바이트로 검증한다.
- U2F는 AppID 해시를 서명 대상에 넣어 피싱 사이트에서 키 핸들이 풀리지 않게 한다.
- 카운터는 복제를 알아채는 신호다. 저장값보다 커야 한다.
{: .summary}

## 참고

- [FIDO 규격 다운로드 페이지](https://fidoalliance.org/specifications/download/)
- [FIDO UAF Architectural Overview v1.2 (2020-10-20, Proposed Standard)](https://fidoalliance.org/specs/fido-uaf-v1.2-ps-20201020/fido-uaf-overview-v1.2-ps-20201020.html)
- [FIDO UAF Protocol Specification v1.2](https://fidoalliance.org/specs/fido-uaf-v1.2-ps-20201020/fido-uaf-protocol-v1.2-ps-20201020.html)
- [FIDO UAF Authenticator Commands v1.2](https://fidoalliance.org/specs/fido-uaf-v1.2-ps-20201020/fido-uaf-authnr-cmds-v1.2-ps-20201020.html)
- [FIDO UAF Registry of Predefined Values v1.2](https://fidoalliance.org/specs/fido-uaf-v1.2-ps-20201020/fido-uaf-reg-v1.2-ps-20201020.html)
- [FIDO Registry of Predefined Values v2.1 (2019-12-17)](https://fidoalliance.org/specs/common-specs/fido-registry-v2.1-ps-20191217.html)
- [FIDO AppID and Facet Specification v2.1 (2022-05-23)](https://fidoalliance.org/specs/common-specs/fido-appid-and-facets-v2.1-ps-20220523.html)
- [FIDO U2F Raw Message Formats v1.2 (2017-04-11)](https://fidoalliance.org/specs/fido-u2f-v1.2-ps-20170411/fido-u2f-raw-message-formats-v1.2-ps-20170411.html)
- [FIDO Metadata Service v3.1.1 (2026-01-05)](https://fidoalliance.org/specs/mds/fido-metadata-service-v3.1.1-ps-20260105.html)
- [Yubico 보도자료: FIDO 1.0 최종 규격 공개 (2014-12-09)](https://yubico.com/press-releases/fido-alliance-publishes-final-fido-1-0-specifications-first-industry-standards-for-universal-strong-authentication)
- [W3C 보도자료: WebAuthn 권고안 (2019-03-04)](https://w3.org/press-releases/2019/webauthn)
- [Apple Newsroom: FIDO 표준 지원 확대 (2022-05-05)](https://www.apple.com/newsroom/2022/05/apple-google-and-microsoft-commit-to-expanded-support-for-fido-standard/)
- [FIDO 얼라이언스 보도자료: FDO 발표 (2021-04-20)](https://fidoalliance.org/fido-alliance-creates-new-onboarding-standard-to-secure-internet-of-things-iot/)
