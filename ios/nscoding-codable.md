---
title: "Codable 데이터 마이그레이션과 NSSecureCoding 객체 복원"
parent: "iOS"
study_group: storage-network
nav_order: 5
permalink: /ios/nscoding-codable/
last_modified_at: 2026-12-31
seo:
  type: BlogPosting
date: 2026-11-01
description: "누락 키·null·타입 오류를 구분하는 Codable 마이그레이션과 버전 거부, NSSecureCoding 허용 클래스·공유 참조, 파일 저장의 경계를 실행합니다."
first_written: 2026-11-01
last_modified_date: 2026-12-31
tags: [iOS, Swift, Objective-C, NSCoding, Codable]
---

# Codable 데이터 마이그레이션과 NSSecureCoding 객체 복원
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/afb89c72-6a89-4bac-9088-1c038c363783/artifact/83d2b6a8-376a-46a9-89b0-3c4265f56982" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 19분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

{: .note }
2021년 4월에 쓰다 만 초안을 2026년 11월에 새로 써서 처음 공개했다.

앱 업데이트 후 어제 저장한 프로필이 읽히지 않는다. 새 모델에 `nickname = ""`을 적었으니 예전 파일도 읽힐 것 같지만, 자동 합성된 `Decodable`은 빠진 키를 그 기본값으로 채워 주지 않는다. 저장 데이터의 수명은 앱 객체의 수명보다 길다. 타입 선언을 바꾸는 일과 이전 데이터를 새 타입으로 읽는 일은 별도로 설계해야 한다.

`Codable`과 `NSSecureCoding`은 모두 바이트를 객체나 값으로 복원하지만 복원하는 계약이 다르다. Codable은 외부 표현의 키와 Swift 값을 연결하고, keyed archive는 클래스와 객체 참조 관계를 복원한다. 이 글은 두 형식을 비교한 뒤 오래된 JSON을 읽는 마이그레이션과 공유 객체의 복원을 직접 실행한다.

- **Codable** 외부 표현의 키와 Swift 값을 연결한다. 클래스 두 개를 JSON으로 직렬화해도 `===` 관계는 자동 보존되지 않는다
- **NSSecureCoding** keyed archive가 클래스와 객체 참조 관계를 복원한다. 디코더에서 읽는 클래스도 제한해야 한다
{: .card-grid}

## 실행할 수 있는 독립 예제

[전체 소스 다운로드](/assets/examples/ios/serialization.zip)를 풀고 실행한다. Swift 6.4.2, macOS에서 검증했다. JSON 예제와 아카이브 예제의 타입 이름을 다르게 정했으므로 한 파일로 실행할 수 있다. `unarchivedObject(ofClasses:from:)`는 iOS 11 이상 API다. iOS 시뮬레이터와 실제 기기에서는 실행하지 않았다.

```bash
swift -swift-version 6 SerializationLab.swift
```

실습은 임시 디렉터리에 파일을 쓰고 마지막에 지운다. 실제 사용자 저장 데이터나 Keychain은 읽지 않는다.

## 프로퍼티 기본값은 마이그레이션 규칙이 아니다

```swift
struct DefaultDoesNotMigrate: Decodable {
    var name: String
    var nickname: String = ""
}
```

이 타입으로 `{"name":"yep"}`을 디코딩하면 `keyNotFound`가 발생하고 키는 `nickname`이다. `nickname`이 CodingKeys에 포함되는 저장 프로퍼티인 한, 선언 위치의 기본값이 곧 누락 키의 대체값이 되지는 않는다. 반대로 CodingKeys에서 아예 제외한 프로퍼티에 기본값을 주는 것은 별도의 합성 규칙이다.

따라서 필드를 추가할 때는 데이터 형식의 계약을 먼저 정한다. 키가 없으면 기본값을 사용할지, `null`도 기본값으로 취급할지, 잘못된 타입은 거부할지를 결정해야 한다. 서버 응답과 디스크 파일이 동일한 정책을 가져야 하는 것도 아니다.

| 입력 | 이번 예제의 의미 | 처리 |
| --- | --- | --- |
| `nickname` 키 없음 | 예전 버전의 데이터 | 빈 문자열로 보완 |
| `nickname: null` | 명시적으로 null을 넣은 데이터 | 거부 |
| `nickname: 3` | 계약에 없는 숫자 | 거부 |
| 모르는 추가 키 | 현재 모델이 사용하지 않는 필드 | JSONDecoder의 keyed decoding에서 무시 |
| 지원하지 않는 버전 | 해석 규칙을 알 수 없는 파일 | 거부 |
{: .compare}

알 수 없는 필드를 무시하는 것과 알 수 없는 **버전 전체**를 받아들이는 것은 다르다. 미래 버전에서 기존 필드의 의미가 바뀔 수 있으므로 버전별 해석을 명시했다.

## 읽기는 이전 형식까지, 쓰기는 현재 형식 하나로

이전 파일은 `name` 키만 가진다. 현재 형식은 `version: 2`, `displayName`, `nickname`을 저장한다. 버전이 없는 예전 파일은 버전 1로 읽고, 쓰기는 항상 버전 2로 한다. 성공적으로 읽은 데이터를 다시 저장하면 표현이 현재 형식으로 모인다.

```swift
struct Profile: Codable, Equatable {
    let name: String
    let nickname: String
    private enum CodingKeys: String, CodingKey { case version, name, displayName, nickname }

    init(from decoder: any Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        let version = try c.decodeIfPresent(Int.self, forKey: .version) ?? 1
        guard (1...2).contains(version) else {
            throw DecodingError.dataCorruptedError(forKey: .version, in: c,
                                                   debugDescription: "Unsupported profile version")
        }
        name = try c.decode(String.self, forKey: version == 1 ? .name : .displayName)
        nickname = c.contains(.nickname) ? try c.decode(String.self, forKey: .nickname) : ""
        guard !name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            throw DecodingError.dataCorruptedError(forKey: .displayName, in: c,
                                                   debugDescription: "Empty profile name")
        }
    }

    func encode(to encoder: any Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(2, forKey: .version)
        try c.encode(name, forKey: .displayName)
        try c.encode(nickname, forKey: .nickname)
    }
}
```

`decodeIfPresent`는 키가 없거나 값이 `null`이면 `nil`을 반환한다. 위 코드는 버전 필드에서는 둘 다 레거시 버전 1로 해석한다. `nickname`에서는 더 엄격하게 `contains`로 누락을 구분하고, 키가 있으면 `decode(String.self, ...)`로 읽어 null과 타입 오류를 거부한다. 서로 다른 정책을 의도적으로 코드에 드러냈다.

`init(from:)`이 파일을 거부하는 곳은 지원하지 않는 버전, `nickname`의 null·타입 오류, 공백뿐인 이름 세 군데다.

1. **버전 읽기** `version`이 없거나 `null`이면 버전 1로 본다
2. **버전이 1이나 2인가?**
   - 아니오: `Unsupported profile version`으로 거부한다
   - 예: 버전 1은 `name`, 버전 2는 `displayName` 키에서 이름을 읽는다
3. **`nickname` 키가 있나?**
   - 아니오: 예전 버전의 데이터로 보고 빈 문자열로 보완한다
   - 예: `decode(String.self, ...)`로 읽는다. null과 타입 오류는 거부한다
4. **이름에 공백 말고 글자가 있나?**
   - 아니오: `Empty profile name`으로 거부한다
   - 예: 프로필을 만든다
5. **다시 저장** `encode(to:)`는 항상 `version: 2`, `displayName`, `nickname`으로 쓴다
{: .logic-flow data-title="Profile이 이전 형식을 읽고 현재 형식으로 쓰는 흐름"}

`try?`로 디코딩 실패 전체를 기본값으로 바꾸면 타입 오류까지 정상 데이터처럼 저장할 수 있다. 이 예제는 오류를 호출자에게 돌려준다. 디스크 파일이라면 기존 파일을 보존하고 사용자에게 복구 선택지를 제공할 수 있다. 서버 응답이라면 데이터 계약 위반으로 기록하되 응답 본문에 포함된 민감정보를 그대로 로그에 남기지 않는다.

이름이 공백뿐인 경우도 거부한다. 다만 DTO의 파싱과 도메인 검증은 프로젝트에 따라 분리할 수 있다. JSON 구조를 읽을 수 있다는 사실과 가입 가능한 사용자 이름이라는 사실을 같은 검증으로 취급하면 안 된다.

## Codable은 JSON 전용 저장 기능이 아니다

`Codable`은 `Encodable & Decodable`의 별칭이다. `JSONEncoder`, `PropertyListEncoder`처럼 실제 Encoder가 바이트 형식을 정한다. `encode(to:)`는 그 형식에 값을 기록하고, 파일 쓰기는 별도 단계다.

이 모델의 인코더는 `sortedKeys`를 사용해 출력 비교를 쉽게 했다. 이것을 전자서명용 표준 JSON 정규화라고 취급하지 않는다. 서명이나 콘텐츠 해시가 필요하다면 문자열 이스케이프, 숫자 표현과 키 순서를 포함하는 별도의 정규화 규칙이 필요하다.

JSON으로 클래스 두 개를 직렬화한다고 Swift의 `===` 관계가 자동 보존되지는 않는다. 외부 JSON에서 공유 객체를 표현하려면 ID와 참조를 데이터 계약에 포함하고 복원 시 연결해야 한다. 실제 그래프를 다루는 keyed archive와의 차이가 여기에 있다.

## NSSecureCoding은 복원할 클래스를 제한한다

아래 클래스는 이름을 저장하고 복원한다. 인코딩과 디코딩이 같은 키를 쓰고, 문자열을 읽을 때 허용 클래스를 지정한다.

```swift
final class ArchivedPerson: NSObject, NSSecureCoding {
    static var supportsSecureCoding: Bool { true }
    let name: String
    init(name: String) { self.name = name; super.init() }
    required init?(coder: NSCoder) {
        guard let name = coder.decodeObject(of: NSString.self, forKey: "name") else { return nil }
        self.name = name as String
        super.init()
    }
    func encode(with coder: NSCoder) { coder.encode(name as NSString, forKey: "name") }
}
```

복원 진입점에서는 배열, 배열 원소, 그 안의 문자열까지 허용 범위를 적는다.

```swift
let person = ArchivedPerson(name: "yep")
let archive = try NSKeyedArchiver.archivedData(withRootObject: [person, person],
                                             requiringSecureCoding: true)
enum ArchiveError: Error { case rootType }
guard let restored = try NSKeyedUnarchiver.unarchivedObject(
    ofClasses: [NSArray.self, ArchivedPerson.self, NSString.self], from: archive
) as? [ArchivedPerson] else { throw ArchiveError.rootType }
precondition(restored.count == 2 && restored[0] === restored[1])
print("archive shared identity=\(restored[0] === restored[1])")
```

같은 `ArchivedPerson`을 배열에 두 번 넣었다. 복원 뒤에도 두 원소는 같은 객체였고 `===`가 `true`였다. keyed archive가 같은 그래프 안의 공유 참조를 보존한 사례다. 구조체 값 두 개를 복원한 것과 다른 보장이다.

`supportsSecureCoding`을 선언하는 것만으로 안전한 복원이 완성되지는 않는다. 디코더에서 읽는 클래스도 제한해야 한다. 이 제한은 예상하지 못한 클래스의 객체가 만들어지는 위험을 줄이지만, 파일의 작성자를 인증하거나 내용이 업무적으로 유효함을 증명하지는 않는다. 큰 배열, 큰 문자열이나 깊은 그래프의 자원 비용도 별도 문제다. 이 실험은 악성 입력의 전체 집합에 대한 안전성 검증이 아니다.

Swift 클래스 이름과 모듈 구성도 아카이브 호환성에 영향을 줄 수 있다. 오래 보존하거나 다른 언어와 교환해야 할 데이터라면 객체 구현의 이름보다 명시적인 스키마와 식별자를 가진 표현을 검토한다. 기존 Cocoa API가 NSCoder를 요구하는 경우에는 그 복원 규칙을 따라야 한다.

## 원자적 파일 쓰기의 보장 범위를 구분한다

```swift
let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
defer { try? FileManager.default.removeItem(at: folder) }
let file = folder.appendingPathComponent("profile.json")
try current.write(to: file, options: .atomic)
let loaded = try JSONDecoder().decode(Profile.self, from: Data(contentsOf: file))
precondition(loaded == migrated)
print("atomic file roundtrip=ok")
```

`.atomic`으로 임시 파일을 거쳐 대상 파일을 교체하고, 다시 읽어 값이 같은지 확인했다. 이 선택은 파일을 반쯤 덮어쓰는 상황을 줄이기 위한 것이다. 여러 Task의 읽기·수정·쓰기를 하나의 트랜잭션으로 만드는 옵션은 아니다.

두 작업이 같은 이전 파일을 읽고 각자 수정해 쓰면, 파일 하나하나는 완전해도 마지막 쓰기가 앞선 변경을 덮을 수 있다. 한 프로세스에서는 파일 접근을 담당하는 actor 등으로 수정 작업 전체를 직렬화할 수 있다. 앱과 확장 프로그램처럼 여러 프로세스가 공유하는 파일은 별도 조정이 필요하다. 디스크 공간 부족, 파일 보호 상태와 쓰기 실패도 호출자가 처리해야 한다.

암호화·접근 권한·백업·동시성은 Codable이 해결하는 기능이 아니다. 비밀 토큰을 JSON으로 인코딩했다고 보호된 저장소가 되는 것은 아니다.

## 실제 결과와 적용 기준

```text
synthesized missing=nickname
migrated={"displayName":"yep","nickname":"","version":2}
rejected=null
rejected=wrong type
rejected=future version
rejected=empty name
archive shared identity=true
atomic file roundtrip=ok
```

독립적으로 바뀌는 서버 API에는 Codable DTO와 명시적인 오류 처리가 적합하다. 기존 Objective-C 객체 그래프를 복원하거나 Cocoa가 NSCoder를 요구한다면 NSSecureCoding을 검토한다. 장기 보관 파일은 어느 쪽이든 이전 버전 fixture를 남기고 읽기 호환성을 확인해야 한다.

이 예제는 이전 버전 읽기, 현재 버전 재인코딩, null·타입·버전·도메인 오류 거부, 공유 참조와 임시 파일 왕복을 검증했다. 앱 강제 종료나 전원 손실 중 파일 내구성을 검증한 실험은 아니다.

서버 응답의 DTO와 실제 요청 처리는 [Alamofire 네트워킹]({{ '/ios/urlsession/' | relative_url }})에서 이어서 볼 수 있다.

## 참고

- [Apple: Encoding and Decoding Custom Types](https://developer.apple.com/documentation/foundation/encoding-and-decoding-custom-types)
- [Apple: NSSecureCoding](https://developer.apple.com/documentation/foundation/nssecurecoding)
- [Apple: NSKeyedUnarchiver](https://developer.apple.com/documentation/foundation/nskeyedunarchiver)
- [Apple: Data.WritingOptions.atomic](https://developer.apple.com/documentation/foundation/nsdata/writingoptions/atomic)
