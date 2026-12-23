---
title: "Apple MDM 신청 방법: 개발자 계정부터 푸시 인증서·ABM 연결까지"
description: "MDM을 쓰거나 만들려면 Apple에 무엇을 신청해야 하는지 순서대로 정리합니다. Apple Developer Program과 Enterprise Program 조건, MDM Vendor CSR Signing 인증서 요청, 벤더가 서명한 CSR plist(PushCertRequestCSR·PushCertCertificateChain·PushCertSignature)를 Python으로 만들고 검증하는 예제, Apple Push Certificates Portal, ABM 서버 토큰 연결, 매년 갱신해야 하는 인증서·토큰의 갱신 달력, 갱신과 새로 만들기의 차이를 다룹니다."
parent: Apple MDM
grand_parent: iOS
nav_order: 12
permalink: /ios/mdm/apply/
date: 2026-12-17
first_written: 2026-12-17
last_modified_at: 2026-12-24
last_modified_date: 2026-12-24
seo:
  type: BlogPosting
tags: [iOS, MDM, APNs, Push-Certificate, ABM, Apple-Developer-Program]
redirect_from:
---

# Apple MDM 신청 방법: 개발자 계정부터 푸시 인증서·ABM 연결까지
{: .no_toc }

{% include article-toc.md %}

MDM 서버 코드를 다 짰다고 해서 기기를 관리할 수 있는 것은 아니다. 서버가 기기를 깨우려면 Apple이 발급한 **MDM 푸시 인증서**가 있어야 하고, 그 인증서를 받으려면 **MDM 벤더**의 서명이 필요하다. 상자를 뜯자마자 등록되는 ADE를 쓰려면 **ABM(Apple Business Manager)**이나 **ASM(Apple School Manager)**에 서버를 연결해야 한다.

이 글은 "Apple에 무엇을, 어떤 순서로 신청하나"를 따라간다. 누가 어떤 계정을 가져야 하는지, 벤더가 고객의 CSR에 어떻게 서명하는지, 포털에 무엇을 올리고 무엇을 내려받는지 Apple 문서를 기준으로 정리하고, 서명된 요청 파일은 Python으로 직접 만들어 검증해 본다.

이미 다룬 내용은 다시 쓰지 않고 링크한다. 푸시 인증서가 통신에서 하는 역할은 [MDM 구조와 등록]({{ '/ios/mdm/enrollment/' | relative_url }}#인증서-세-종류), DEP API는 [1편]({{ '/ios/mdm/enrollment/' | relative_url }}), ABM·ASM 가입과 기관 확인은 [5편]({{ '/ios/mdm/abm-asm/' | relative_url }}), 서버 운영은 [MDM 명령, 감독 모드와 서버 운영]({{ '/ios/mdm/commands/' | relative_url }}#서버-보안)에 있고, 갱신 달력은 이 글 [아래](#갱신-달력)에 있다.

## 먼저 역할부터 나눈다


"MDM 신청"이라는 말에는 서로 다른 세 입장이 섞여 있다. 내가 어디에 해당하는지에 따라 필요한 계정이 다르다.

- **상용 MDM을 쓰는 기관(고객)** Jamf, Intune 같은 제품을 산 회사나 학교다. Apple 개발자 계정은 필요 없다. 푸시 인증서를 받을 Apple 계정과, ADE를 쓸 경우 ABM·ASM이 필요하다.
- **MDM 벤더** MDM 제품을 만들어 파는 회사다. Apple 개발자 계정으로 **MDM Vendor CSR Signing 인증서**를 받아, 고객의 CSR에 서명해 준다.
- **직접 만든 MDM을 운영하는 기관** 오픈소스나 자체 개발 서버를 쓰는 기관이다. 벤더 인증서로 **자기 자신의 CSR**에 서명한다. 즉 벤더 역할과 고객 역할을 한 기관이 모두 맡는다.
{: .card-grid}

Apple의 [MDM Vendor CSR Signing 인증서 안내](https://developer.apple.com/help/account/certificates/mdm-vendor-csr-signing-certificate)는 이 인증서가 "MDM 솔루션 고객의 CSR 또는 자기 자신의 CSR"에 서명하는 데 쓰인다고 적고 있다. 그래서 자체 MDM 기관도 벤더와 같은 신청을 거친다.

| 필요한 것 | 상용 MDM 고객 | MDM 벤더 | 자체 MDM 기관 |
| --- | --- | --- | --- |
| Apple Developer Program 또는 Enterprise Program | 필요 없음 | 필요 (Account Holder) | 필요 (Account Holder) |
| MDM Vendor CSR Signing 인증서 | 필요 없음 | 필요 | 필요 |
| 푸시 인증서를 받을 Apple 계정 | 필요 (관리형 Apple 계정 권장) | 고객마다 고객이 받음 | 필요 |
| ABM 또는 ASM | ADE·앱 라이선스를 쓰면 필요 | 고객이 가입 | ADE·앱 라이선스를 쓰면 필요 |
| CSR 개인 키를 두는 곳 | 고객의 MDM 인스턴스 | 손대지 않음 | 자기 서버 |
{: .compare}

## 전체 순서


벤더나 자체 MDM 기관 기준으로, 처음부터 기기가 등록될 때까지의 순서다. 상용 MDM 고객은 4단계부터 시작한다.

1. **개발자 프로그램 가입** 기관 명의로 Apple Developer Program(또는 Enterprise Program)에 가입한다.
2. **벤더 인증서 요청** Account Holder가 Apple에 연락해 MDM Vendor CSR Signing 인증서를 받을 수 있게 해 달라고 요청한다.
3. **서명 도구 준비** 고객 CSR을 받아 서명하고 요청 plist를 돌려주는 내부 절차를 만든다.
4. **푸시 인증서 발급** 고객 서버가 CSR을 만들고, 벤더 서명을 받은 뒤, 고객이 Apple Push Certificates Portal에 올려 인증서를 받는다.
5. **ABM·ASM 연결** 서버 공개 키를 올리고 서버 토큰을 받아 MDM에 넣는다.
6. **기기 배정** 기기를 서버에 배정하고, 기기 종류별 기본 서버를 정한다.
7. **매년 갱신** 푸시 인증서와 서버 토큰을 1년마다 같은 계정으로 갱신한다.
{: .steps}

누가 무엇에 서명하는지 그림으로 보면 이렇다.

```mermaid
flowchart LR
    A["Apple 개발자 계정"] -->|"벤더 인증서 발급"| V["MDM 벤더"]
    C["고객 MDM 서버"] -->|"CSR"| V
    V -->|"서명한 요청 plist"| C
    C -->|"관리자가 업로드"| P["Push Certificates Portal"]
    P -->|"MDM 푸시 인증서"| C
    C -->|"공개 키 인증서"| B["ABM 또는 ASM"]
    B -->|"서버 토큰 p7m"| C
    C -->|"푸시"| N["APNs"]
    N --> D["기기"]
```

## 1단계: Apple 개발자 프로그램 가입


벤더 인증서는 Apple Developer Program이나 Apple Developer Enterprise Program의 **Account Holder**만 요청할 수 있다. 둘 중 어느 쪽이든 된다. 두 프로그램의 조건을 Apple 페이지에서 확인한 대로 비교하면 이렇다.

| 항목 | Apple Developer Program (기관) | Apple Developer Enterprise Program |
| --- | --- | --- |
| 연회비 | 99 USD | 299 USD |
| 법인 | 법적 실체여야 함. DBA, 가상 사업체, 상호, 지점은 받지 않음 | 같음 |
| D-U-N-S 번호 | 필요 (정부 기관은 예외) | 필요 |
| 웹사이트 | 기관 도메인의 공개 웹사이트. 내용이 거의 없거나 SNS 링크만 있으면 받지 않음 | 기관 도메인의 공개 웹사이트 |
| 신청자 | 기관을 법적으로 대표할 권한이 있는 사람 | 같음 |
| 규모 | 조건 없음 | 직원 100명 이상 |
| 추가 심사 | 법인 확인 | 확인 인터뷰, 지속 평가, 갱신 때 재확인 |
{: .compare}

[기관 가입 안내](https://developer.apple.com/help/account/membership/program-enrollment/)에 따르면 신청자는 2단계 인증을 켠 Apple 계정이 있어야 하고, 업무용 이메일은 기관 도메인이어야 한다. 기관은 웹에서만 가입할 수 있고, Apple Developer 앱으로는 가입할 수 없다. 대표자가 아니면 권한을 확인해 줄 사람을 적어야 하고, 공증된 서류를 요구받을 수도 있다.

**D-U-N-S 번호**는 Dun & Bradstreet가 기업마다 붙이는 9자리 식별 번호다. Apple은 이 번호로 기관이 실제 법인인지 확인한다. 대부분의 지역에서 무료로 받을 수 있다.

[Enterprise Program 가입 안내](https://developer.apple.com/programs/enterprise/enroll/)는 이 프로그램이 App Store, Apple Business의 맞춤형 앱, Ad Hoc, TestFlight로 해결되지 않는 **사내 전용 앱 배포**를 위한 것이라고 적고 있다. 대부분의 기관에는 일반 Apple Developer Program이 맞는다고도 적혀 있다. MDM 벤더 인증서만 필요하다면 Enterprise Program을 따로 고를 이유는 문서에 나오지 않는다. 또 이미 App Store 배포용 개발자 계정에 쓰는 Apple 계정으로는 Enterprise Program에 신청할 수 없고 다른 계정을 써야 한다.

- **99 USD** Apple Developer Program 연회비
- **299 USD** Enterprise Program 연회비
- **100명** Enterprise Program의 최소 직원 수
- **9자리** D-U-N-S 번호
{: .stat-grid}

## 2단계: MDM Vendor CSR Signing 인증서 요청


[인증서 종류 안내](https://developer.apple.com/help/account/certificates/certificates-overview)의 표에서 이 인증서는 "요청이 있을 때 제공(available by request)"으로 적혀 있다. 다른 인증서처럼 개발자 계정의 인증서 화면에서 바로 만들 수 있는 것이 아니다.

절차는 짧다. [요청 안내 페이지](https://developer.apple.com/help/account/certificates/mdm-vendor-csr-signing-certificate)가 적고 있는 것은 "Apple Developer Program 또는 Enterprise Program의 Account Holder라면 [연락하라](https://developer.apple.com/contact/)"가 전부다. 별도의 신청서 양식이나 심사 기준은 공개돼 있지 않다.

개발자 포럼에는 인증서 발급이나 서명 요청 오류를 묻는 글이 여럿 있는데, Apple 직원의 답은 "MDM 개발자라면 AppleCare Professional Support에 전화로 문의하고, MDM 고객이라면 벤더에게 문의하라"였다([포럼 글](https://developer.apple.com/forums/thread/799702)). 기술 문제도 이 경로로 푸는 것이 Apple의 안내다.

인증서가 열리면 개발자 계정에서 MDM 벤더 인증서를 내려받는다. 이 인증서의 개인 키는 고객 CSR에 서명하는 유일한 열쇠다. Apple 문서는 이 키를 고객이나 리셀러를 포함해 **누구와도 공유하지 말고**, 서명 과정은 고객이 접근할 수 없는 내부 인프라에서 하라고 적고 있다. [HSM]({{ '/pki/pkcs11/' | relative_url }})이나 접근이 제한된 서명 서버에 두는 것이 자연스럽다.

{: .note }
Apple 문서가 이 페이지에서 요구하는 자격은 "Account Holder"뿐이다. 개인 회원 계정이 받아들여지는지, 어떤 기관이 거절되는지는 문서에 없다. 판단은 연락을 받은 Apple이 한다.

## 3단계: 푸시 인증서 발급의 전체 사슬


이 부분이 신청 과정에서 가장 헷갈린다. 고객, 벤더, Apple 세 곳이 차례로 서명하거나 발급하기 때문이다. 기준 문서는 Apple의 [Setting up push notifications for your device management customers](https://developer.apple.com/documentation/devicemanagement/setting-up-push-notifications-for-your-device-management-customers)다.

```mermaid
sequenceDiagram
    participant C as 고객 MDM 서버
    participant A as 고객 관리자
    participant V as 벤더 서명 서버
    participant P as Push Certificates Portal
    C->>C: 개인 키와 CSR 생성 (키는 밖으로 안 나감)
    C->>V: CSR 전달
    V->>V: DER CSR을 SHA256WithRSA로 서명
    V->>V: plist 세 키 채우고 Base64
    V-->>A: 서명된 요청 파일
    A->>P: 관리형 Apple 계정으로 로그인, 업로드
    P-->>A: MDM 푸시 인증서 pem
    A->>C: 인증서 업로드
    C->>C: 인증서 공개 키와 CSR 키 일치 확인, 토픽 저장
```

### 고객 쪽: CSR 만들기

고객의 MDM 인스턴스 안에서 키 쌍과 CSR을 만든다. Apple 문서는 이 **개인 키가 고객이 접근하는 MDM 인스턴스 안에 남아 있어야 하고, 벤더에게도 넘어가서는 안 된다**고 강조한다. 나중에 이 키로 APNs에 접속하기 때문이다.

[Apple Platform Deployment의 APNs 설정 문서](https://support.apple.com/guide/deployment/dep2de55389a)는 포털이 **SHA-2로 서명한 CSR만 받고, SHA-1로 서명한 CSR은 거부한다**고 적고 있다.

Apple 문서는 **고객마다 별도의 푸시 인증서**를 쓰라고 한다. 그래야 고객별로 인증서를 따로 관리할 수 있고, 한 고객이 다른 고객의 기기 토큰을 볼 수 없다. 여러 고객을 한 인증서로 묶으면 안 된다.

### 벤더 쪽: 서명하고 plist로 감싸기

Apple 문서의 서명 순서는 다섯 단계다.

1. CSR이 PEM이면 바이너리인 **DER**로 바꾼다.
2. DER CSR을 벤더 인증서의 개인 키로 **SHA256WithRSA** 서명한다.
3. 서명을 **Base64**로 인코딩한다.
4. DER CSR을 **Base64**로 인코딩한다.
5. 요청 plist를 만들고, plist 전체를 다시 **Base64**로 인코딩한다.
{: .steps}

plist에는 키가 세 개 들어간다. 형식은 Apple 문서의 Property list 예시를 따른다.

| 키 | 값 |
| --- | --- |
| `PushCertRequestCSR` | DER CSR의 Base64 |
| `PushCertCertificateChain` | PEM 인증서를 이어 붙인 문자열. 벤더 인증서, WWDR 중간 인증서, Apple 루트 인증서까지 |
| `PushCertSignature` | 2단계 서명의 Base64 |
{: .compare}

체인에는 규칙이 두 가지 있다. 첫째, **루트까지 포함한 완전한 체인**이어야 한다. WWDR 중간 인증서는 `AppleWWDRCAG3.cer`, 루트는 `AppleIncRootCertificate.cer`로 Apple이 배포한다. 둘째, 각 인증서는 PEM 형식 규칙을 지켜 **마지막 줄을 뺀 모든 줄이 정확히 64자**, 마지막 줄은 64자 이하여야 한다. Apple 문서는 이 체인을 `.pem` 파일로 저장해 `certtool -e < filename.pem`이나 `openssl verify filename.pem`으로 확인하라고 적고 있다.

{: .warning }
포럼에는 CSR을 `openssl smime -sign`으로 서명해 올렸다가 거부당한 사례가 있다([포럼 글](https://developer.apple.com/forums/thread/799702)). Apple이 문서로 정한 형식은 S/MIME 서명이 아니라, DER CSR에 대한 원시 SHA256WithRSA 서명을 plist의 `PushCertSignature`에 넣는 방식이다.

### 고객 쪽: 포털에 올리고 받기

서명된 요청 파일을 받은 고객은 `https://identity.apple.com/pushcert`에 **관리형 Apple 계정(권장)이나 확인된 Apple 계정**으로 로그인해 파일을 올린다. Apple 문서에 따르면 포털은 `MDM_`으로 시작해 `_Certificate.pem`으로 끝나는 이름의 인증서를 만들어 준다. 고객은 그 인증서를 다시 MDM의 설정 화면에 올린다.

포털 화면은 로그인해야 보이므로 이 글에서는 직접 열어 보지 않았다. 포털 버튼 이름은 [Microsoft Intune 문서](https://learn.microsoft.com/en-us/intune/device-enrollment/apple/create-mdm-push-certificate)가 적은 순서를 옮긴다. 처음에는 **Create a Certificate**를 눌러 약관에 동의하고 CSR을 올린 뒤 **Download**로 `.pem`을 받는다.

### 토픽은 어디서 오나

등록된 기기는 MDM 프로파일의 `Topic`으로 어느 서버의 푸시를 들을지 정한다. Apple의 [device-management 저장소](https://github.com/apple/device-management)의 `mdm/profiles/com.apple.mdm.yaml`은 `Topic`에 대해 "푸시 인증서의 subject에 같은 토픽이 있어야 하고, `com.apple.mgmt.` 접두사로 시작해야 하며, 페이로드를 업데이트할 때 바뀌면 거부된다"고 적고 있다.

토픽은 우리가 정하는 값이 아니다. 포털이 발급한 인증서의 subject에 들어 있다. Intune 문서는 "인증서마다 고유한 UID가 있고, 인증서 세부 정보의 subject에서 볼 수 있다"고 설명한다. 흔히 보는 형태는 [MDM 구조와 등록]({{ '/ios/mdm/enrollment/' | relative_url }}#인증서-세-종류)에 적은 `com.apple.mgmt.External.<UUID>`다. 그래서 서버는 인증서를 받으면 subject의 UID를 읽어 토픽으로 저장하고, 등록 프로파일의 `Topic`에 그대로 넣는다.

## 예제 실행: 서명된 요청을 만들고 포털처럼 검사하기


[전체 소스 다운로드](/assets/examples/ios/mdm-apply.zip)를 풀고 `mdm-apply` 폴더에서 실행한다. Python 3.13.18과 cryptography 50.0.1에서 확인했다. 파일 하나([push_csr_demo.py](/assets/examples/ios/mdm-apply/push_csr_demo.py))가 고객, 벤더, 포털, ABM 역할을 차례로 흉내 낸다.

```bash
python3 -m pip install -r requirements.txt
python3 push_csr_demo.py out
```

{: .warning }
벤더 인증서, WWDR 중간 인증서, Apple 루트, Apple이 발급한 푸시 인증서, ABM 서버 토큰은 모두 스크립트가 직접 만든 **모형**이다. 이름에 `STAND-IN`을 붙였다. 진짜 Apple 인증서가 아니고, 아무것도 Apple로 보내지 않는다. 실제 포털이 내부에서 무엇을 어떤 순서로 검사하는지는 공개돼 있지 않으므로, 3번 검사는 Apple 문서에 적힌 요구 사항을 코드로 옮긴 것이다.

### 벤더 서명 부분

핵심은 이 몇 줄이다. Apple 문서의 1~5단계를 그대로 옮겼다.

```python
csr_der = csr.public_bytes(serialization.Encoding.DER)            # 1. DER
signature = vendor_key.sign(csr_der, padding.PKCS1v15(),
                            hashes.SHA256())                       # 2. SHA256WithRSA
chain_pem = pem(vendor) + pem(wwdr) + pem(root)                    # 루트까지 포함
request = {
    "PushCertRequestCSR": base64.b64encode(csr_der).decode(),      # 4.
    "PushCertCertificateChain": chain_pem.decode(),
    "PushCertSignature": base64.b64encode(signature).decode(),     # 3.
}
plist_xml = plistlib.dumps(request, fmt=plistlib.FMT_XML)
upload = base64.b64encode(plist_xml)                               # 5. plist 전체를 Base64
```

`plistlib`는 키를 알파벳 순서로 쓰기 때문에 파일 안에서는 `PushCertCertificateChain`이 먼저 나온다. plist 사전은 키 순서에 의미가 없으므로 Apple 예시와 순서가 달라도 같은 내용이다. 만들어진 plist의 앞부분은 이렇다(인증서 내용은 실행마다 다르다).

```text
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>PushCertCertificateChain</key>
	<string>-----BEGIN CERTIFICATE-----
MIIC6jCCAdKgAwIBAgIUO6KM28OH4ofHJDlPnYX4Md+MNjswDQYJKoZIhvcNAQEL
...
```

### 실행 결과

키와 서명은 실행할 때마다 새로 만들어지므로 값 대신 길이와 검사 결과만 출력한다. 아래 출력은 여러 번 실행해도 같았다. 다만 인증서 일련번호가 무작위라 드물게 길이가 1바이트쯤 달라질 수 있다.

```text
== 1. 고객: 키와 CSR 만들기 (고객 MDM 인스턴스 안에서) ==
CSR DER 길이: 616 바이트
CSR 서명 해시: sha256
CSR 자체 서명 유효: True
개인 키는 고객 쪽에만 저장: customer_push.key

== 2. 벤더: CSR에 서명하고 요청 plist 만들기 (모형 인증서 사용) ==
서명 길이: 256 바이트 (RSA-2048)
체인 인증서 수: 3
plist 키: ['PushCertRequestCSR', 'PushCertCertificateChain', 'PushCertSignature']
plist XML 길이: 4701 바이트, Base64 업로드 파일 길이: 6268 바이트
업로드 파일 앞부분: PD94bWwgdmVyc2lvbj0iMS4w ...

== 3. 포털처럼 검사하기 (정상 요청) ==
  [통과] 세 키가 모두 있다
  [통과] CSR 자체 서명이 유효하다
  [통과] CSR 서명이 SHA-2 계열이다 (SHA-1은 거부)
  [통과] 체인 PEM 줄이 모두 64자 이하다
  [통과] 체인이 벤더→중간→루트로 이어지고 루트가 자체 서명이다
  [통과] PushCertSignature가 벤더 공개 키로 검증된다
  => 결과: 받아들임

== 3-1. 변조: CSR 한 바이트를 바꾼 요청 ==
  [통과] 세 키가 모두 있다
  [실패] CSR 자체 서명이 유효하다
  [통과] CSR 서명이 SHA-2 계열이다 (SHA-1은 거부)
  [통과] 체인 PEM 줄이 모두 64자 이하다
  [통과] 체인이 벤더→중간→루트로 이어지고 루트가 자체 서명이다
  [실패] PushCertSignature가 벤더 공개 키로 검증된다
  => 결과: 거부

== 3-2. SHA-1로 서명한 CSR ==
  이 라이브러리에서 SHA-1 CSR을 만들 수 없음: UnsupportedAlgorithm

== 3-3. 체인에서 루트를 뺀 요청 ==
  [통과] 세 키가 모두 있다
  [통과] CSR 자체 서명이 유효하다
  [통과] CSR 서명이 SHA-2 계열이다 (SHA-1은 거부)
  [통과] 체인 PEM 줄이 모두 64자 이하다
  [실패] 체인이 벤더→중간→루트로 이어지고 루트가 자체 서명이다
  [통과] PushCertSignature가 벤더 공개 키로 검증된다
  => 결과: 거부

== 4. 고객: 발급된 푸시 인증서 확인 (Apple 발급 인증서의 모형) ==
인증서 공개 키 == 고객 CSR 키: True
subject UID(토픽): com.apple.mgmt.External.00000000-1111-2222-3333-444444444444
토픽 접두사 com.apple.mgmt. 확인: True
만료일: 2027-12-17 남은 날: 365

== 5. 1년 뒤: 갱신(Renew)과 새로 만들기(Create)의 차이 ==
  Renew로 받은 인증서: 토픽 같음 -> 교체해도 기존 기기에 푸시가 간다
  Create로 받은 인증서: 토픽 다름 -> 교체하면 기존 기기에 푸시가 안 간다. 올리지 말 것

== 6. ABM: 서버 공개 키 올리기와 서버 토큰(.p7m) 열기 (토큰은 모형) ==
ABM에 올릴 파일: dep_public_key.pem ( 1038 바이트, 개인 키는 서버에만 )
토큰 파일 첫 줄: MIME-Version: 1.0
복호화한 토큰 키: ['consumer_key', 'consumer_secret', 'access_token', 'access_secret', 'access_token_expiry']
토큰 만료: 2027-12-17 남은 날: 365
다른 서버 키로 열기: 실패 -> ValueError
```

결과에서 읽을 것은 네 가지다.

- **CSR 616바이트에 서명 256바이트.** RSA-2048 키의 서명은 항상 256바이트다. 업로드 파일은 plist(4701바이트)를 Base64로 한 번 더 감싸 6268바이트가 됐다.
- **CSR 한 비트만 바꿔도 두 검사가 같이 실패한다.** 고객의 자체 서명과 벤더 서명이 모두 원래 DER 바이트에 걸려 있기 때문이다. 벤더가 서명한 뒤에는 CSR을 다시 PEM으로 바꾸거나 줄바꿈을 손대지 말아야 한다.
- **루트를 빼면 거부된다.** 서명 자체는 맞아도 체인이 루트에서 끝나지 않으면 실패한다. Apple 문서가 루트까지 넣으라고 한 이유다.
- **SHA-1 CSR은 만들 수조차 없었다.** cryptography 50.0.1은 SHA-1로 CSR에 서명하는 것을 `UnsupportedAlgorithm`으로 막았다. 다른 도구로 SHA-1 CSR을 만들면 포털이 거부한다는 것이 Apple 문서의 설명이다.

{% include viz/bars.html title="요청 파일 구성 요소 크기 (예제 실행)" data="서명:256|DER CSR:616|요청 plist:4701|Base64 업로드 파일:6268" unit="바이트" note="RSA-2048, 모형 체인 3장, cryptography 50.0.1" %}

## 4단계: ABM·ASM에 MDM 서버 연결


푸시 인증서만 있으면 프로파일 수동 등록은 할 수 있다. 기기가 처음 켜질 때 자동으로 등록되는 ADE를 쓰려면 ABM이나 ASM에 서버를 연결해야 한다. 가입, 기관 확인(Apple Business는 가입 뒤 60일 안에 두 가지 방법으로), 역할은 [5편]({{ '/ios/mdm/abm-asm/' | relative_url }})에 자세히 정리했다. 여기서는 서버를 붙이는 순서만 본다.

Apple의 [Authenticating for Automated Device Enrollment](https://developer.apple.com/documentation/devicemanagement/authenticating-for-automated-device-enrollment) 문서가 적은 순서다.

1. **키 쌍 만들기** MDM 서버가 PEM 형식의 공개·개인 키 쌍을 만들고, 개인 키를 안전하게 보관한다.
2. **포털 로그인** ASM 또는 Apple Business에 로그인한다.
3. **서버 추가** 새 기기 관리 서버를 만든다. Apple Business 화면에서는 Devices > Management Services에서 Connect external device management를 누른다.
4. **공개 키 업로드** 1단계 공개 키를 담은 PEM X.509 인증서를 올린다.
5. **토큰 내려받기** Download Service Token을 눌러 S/MIME으로 암호화된 토큰 파일을 받는다.
6. **토큰 열기** 서버 개인 키로 토큰을 복호화한다. 서버가 업로드 때 자동으로 하거나, 관리자가 S/MIME 도구로 미리 연다.
7. **토큰 넣기** 토큰을 MDM 서버에 올린다.
{: .steps}

```mermaid
flowchart LR
    S["MDM 서버"] -->|"공개 키 인증서 pem"| B["ABM 또는 ASM"]
    B -->|"S/MIME 암호화 토큰 p7m"| S
    S -->|"개인 키로 복호화"| T["OAuth 자격 증명 4개"]
    T -->|"OAuth 1.0a 서명"| E["mdmenrollment.apple.com/session"]
    E -->|"X-ADM-Auth-Session"| S
```

[Examining server tokens](https://developer.apple.com/documentation/devicemanagement/examining-server-tokens) 문서의 예시에서 암호화된 토큰은 `smime.p7m`이라는 첨부 파일 형식이고, 복호화하면 OAuth 자격 증명 네 개(`consumer_key`, `consumer_secret`, `access_token`, `access_secret`)와 만료 시각 `access_token_expiry`가 담긴 JSON이 나온다. 예제 6번은 이 구조를 모형 토큰으로 재현했다. 서버 인증서로 암호화한 토큰은 그 서버의 개인 키로만 열리고, 다른 서버 키로는 `ValueError`로 실패했다. 토큰을 다른 서버로 옮겨도 쓸 수 없는 이유가 이것이다.

Apple Business의 [외부 기기 관리 서비스 연결](https://support.apple.com/guide/business/link-to-an-external-device-management-service-axm1c1be359d/web) 문서에 따르면 공개 키 인증서 파일은 250개를 넘게 올릴 수 없고, 서비스 토큰은 1년 뒤 만료되므로 그 전에 새로 받아 옮겨야 한다. 토큰을 바꾸려면 새로 내려받으면 된다.

## 5단계: 기기 배정과 기본 서버


서버를 연결했다고 기기가 그 서버로 가지는 않는다. ABM에서 **기기 일련번호를 서버에 배정**해야 한다. 한 대씩, 조건으로 묶어 여러 대를, 또는 기기 종류별 **기본 서버**를 정해 앞으로 들어올 기기를 자동으로 배정한다. 기본 배정은 저장한 뒤 들어오는 기기에만 적용되고, 배정을 바꿔도 이미 등록된 기기의 현재 등록은 그대로라는 점은 [5편의 배정 절]({{ '/ios/mdm/abm-asm/' | relative_url }})에 정리했다. 배정이 끝나면 서버는 DEP API로 기기 목록을 받아 등록 설정을 지정한다([1편]({{ '/ios/mdm/enrollment/' | relative_url }})).

## 갱신 달력


| 대상 | 어디서 받나 | 유효 기간 | 만료되면 |
| --- | --- | --- | --- |
| APNs MDM 푸시 인증서 | Apple Push Certificates Portal | 1년 | 기기를 깨울 수 없다. 명령이 전달되지 않는다 |
| ADE 서버 토큰 (`.p7m`) | ABM의 MDM 서버 설정 | 1년 | 새 기기 배정·등록 설정 변경 불가. 이미 등록된 기기 관리는 계속됨 |
| Apps and Books 콘텐츠 토큰 | ABM의 앱 및 도서 설정 | 1년 | 앱 라이선스 배정·회수 불가 |
| 기기 ID 인증서 | 서버의 SCEP·ACME | 서버가 정함 | 기기가 서버에 인증하지 못한다 |
| 서버 TLS 인증서 | 일반 CA | 일반 TLS와 같음 | 기기가 서버에 접속하지 못한다 |
{: .compare}

### APNs 인증서는 "갱신"만 한다

가장 위험한 것은 APNs MDM 푸시 인증서다. 인증서 안의 **토픽**이 등록된 모든 기기에 기록돼 있기 때문이다.

- **같은 Apple 계정으로, 같은 인증서를 "갱신(Renew)"** 하면 토픽이 유지된다. 기기는 아무것도 모른 채 계속 관리된다.
- 다른 계정으로 새로 만들거나 "새 인증서 생성"을 누르면 토픽이 바뀐다. 서버는 기존 기기에 푸시를 보낼 수 없고, **모든 기기를 다시 등록**해야 한다. ADE 기기라면 초기화가 필요할 수 있다.

그래서 푸시 인증서는 개인 계정이 아니라 퇴사해도 남는 **기관 공용 관리형 Apple 계정**으로 만들고, 그 계정과 만료일을 문서로 남긴다. 만료 30일 전, 7일 전에 알림을 보내도록 서버에 날짜를 저장해 둔다.

### 기기 ID 인증서 갱신

기기 ID 인증서가 만료되면 기기는 서버에 자신을 증명하지 못한다. 서버는 만료 전에 새 인증서를 발급하는 프로파일(SCEP·ACME 페이로드를 담은 등록 프로파일의 갱신본)을 `InstallProfile`로 다시 보내 교체한다. 등록 프로파일은 `PayloadIdentifier`를 같게 유지해야 "교체"로 처리된다. 기존 인증서가 만료된 뒤에는 명령을 받을 수 없으므로, 반드시 **만료 전에** 교체한다.

## 1년 뒤: 갱신인가, 새로 만들기인가


푸시 인증서는 1년짜리다. "같은 계정으로 갱신해야 토픽이 유지된다"는 원칙은 위 [갱신 달력](#갱신-달력)에 적었다. 여기서는 신청 절차 쪽에서 빠진 부분만 더한다.

**갱신에도 새 CSR과 벤더 서명이 필요하다.** Intune 문서의 갱신 순서는 MDM 화면에서 새 CSR을 내려받고, 포털에서 갱신할 인증서를 찾아 **Renew**를 누른 뒤, 그 새 CSR 파일을 올리는 것이다. 처음 발급 때와 같은 서명 사슬을 한 번 더 거친다. 그래서 벤더는 서명 도구를 1년에 한 번 쓰는 일회성 스크립트가 아니라, 고객이 언제든 쓸 수 있는 상시 기능으로 유지해야 한다.

**올리기 전에 토픽을 대조한다.** Jamf의 [갱신 안내](https://support.jamf.com/en/articles/11016634-renew-your-mdm-push-notification-certificate-in-jamf-pro)는 시작 전에 현재 토픽을 적어 두고, 포털에서 인증서의 Subject DN이 그 값과 같은지 확인하며, 불일치 경고가 보이면 즉시 멈추라고 한다. 같은 안내는 포털에 로그인했을 때 "Get started"가 보이면 처음 만든 계정이 아니라는 신호라고 적고 있다. 새 인증서를 만들면 등록된 기기가 서버와 통신하지 못하게 된다는 경고도 있다.

**만료 뒤 유예 기간.** Intune 문서는 인증서가 만료된 뒤 30일 동안 갱신할 수 있는 유예 기간이 있다고 적고 있다. 이 내용은 Apple 문서에서는 확인하지 못했으므로, 유예 기간에 기대지 말고 만료 전에 갱신한다.

예제 5번이 보여 준 판단을 흐름으로 그리면 이렇다.

1. **포털에 처음 만든 Apple 계정으로 로그인했나?**
   - 아니오: "Get started"가 보이면 다른 계정이다. 원래 계정을 찾을 때까지 멈춘다
   - 예: 다음 단계로
2. **목록에서 현재 토픽과 같은 인증서를 찾았나?**
   - 아니오: Create를 누르지 말고 원래 인증서를 먼저 찾는다
   - 예: 그 인증서의 Renew를 누른다
3. **새 CSR을 벤더 서명까지 받아 올렸나?**
   - 아니오: MDM에서 새 CSR을 받아 서명 사슬을 다시 거친다
   - 예: 새 인증서를 내려받는다
4. **새 인증서의 subject UID가 저장된 토픽과 같은가?**
   - 아니오: 서버에 올리지 않는다. 올리면 기존 기기에 푸시가 가지 않는다
   - 예: 서버에 올리고 만료일을 1년 뒤로 기록한다
{: .logic-flow data-title="푸시 인증서 갱신 판단"}

서버 쪽에서도 같은 안전장치를 둘 수 있다. 새 인증서를 받으면 subject의 UID를 저장된 토픽과 비교하고, 다르면 거부하거나 관리자에게 명시적인 확인을 받는다. 예제의 `topic_of()`가 그 비교에 쓸 함수의 최소 형태다.

## 신청 점검표


| 언제 | 누가 | 무엇을 | 어디서 |
| --- | --- | --- | --- |
| 시작 전 | 벤더·자체 MDM 기관 | D-U-N-S 번호, 기관 도메인 웹사이트, 2단계 인증 Apple 계정 준비 | Dun & Bradstreet, 자사 |
| 가입 | 법적 대표 권한자 | Apple Developer Program(또는 Enterprise Program) 기관 가입 | developer.apple.com |
| 가입 후 | Account Holder | MDM Vendor CSR Signing 인증서 요청 | Apple 연락 페이지 |
| 발급 후 | 벤더 | 서명 서버 구축, 벤더 키 격리 | 내부 인프라 |
| 고객마다 | 고객 서버 → 벤더 → 고객 관리자 | CSR 생성, 서명, 포털 업로드, 인증서 등록 | identity.apple.com/pushcert |
| ADE를 쓸 때 | 고객 관리자 | 서버 공개 키 업로드, 서버 토큰 받기, 기기 배정 | ABM·ASM |
| 매년 | 같은 계정 | 푸시 인증서 Renew, 서버 토큰 교체 | 포털, ABM·ASM |
{: .compare}

## 흔한 실수


| 실수 | 결과 | 바로잡기 |
| --- | --- | --- |
| 벤더가 고객 대신 키와 CSR을 만들어 준다 | 고객의 APNs 개인 키를 벤더가 갖게 된다. Apple 문서가 막으라고 한 상황이다 | CSR은 고객 MDM 인스턴스 안에서 만들고 키는 밖으로 내보내지 않는다 |
| CSR을 `openssl smime -sign`으로 서명한다 | 포털이 요청을 거부한다 | DER CSR에 SHA256WithRSA 원시 서명을 하고 plist 세 키에 넣는다 |
| 체인에 벤더 인증서만 넣는다 | 루트까지 이어지지 않아 거부된다 | 벤더, WWDR G3, Apple 루트를 모두 넣는다 |
| PEM 줄 길이를 손으로 편집한다 | 64자 규칙이 깨진다 | 라이브러리가 만든 PEM을 그대로 쓰고 `openssl verify`로 확인한다 |
| 서명 뒤 CSR을 다시 인코딩한다 | 바이트가 바뀌어 서명 검증이 실패한다 | 서명한 DER 바이트를 그대로 Base64로 넣는다 |
| 여러 고객에 푸시 인증서 하나를 쓴다 | 고객끼리 기기 토큰이 섞이고 따로 관리할 수 없다 | 고객마다 별도 인증서를 받는다 |
| 개인 Apple 계정으로 푸시 인증서를 만든다 | 담당자가 떠나면 갱신할 수 없다 | 기관 공용 관리형 Apple 계정을 쓴다 |
| 갱신할 때 Create를 누른다 | 토픽이 바뀌어 등록된 기기에 푸시가 가지 않는다 | 같은 계정에서 같은 인증서의 Renew를 누르고 토픽을 대조한다 |
| ABM 토큰을 다른 서버로 옮긴다 | 그 서버의 개인 키가 아니라 열리지 않는다 | 서버마다 공개 키를 올리고 토큰을 따로 받는다 |
{: .compare}

## 정리


- 상용 MDM 고객은 개발자 계정이 필요 없다. 벤더와 자체 MDM 기관은 Apple Developer Program 또는 Enterprise Program의 Account Holder로 MDM Vendor CSR Signing 인증서를 요청해야 한다.
- Developer Program 기관 가입은 법인, D-U-N-S 번호, 기관 도메인 웹사이트가 필요하고 연회비는 99 USD다. Enterprise Program은 299 USD에 직원 100명 이상과 별도 심사가 붙는다.
- 벤더 인증서는 "요청이 있을 때 제공"되며, 공개된 절차는 Account Holder가 Apple에 연락하는 것뿐이다.
- 푸시 인증서 사슬은 고객 CSR(SHA-2) → 벤더의 SHA256WithRSA 서명 → `PushCertRequestCSR`·`PushCertCertificateChain`·`PushCertSignature` plist의 Base64 → 포털 업로드 → `.pem` 인증서 순서다. 체인은 루트까지, PEM 줄은 64자다.
- 토픽은 포털이 발급한 인증서의 subject에 들어 있고, 등록 프로파일의 `Topic`과 같아야 한다.
- ADE는 서버 공개 키를 ABM·ASM에 올리고 S/MIME 토큰을 받아 서버 개인 키로 연다. 토큰은 1년짜리다.
- 갱신에도 새 CSR과 벤더 서명이 필요하다. 같은 계정, 같은 인증서의 Renew를 쓰고, 올리기 전에 토픽을 대조한다.
{: .summary}

## 참고


- [Apple: Setting up push notifications for your device management customers](https://developer.apple.com/documentation/devicemanagement/setting-up-push-notifications-for-your-device-management-customers)
- [Apple: Requesting access to an MDM Vendor CSR Signing Certificate](https://developer.apple.com/help/account/certificates/mdm-vendor-csr-signing-certificate)
- [Apple: Certificates overview](https://developer.apple.com/help/account/certificates/certificates-overview)
- [Apple: Program enrollment (기관 가입 조건)](https://developer.apple.com/help/account/membership/program-enrollment/)
- [Apple Developer Enterprise Program 가입](https://developer.apple.com/programs/enterprise/enroll/)
- [Apple Platform Deployment: Configure devices to work with APNs](https://support.apple.com/guide/deployment/dep2de55389a)
- [Apple: Authenticating for Automated Device Enrollment](https://developer.apple.com/documentation/devicemanagement/authenticating-for-automated-device-enrollment)
- [Apple: Examining server tokens](https://developer.apple.com/documentation/devicemanagement/examining-server-tokens)
- [Apple Business: Link to an external device management service](https://support.apple.com/guide/business/link-to-an-external-device-management-service-axm1c1be359d/web)
- [apple/device-management: mdm/profiles/com.apple.mdm.yaml](https://github.com/apple/device-management/blob/release/mdm/profiles/com.apple.mdm.yaml)
- [Apple 개발자 포럼: Vendor-Signed CSR 질문과 답](https://developer.apple.com/forums/thread/799702)
- [Microsoft Intune: Apple MDM 푸시 인증서 만들기와 갱신](https://learn.microsoft.com/en-us/intune/device-enrollment/apple/create-mdm-push-certificate)
- [Jamf: MDM 푸시 인증서 갱신](https://support.jamf.com/en/articles/11016634-renew-your-mdm-push-notification-certificate-in-jamf-pro)
