---
title: "KVC와 KVO의 실행 경계: 값 검증·변경 알림·관찰 해제"
parent: "iOS"
study_group: storage-network
nav_order: 9
permalink: /ios/kvc-kvo/
last_modified_at: 2026-12-04
seo:
  type: BlogPosting
date: 2026-11-01
description: "Objective-C 실행 예제로 KVC 스칼라 변환·예외·명시적 validation과 KVO 초기 알림·setter·직접 ivar 변경·중복 해제를 비교합니다."
first_written: 2026-11-01
last_modified_date: 2026-12-04
tags: [iOS, Objective-C, KVC, KVO]
---

# KVC와 KVO의 실행 경계: 값 검증·변경 알림·관찰 해제
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/afb89c72-6a89-4bac-9088-1c038c363783/artifact/49b88963-7add-4184-a41b-17aa50b8b0b1" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 29분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

{: .note }
2021년 4월에 처음 쓴 글을 2026년 11월에 새로 썼다. 지금 본문은 2026년에 다시 쓴 내용이다.

`setValue:forKey:`로 값을 넣으면 유효성 검사와 변경 알림도 모두 처리될까? 두 기능은 같은 계약이 아니다. 이 실험에서는 나이 -1을 KVC로 넣는 데 성공하지만, 명시적인 validation은 실패한다. 이름의 ivar를 직접 바꾸면 값은 달라져도 관찰 알림은 오지 않는다.

KVC(Key-Value Coding)는 문자열 키로 객체의 값을 읽고 쓰는 접근 규약이다. KVO(Key-Value Observing)는 관찰 가능한 변경을 알려 주는 규약이다. 값을 찾는 방법, 값의 업무적 유효성, 변경을 알리는 경로와 구독의 수명을 구분해야 오래된 Cocoa 코드를 안정적으로 유지할 수 있다.

- **KVC** 문자열 키로 객체의 값을 읽고 쓰는 접근 규약. 나이 -1을 넣는 데 성공한다
- **validation** 명시적으로 호출해야 하는 검사. 같은 -1을 거절한다
- **KVO** 관찰 가능한 변경을 알려 주는 규약. ivar를 직접 바꾸면 알림이 오지 않는다
{: .card-grid}

## 모델과 관찰자가 포함된 한 파일을 실행한다

[전체 소스 다운로드](/assets/examples/ios/kvc-observation.zip)를 풀고 실행한다. Xcode 27.2의 Apple Clang과 macOS Foundation에서 확인했다. iOS 실기기나 Swift Observation을 검증한 결과는 아니다. 외부 패키지는 없다.

```bash
xcrun clang -fobjc-arc -framework Foundation KVCLab.m -o /tmp/KVCLab
/tmp/KVCLab
```

`LabPerson`은 NSObject를 상속한 Objective-C 객체다. name은 NSString, age는 NSInteger다. 관찰자는 별도 객체로 만들고, 등록과 해제를 같은 소유자가 관리한다. 코드는 한 동기 실행 흐름에서 다루며 다중 스레드 수명 조정은 구현하지 않는다.

## 문자열 접근은 정적 타입 접근과 다르다

프로퍼티 접근 `person.age`는 컴파일러가 선언을 확인할 수 있다. KVC의 문자열 `age`는 실행할 때 접근자 규칙에 따라 해석한다. 기본 KVC는 비객체 스칼라를 NSNumber 같은 객체로 감싸거나 풀어 다룬다. 예제에서 @21을 넣고 읽은 결과도 @21과 같았다.

존재하지 않는 `notAProperty`를 읽으면 기본 구현은 NSUndefinedKeyException을 발생시켰다. `nil`을 NSInteger인 age에 넣는 경우도 기본 setNilValueForKey 경로에서 NSInvalidArgumentException이었다. 객체 프로퍼티의 nil 허용 여부와 스칼라 nil 처리를 하나로 보지 않는다.

예외와 NSError 반환은 같은 오류 전달 방식이 아니다. 아래 파일의 @try/@catch는 Foundation의 계약을 관찰하는 실습이다. 제품에서는 외부 JSON의 임의 키를 그대로 KVC에 넘기고 예외로 흐름을 제어하기보다, 허용된 입력 키를 명시적인 DTO나 변경 명령에 대응시키는 편이 실패 범위를 정하기 쉽다.

## validateAge를 구현해도 setter가 자동으로 호출하지 않는다

```objc
@implementation LabPerson
- (void)writeNameIvar:(NSString *)name { _name = [name copy]; }
- (BOOL)validateAge:(id *)value error:(NSError **)error {
    if (![*value isKindOfClass:NSNumber.class] || [*value integerValue] < 0 || [*value integerValue] > 150) {
        if (error) *error = [NSError errorWithDomain:@"KVCLab" code:1 userInfo:nil];
        return NO;
    }
    return YES;
}
@end
```

`validateAge:error:`는 KVC의 명명 규칙을 따른 검사 메서드다. 여기서는 NSNumber와 나이 범위를 확인하는 단순 실습이다. 이것을 구현했다고 모든 프로퍼티 쓰기가 이 검사를 반드시 통과하는 것은 아니다.

```objc
[person setValue:@(-1) forKey:@"age"];
NSCAssert(person.age == -1, @"setter unexpectedly invoked KVC validation");
id candidate = @(-1);
NSError *error = nil;
BOOL valid = [person validateValue:&candidate forKey:@"age" error:&error];
NSCAssert(!valid && error != nil, @"invalid age was accepted");
puts("setValue accepted -1; explicit validateValue rejected -1=ok");
```

첫 대입 뒤 age는 실제로 -1이 됐다. 그다음 validateValue를 명시적으로 호출하자 실패와 NSError를 받았다. 따라서 객체의 불변 조건을 모든 호출 경로에서 강제해야 한다면 setter나 별도 도메인 변경 API에도 그 규칙을 설계해야 한다. KVC validation만으로 이미 잘못 저장된 값을 자동 복구한다고 가정하지 않는다.

## KVO 등록은 초기 콜백 시점부터 준비한다

관찰자는 다음 순서로 초기화한다. 대상을 보관하고 해제 상태를 설정한 뒤 관찰을 등록한다.

```objc
- (instancetype)initWithPerson:(LabPerson *)person {
    self = [super init];
    if (self) {
        _person = person;
        _observing = YES;
        [_person addObserver:self forKeyPath:@"name"
                     options:NSKeyValueObservingOptionInitial | NSKeyValueObservingOptionNew
                     context:NameObservationContext];
    }
    return self;
}
```

`NSKeyValueObservingOptionInitial`은 addObserver가 반환하기 전에 초기 알림을 전달한다. 콜백에 필요한 상태를 등록 뒤에 설정하면 초기 알림이 그 준비보다 먼저 들어올 수 있다. 이 예제는 초기화 시 count가 1인지 검사한다. 이것은 프로퍼티를 새 값으로 바꾼 이벤트와는 다르다.

context는 상속 계층이나 여러 관찰에서 자신이 등록한 알림인지 구분하기 위한 포인터다. 이 파일은 정적 변수의 주소를 고유한 context로 사용한다. 알 수 없는 context는 상위 구현에 전달한다. 문자열 키가 같다는 사실만으로 알림의 소유자를 결정하지 않는다.

## setter 알림과 직접 ivar 변경을 비교한다

관찰을 시작한 뒤 KVC로 name을 바꾸면 자동 변경 알림을 받았고 count는 2였다. 다음에는 `writeNameIvar:`를 호출해 `_name`에 직접 대입했다. getter로 읽는 값은 바뀌었지만 count는 여전히 2였다. 이 직접 ivar 쓰기는 setter를 거치지 않아 실험의 자동 알림을 발생시키지 않았다.

1. **등록** `NSKeyValueObservingOptionInitial`로 addObserver가 반환하기 전에 초기 알림이 온다. count는 1이다
2. **name 변경** KVC로 바꾸거나 `_name`에 직접 대입한다
3. **setter를 거쳤나?**
   - 예: 자동 변경 알림을 받는다. count는 2가 된다
   - 아니오: getter로 읽는 값은 바뀌지만 알림이 없어 count는 2 그대로다
4. **해제 뒤** stop 이후 setter로 다시 바꿔도 콜백은 늘지 않는다
{: .logic-flow data-title="name 변경이 KVO 콜백으로 이어지는 흐름"}

커스텀 수동 알림이나 종속 키 구성은 별도 규약이다. 임의의 Apple 프레임워크 프로퍼티가 모두 KVO를 지원한다고 가정하지 않는다. API에 문서화된 관찰 지원을 확인해야 한다. Swift의 일반 프로퍼티나 @Observable 모델도 자동으로 Objective-C KVO 계약을 갖는 것은 아니다.

KVO는 값을 바꾸는 동작 자체를 유효한 업무 명령으로 승인하는 기능이 아니다. 알림이 왔다는 사실과 유효성 검사를 통과했다는 사실은 독립적이다. 앞의 age=-1 예제가 이 둘을 혼동하지 않게 한다.

## 등록 해제는 한 번만, 명시적인 소유자에게 둔다

```objc
- (void)stop {
    if (!_observing) return;
    _observing = NO;
    [_person removeObserver:self forKeyPath:@"name" context:NameObservationContext];
}
- (void)dealloc { [self stop]; }
```

stop은 등록 상태를 먼저 바꾸고 같은 대상·키·context로 해제한다. 두 번 호출해도 두 번째는 아무 작업을 하지 않는다. dealloc에서도 정리 경로를 연결하지만, 필요한 시점에 명시적으로 stop하는 방법을 제공한다. 대상 객체를 강하게 보관해 해제할 때 존재하도록 한 소유권도 전체 소스에서 확인할 수 있다.

1. **호출** 필요한 시점에 `stop`을 부르거나 `dealloc`이 `stop`을 부른다
2. **아직 관찰 중인가?** `_observing`을 확인한다
   - 아니오: 아무 작업을 하지 않고 돌아간다
   - 예: 다음 단계로
3. **상태 먼저 바꾸기** `_observing = NO`
4. **해제** 같은 대상·키·context로 `removeObserver`를 호출한다
{: .logic-flow data-title="stop이 관찰을 한 번만 해제하는 흐름"}

그 뒤 setter로 name을 다시 바꿨고 콜백은 늘지 않았다. 이 결과는 같은 실행 흐름에서의 해제를 확인한다. 이미 다른 스레드에서 실행 중인 콜백의 철회, 등록·해제 경합이나 재진입까지 안전하게 처리하는 구독 시스템이라고 주장하지 않는다. 실제 UI 소유자는 실행 큐와 해제 시점을 함께 제한해야 한다.

## 실제 실행 결과와 적용 기준

```text
KVC scalar read/write: NSNumber <-> NSInteger=ok
unknown KVC key=NSUndefinedKeyException
nil for scalar age=NSInvalidArgumentException
setValue accepted -1; explicit validateValue rejected -1=ok
KVO initial + KVC setter change: callbacks=2
direct ivar write changed name; callbacks still=2
stop twice + later setter: callbacks still=2
```

기존 Objective-C·Cocoa의 문자열 접근과 관찰 계약을 유지해야 한다면 KVC와 KVO의 지원 조건을 확인한다. 새 Swift 코드에서 정적 타입의 프로퍼티 접근이나 [관찰 가능한 MVVM 모델](/swift/mvvm-swift/)로 목적을 표현할 수 있다면, 문자열 키와 Objective-C 예외를 추가할 필요가 있는지 먼저 판단한다.

이 글이 확인한 것은 값 접근, 명시적 validation, 알림 경로와 해제다. 여러 관찰자를 위한 취소 토큰·전달 순서·재진입 설계는 [클로저 바인딩과 구독 수명](/swift/data-binding/)에서 별도로 다룬다.

## 참고

- [Apple KVC: Adding Validation](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/KeyValueCoding/Validation.html)
- [Apple KVO: Compliance와 자동 알림](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/KeyValueObserving/Articles/KVOCompliance.html)
- [Apple KVO: 초기 알림·context·등록 해제](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/KeyValueObserving/Articles/KVOBasics.html)
