---
title: "Core Data의 원리와 Swift·Objective-C 구현"
description: "Core Data의 컨텍스트와 저장 흐름을 설명하고 Swift·Objective-C 구현, 관계, 백그라운드 작업, 병합과 마이그레이션을 함께 살펴봅니다."
parent: "iOS"
study_group: storage-network
nav_order: 6
permalink: /ios/core-data-swift/
redirect_from:
  - /ios/core-data/
last_modified_at: 2026-12-02
seo:
  type: BlogPosting
date: 2026-11-16
first_written: 2026-11-16
last_modified_date: 2026-12-02
tags: [iOS, Swift, Objective-C, Core-Data]
---

# Core Data의 원리와 Swift·Objective-C 구현
{: .no_toc }

<p class="article-listen"><a href="https://notebook.google.com/notebook/afb89c72-6a89-4bac-9088-1c038c363783/artifact/27fb5c77-4ba9-4ebc-9b0f-d075bd0b8e58" target="_blank" rel="noopener">NotebookLM에서 대화로 듣기</a> <span>약 30분 · AI가 만든 오디오 · 비공개라 아직 열 수 없음</span></p>

{% include article-toc.md %}

Core Data는 앱의 객체와 객체 사이 관계를 관리하고, 변경 내용을 추적해 저장소에 보관하는 Apple 프레임워크다. SQLite를 사용할 수 있지만 **SQLite를 Swift 객체로 바꿔 주는 단순 ORM**(Object-Relational Mapping, 테이블의 행을 객체로 바꿔 주는 도구)으로만 이해하면 중요한 기능을 놓친다.

Core Data가 제공하는 대표 기능은 다음과 같다.

- 객체 생성·조회·수정·삭제
- 객체 사이의 일대일·일대다 관계 관리
- 변경 추적과 저장
- Undo/Redo
- 메모리를 아끼기 위한 faulting(값이 실제로 필요할 때까지 불러오기를 미루는 것)
- 검증과 제약 조건
- 백그라운드 컨텍스트
- 데이터 모델 버전과 마이그레이션
- CloudKit 연동을 위한 컨테이너

## 처음에는 저장과 다시 읽기부터

먼저 할 일 하나를 저장하고 앱을 다시 열어 조회하는 흐름만 완성해 보자. 관계, batch 처리, CloudKit 같은 기능은 이 기본 흐름이 동작한 뒤에 추가해도 된다.

본문의 CRUD 예제는 데이터 모델 편집기에서 `TaskItem`을 만들고 저장소 로드가 끝났다고 가정한다. 이후 `Project` 관계 예제를 따라 할 때는 해당 엔티티와 inverse 관계(반대 방향 관계. `Project.tasks`가 있으면 `TaskItem.project`)도 모델에 추가해야 한다. 각 코드 조각이 요구하는 준비 상태를 확인하고 진행하자.

## 가장 먼저 이해할 그림

```text
앱 화면과 비즈니스 로직
          ↓
NSManagedObjectContext  ← 객체를 올려 두고 편집하는 작업 공간
          ↓
NSPersistentStoreCoordinator ← 모델과 저장소를 연결하는 조정자
          ↓
SQLite / In-Memory / Binary 등의 저장소

NSManagedObjectModel ← 엔티티·속성·관계 설계도
NSPersistentContainer ← 위 구성 요소를 편리하게 만들어 주는 상자
```

처음에는 `NSPersistentContainer`, `viewContext`, `NSManagedObject` 세 가지부터 이해하면 된다.

## 핵심 클래스 한눈에 보기

| 클래스 | 쉬운 설명 | 주로 하는 일 |
| --- | --- | --- |
| `NSPersistentContainer` | Core Data 스택 조립 상자 | 모델·컨텍스트·저장소 연결 |
| `NSManagedObjectModel` | 데이터 설계도 | 엔티티·속성·관계 정의 |
| `NSPersistentStoreDescription` | 저장소 설정서 | 위치, 타입, 마이그레이션 옵션 |
| `NSPersistentStoreCoordinator` | 저장소 조정자 | 모델과 실제 저장소 연결 |
| `NSManagedObjectContext` | 객체 작업 공간 | 조회, 변경 추적, 저장, 취소 |
| `NSManagedObject` | 관리되는 데이터 객체 | 엔티티의 실제 인스턴스 |
| `NSEntityDescription` | 엔티티 메타데이터 | 새 객체 생성, 엔티티 정보 조회 |
| `NSFetchRequest` | 조회 요청서 | 필터, 정렬, 개수, 가져올 범위 정의 |
| `NSFetchedResultsController` | 목록 변경 관찰자 | 조회 결과와 UIKit 목록 연결 |
| `NSManagedObjectID` | 객체의 안전한 식별자 | 컨텍스트·큐 사이에서 객체 식별 |
{: .compare}

## 데이터 모델 만들기

Xcode에서 `.xcdatamodeld` 파일을 열고 Entity를 추가한다. 예제로 `TaskItem`을 만든다.

| 이름 | 타입 | Optional | 설명 |
| --- | --- | --- | --- |
| `id` | UUID | No | 앱에서 사용하는 식별자 |
| `title` | String | No | 할 일 제목 |
| `isDone` | Boolean | No | 완료 여부 |
| `createdAt` | Date | No | 생성 시각 |

Entity의 Codegen을 `Class Definition`으로 두면 Xcode가 `NSManagedObject` 하위 클래스를 자동 생성한다. 직접 파일을 생성할 때는 Codegen을 `Manual/None`으로 맞춰 중복 클래스가 생기지 않게 한다.

다음은 `Manual/None`을 선택했을 때 직접 선언할 최소 클래스다. `Class Definition`이면 같은 이름의 클래스를 추가하지 않는다. 파일 맨 위에는 `import CoreData`가 필요하다.

```swift
@objc(TaskItem)
public class TaskItem: NSManagedObject {}

extension TaskItem {
    @nonobjc public class func fetchRequest() -> NSFetchRequest<TaskItem> {
        NSFetchRequest<TaskItem>(entityName: "TaskItem")
    }

    @NSManaged public var id: UUID
    @NSManaged public var title: String
    @NSManaged public var isDone: Bool
    @NSManaged public var createdAt: Date
}
```

`@NSManaged` 프로퍼티의 실제 저장과 변경 추적은 Core Data 런타임이 담당한다.

## NSPersistentContainer: 스택 만들기

모델 파일 이름이 `AppData.xcdatamodeld`라면 컨테이너 이름도 `AppData`로 맞춘다.

```swift
import CoreData

@MainActor
final class CoreDataStack {
    static let shared = CoreDataStack()

    let container: NSPersistentContainer

    init(inMemory: Bool = false) {
        container = NSPersistentContainer(name: "AppData")

        if inMemory {
            let description = NSPersistentStoreDescription()
            description.type = NSInMemoryStoreType
            container.persistentStoreDescriptions = [description]
        }

        container.loadPersistentStores { description, error in
            if let error {
                assertionFailure("Core Data 저장소 로드 실패: \(error)")
            }
        }

        container.viewContext.automaticallyMergesChangesFromParent = true
        container.viewContext.mergePolicy = NSMergePolicy(
            merge: .mergeByPropertyObjectTrumpMergePolicyType
        )
    }
}
```

Swift 6 모드에서는 위처럼 `NSMergePolicy` 인스턴스를 구성한다. 구형 SDK의 전역 `NSMergeByPropertyObjectTrumpMergePolicy` 변수는 공유 가변 전역으로 진단될 수 있다. 스택의 UI 접근은 `@MainActor`로 한정하고, 백그라운드 컨텍스트는 해당 `perform` 블록 안에서만 사용한다.

### `loadPersistentStores`는 무엇을 할까

데이터 모델과 실제 저장소를 연결한다. SQLite 파일이 필요하면 만들고, 기존 저장소가 현재 모델과 호환되는지도 확인한다. 이 작업이 끝나기 전에 컨텍스트를 사용해 앱의 초기 데이터를 읽지 않도록 초기화 순서를 관리한다.

실제 앱에서 오류를 무조건 무시하거나 저장소 파일을 삭제해 다시 만드는 것은 사용자 데이터 손실로 이어질 수 있다. 개발 중 오류와 운영 복구 정책을 구분한다.

## NSManagedObjectContext: 가장 중요한 작업 공간

컨텍스트는 단순한 DB 연결이 아니다. 불러온 객체를 기억하고, 변경을 추적하고, 저장 전 검증하며, Undo와 충돌 해결을 담당하는 **객체 그래프 작업 공간**이다.

```swift
let context = CoreDataStack.shared.container.viewContext
```

`viewContext`는 메인 큐용 컨텍스트다. 화면에 표시할 객체를 다룰 때 사용한다.

### 저장 전과 저장 후

```swift
task.title = "Core Data 공부"

print(context.hasChanges) // true

try context.save()

print(context.hasChanges) // false
```

프로퍼티를 바꾸는 순간 SQLite에 바로 쓰는 것이 아니다. 컨텍스트 안에서 변경을 추적하고 `save()`할 때 영구 저장소로 보낸다.

## Create: 새 객체 저장하기

```swift
func createTask(title: String, in context: NSManagedObjectContext) throws {
    let task = TaskItem(context: context)
    task.id = UUID()
    task.title = title
    task.isDone = false
    task.createdAt = Date()

    try context.save()
}
```

`TaskItem(context:)`를 호출하면 객체가 해당 컨텍스트에 삽입된 상태가 된다. 필수 속성을 채우지 않으면 저장 시 검증 오류가 날 수 있다.

`context`는 편집 작업 공간, `TaskItem`은 그 공간에 등록한 데이터 한 건이다. `UUID()`는 새 식별값을 만들고 `Date()`는 현재 시각을 만든다. `try context.save()`는 지금까지 쌓인 변경을 저장하며, 실패하면 호출한 쪽으로 오류를 전달한다.

함수를 호출한 뒤 앱을 종료하고 다시 조회해 보자. 조회 결과가 없다면 저장 오류를 무시하지 않았는지, 같은 저장소를 열었는지, 검색 조건으로 제외된 것은 아닌지 순서대로 확인한다.

여러 객체를 한 번에 만들 때마다 `save()`하지 말고 의미 있는 작업 단위가 끝났을 때 저장한다. 하지만 너무 많은 변경을 한 컨텍스트에 오래 쌓으면 메모리가 커질 수 있다.

## Read: 조회하기

```swift
func fetchTasks(in context: NSManagedObjectContext) throws -> [TaskItem] {
    let request = TaskItem.fetchRequest()

    request.predicate = NSPredicate(format: "isDone == NO")
    request.sortDescriptors = [
        NSSortDescriptor(keyPath: \TaskItem.createdAt, ascending: false)
    ]
    request.fetchLimit = 100

    return try context.fetch(request)
}
```

### NSFetchRequest의 주요 설정

- `predicate`: 어떤 객체를 가져올지 필터
- `sortDescriptors`: 결과 순서
- `fetchLimit`: 최대 개수
- `fetchOffset`: 건너뛸 개수
- `fetchBatchSize`: 한꺼번에 메모리에 실체화할 묶음 크기
- `propertiesToFetch`: 사전 결과 등 특정 속성만 가져올 때 사용
- `resultType`: 관리 객체, object ID, dictionary, count 등 결과 형태

`fetchBatchSize`와 페이지 번호 방식은 같은 개념이 아니다. 배치 크기는 조회 결과 컬렉션을 다루면서 필요한 객체를 묶음으로 실체화해 메모리를 관리하는 힌트다.

앞의 조회에서는 `isDone == NO`가 미완료 항목만 고르고, `ascending: false`가 최신 날짜부터 정렬한다. 따라서 완료된 할 일을 저장했다면 전체 건수가 늘어도 이 조회 결과에는 나타나지 않는다. 저장과 조회 조건을 따로 확인해야 하는 이유다.

## Update: 객체 수정하기

```swift
func complete(_ task: TaskItem, in context: NSManagedObjectContext) throws {
    task.isDone = true
    try context.save()
}
```

객체는 자신을 가져온 컨텍스트에 속한다. 함수 인자의 `context`와 `task.managedObjectContext`가 다르지 않은지 확인한다.

저장하지 않고 변경을 되돌리려면 개별 객체에는 `refresh(_:mergeChanges:)`, 컨텍스트 전체에는 `rollback()`을 사용할 수 있다. `reset()`은 등록된 모든 객체를 무효화하므로 기존 참조 사용에 주의한다.

## Delete: 객체 삭제하기

```swift
func delete(_ task: TaskItem, in context: NSManagedObjectContext) throws {
    context.delete(task)
    try context.save()
}
```

`delete`만 호출하면 컨텍스트에서 삭제 예정 상태가 되고, 저장해야 영구 저장소에 반영된다.

관계가 있다면 Data Model의 Delete Rule을 먼저 설계한다.

| Delete Rule | 의미 |
| --- | --- |
| No Action | 관련 객체를 자동 변경하지 않음 |
| Nullify | 상대 관계를 `nil`로 끊음 |
| Cascade | 관련 객체도 함께 삭제 |
| Deny | 관련 객체가 있으면 삭제 거부 |

Cascade는 편리하지만 범위를 잘못 설계하면 많은 사용자 데이터를 한 번에 지울 수 있다.

## 관계 설정하기

`Project`와 여러 `TaskItem`이 있다고 하자.

```text
Project.tasks       to-many
TaskItem.project    to-one
```

두 관계를 inverse로 연결한다. Core Data는 한쪽 변경을 바탕으로 반대쪽 관계도 일관되게 관리한다.

```swift
let project = Project(context: context)
project.name = "블로그"

let task = TaskItem(context: context)
task.title = "Core Data 글 쓰기"
task.id = UUID()
task.createdAt = Date()
task.isDone = false
task.project = project

try context.save()
```

관계가 꼭 존재해야 한다면 optional을 끄고 최소 개수를 설정할 수 있다. 앱 코드의 기대와 모델 제약을 맞춘다.

## NSManagedObjectID: 큐 사이에서 객체 전달하기

`NSManagedObject`는 자신이 속한 컨텍스트의 큐에 묶인다. 백그라운드 컨텍스트의 객체를 메인 큐로 직접 넘기면 안 된다. 대신 `NSManagedObjectID`를 넘긴다.

```swift
let objectID = task.objectID

let viewContext = container.viewContext
let taskOnMain = try viewContext.existingObject(with: objectID) as! TaskItem
```

새 객체는 임시 object ID를 가질 수 있다. `obtainPermanentIDs(for:)`는 영구 ID를 배정하지만 객체를 저장하지는 않는다. 독립된 컨텍스트가 저장소에서 읽으려면 먼저 원래 컨텍스트를 저장해야 한다. 부모·자식 구성이라면 최종 저장소까지 save가 전달됐는지도 확인한다. 위 `existingObject` 호출은 대상 `viewContext`의 큐에서 실행한다.

모델 파일 없이 이 차이를 확인하는 [core-data-identifiers.swift]({{ "/assets/examples/swift/core-data-identifiers.swift" | relative_url }})를 제공한다. `swift -swift-version 6 core-data-identifiers.swift`로 실행한다. Swift 6.0.3에서 메모리 저장소와 별개의 두 컨텍스트로 확인한 결과다.

```text
permanent ID before save: true
reader count before save: 0
reader count after save: 1
```

이 시험은 영구 ID의 배정과 저장 완료가 다름을 확인한다. SQLite 파일의 디스크 지속성이나 마이그레이션을 시험한 것은 아니다.

큐 사이로 객체를 넘기는 순서를 위 결과와 함께 보면 이렇다.

1. **객체 만들기** 새 객체는 임시 object ID를 가질 수 있다
2. **영구 ID 배정** `obtainPermanentIDs(for:)`는 영구 ID를 배정하지만 객체를 저장하지는 않는다
3. **원래 컨텍스트를 저장했나?** 부모·자식 구성이면 최종 저장소까지 전달됐는지도 본다
   - 아니오: 독립된 컨텍스트에서 읽으면 `reader count before save: 0`이다
   - 예: `reader count after save: 1`로 읽힌다
4. **ID 전달** 객체 대신 `NSManagedObjectID`를 다른 큐로 넘긴다
5. **대상 큐에서 다시 가져오기** 대상 `viewContext`의 큐에서 `existingObject(with:)`를 호출한다
{: .logic-flow data-title="NSManagedObjectID로 객체를 넘기는 흐름"}

## 백그라운드에서 대량 작업하기

```swift
let container = CoreDataStack.shared.container

try await container.performBackgroundTask { context in
    context.mergePolicy = NSMergePolicy(
        merge: .mergeByPropertyObjectTrumpMergePolicyType
    )

    for index in 0..<1_000 {
        let task = TaskItem(context: context)
        task.id = UUID()
        task.title = "가져온 작업 \(index)"
        task.createdAt = Date()
        task.isDone = false
    }

    try context.save()
}
```

`performBackgroundTask`가 제공한 컨텍스트와 객체는 그 블록의 실행 문맥 안에서 사용한다. 메인 화면 컨텍스트가 변경을 받도록 `automaticallyMergesChangesFromParent`를 설정할 수 있다.

{: .warning }
Swift의 `Task.detached` 안으로 `NSManagedObject`를 캡처한다고 안전해지는 것이 아니다. Core Data의 컨텍스트 `perform` 계열 API와 object ID를 사용한다.

## 충돌과 Merge Policy

메인 컨텍스트와 백그라운드 컨텍스트가 같은 객체를 바꾸면 충돌할 수 있다.

- `NSErrorMergePolicy`: 충돌을 오류로 보고 직접 처리
- `NSMergeByPropertyStoreTrumpMergePolicy`: 저장소 값을 우선
- `NSMergeByPropertyObjectTrumpMergePolicy`: 현재 컨텍스트의 변경 값을 우선
- `NSOverwriteMergePolicy`: 객체 상태로 저장소를 덮음
- `NSRollbackMergePolicy`: 충돌 객체 변경을 되돌림

이름만 보고 전역으로 선택하지 않는다. 오프라인 편집, 서버 동기화, 사용자 입력 중 무엇을 우선할지 도메인 정책을 먼저 정한다.

## NSFetchedResultsController: UIKit 목록과 연결하기

`NSFetchedResultsController`는 fetch 결과를 섹션과 행으로 제공하고, 컨텍스트의 insert·delete·update·move를 delegate에 알려 준다.

```swift
let request = TaskItem.fetchRequest()
request.sortDescriptors = [
    NSSortDescriptor(keyPath: \TaskItem.createdAt, ascending: false)
]

let controller = NSFetchedResultsController(
    fetchRequest: request,
    managedObjectContext: container.viewContext,
    sectionNameKeyPath: nil,
    cacheName: nil
)

controller.delegate = self
try controller.performFetch()
```

최소 하나의 sort descriptor가 필요하다. fetch request의 predicate나 정렬을 바꿀 때 캐시를 사용 중이면 캐시 정책도 함께 처리한다.

SwiftUI에서는 `@FetchRequest`와 `@SectionedFetchRequest`를 사용할 수 있지만, 기반 개념은 fetch request와 context다.

## Fault란 무엇인가

Core Data는 조회한 모든 객체의 속성과 관계를 즉시 메모리에 펼치지 않을 수 있다. 식별 정보만 가진 가벼운 fault 상태로 두고 실제 값에 접근할 때 불러온다.

```text
조회 직후: 객체 ID 중심의 fault
task.title 접근: 필요한 데이터 실체화
```

이 기능이 큰 객체 그래프의 메모리를 줄인다. 디버거에서 객체를 펼치는 것만으로 fault가 풀려(실제 값을 불러오는 조회가 일어나) 동작이 달라 보일 수 있고, 반복문 안에서 관계를 계속 접근하면 많은 추가 조회가 생길 수 있다. 필요하면 prefetch와 fetch batch를 측정 후 사용한다.

## Batch Insert·Update·Delete

수만 건을 일반 `NSManagedObject`로 하나씩 만들면 메모리와 변경 추적 비용이 커진다. Core Data는 저장소에 직접 적용하는 batch request를 제공한다.

- `NSBatchInsertRequest`
- `NSBatchUpdateRequest`
- `NSBatchDeleteRequest`

저장소에 직접 적용된 변경은 현재 컨텍스트의 등록 객체에 자동 반영되지 않을 수 있다. 결과로 object ID를 받고 `NSManagedObjectContext.mergeChanges(fromRemoteContextSave:into:)`로 병합하거나 persistent history를 사용하는 전략이 필요하다.

## Persistent History Tracking

앱 확장, CloudKit, background import처럼 여러 작성자가 같은 저장소를 바꾸면 “마지막으로 본 이후 무엇이 바뀌었는지” 추적할 필요가 있다.

```swift
let description = container.persistentStoreDescriptions.first
description?.setOption(
    true as NSNumber,
    forKey: NSPersistentHistoryTrackingKey
)
description?.setOption(
    true as NSNumber,
    forKey: NSPersistentStoreRemoteChangeNotificationPostOptionKey
)
```

이 설정은 `loadPersistentStores` 전에 해야 한다. 이후 history token을 저장하고 새 transaction만 읽어 관련 변경을 병합한다. 기록은 계속 쌓이므로 모든 소비자가 처리한 범위를 고려해 정리 정책도 만든다.

## 모델 변경과 마이그레이션

출시 후 속성이나 관계를 바꾸면 기존 사용자의 저장소는 이전 모델로 만들어져 있다.

### Lightweight Migration에 잘 맞는 변경

- optional 속성 추가
- 기본값이 있는 속성 추가
- 단순 속성 이름 변경과 renaming identifier 설정
- 일부 단순 관계 변경

`.xcdatamodeld`에서 새 Model Version을 만들고 현재 버전으로 지정한다. 저장소 description에서 자동 마이그레이션과 mapping model 추론을 사용하도록 구성할 수 있다.

복잡한 데이터 변환은 staged migration(iOS 17부터. 여러 모델 버전을 단계별로 차례차례 옮기는 방식)이나 custom mapping(옛 데이터를 새 구조로 옮기는 규칙을 직접 작성하는 방식)이 필요할 수 있다. 실제 사용자 데이터의 이전 버전 복사본으로 마이그레이션 테스트를 해야 한다.

{: .warning }
개발 중 `앱 삭제 후 재설치하면 된다`는 방식은 출시 후 마이그레이션 검증을 대신하지 못한다.

## 단위 테스트는 메모리 저장소로

```swift
final class CoreDataStackTests: XCTestCase {
    @MainActor
    func testCreateTask() throws {
        let stack = CoreDataStack(inMemory: true)
        let context = stack.container.viewContext
        try createTask(title: "테스트", in: context)

        let request = TaskItem.fetchRequest()
        let result = try context.fetch(request)
        XCTAssertEqual(result.count, 1)
        XCTAssertEqual(result.first?.title, "테스트")
    }
}
```

테스트 타깃에는 `import XCTest`, `import CoreData`와 앱 모듈에 대한 `@testable import`가 필요하다. 이 스택은 기본 description의 동기 로드를 사용하는 입문 예제다. `shouldAddStoreAsynchronously`를 켠 구성은 저장소 로드 완료를 기다리는 준비 과정도 필요하다. 각 테스트마다 새 컨테이너를 만들어 상태가 섞이지 않게 한다. 마이그레이션과 실제 SQLite 특성을 시험할 때는 별도의 임시 디렉터리 저장소가 필요하다.

## Objective-C 구현으로 옮기기

같은 컨텍스트·저장 원리를 Objective-C 앱에 적용하는 코드다. 모델의 엔티티와 클래스 이름을 맞춘 뒤 필요한 메서드를 확인한다.

<details markdown="1">
<summary>Objective-C 컨테이너와 저장·조회·삭제 코드</summary>

이 글은 `Employee`라는 데이터 설계와 그에 대응하는 `EmployeeMO` 클래스가 준비돼 있다고 가정한다. `.xcdatamodeld`의 엔티티 이름과 코드의 문자열이 일치해야 저장할 객체를 만들 수 있다.

객체를 만든 직후에는 컨텍스트라는 작업 공간 안에만 변경이 기록된다. `save:`가 성공해야 저장소에 반영된다. 조회·수정·삭제 코드도 같은 컨텍스트의 큐에서 실행해야 하며, 앱 초기화 때 저장소 로드가 완료됐는지 먼저 확인한다.

### Objective-C 컨테이너 만들기

Core Data의 핵심 구성 요소는 다음과 같다.

- `NSManagedObjectModel`: 엔티티, 속성, 관계를 정의한 모델
- `NSManagedObjectContext`: 객체를 생성하고 변경 사항을 추적하는 작업 공간
- `NSPersistentStoreCoordinator`: 컨텍스트와 영구 저장소를 연결하는 조정자
- `NSPersistentContainer`: 위 구성 요소의 생성과 연결을 간소화하는 컨테이너

데이터 모델 파일 이름이 `DataModel.xcdatamodeld`라면 다음과 같이 컨테이너를 구성할 수 있다.

```objc
@interface CoreDataStack : NSObject

@property (nonatomic, strong, readonly) NSPersistentContainer *persistentContainer;

+ (instancetype)sharedStack;
- (void)saveContext;

@end

@implementation CoreDataStack

@synthesize persistentContainer = _persistentContainer;

+ (instancetype)sharedStack {
    static CoreDataStack *stack;
    static dispatch_once_t onceToken;
    dispatch_once(&onceToken, ^{
        stack = [CoreDataStack new];
    });
    return stack;
}

- (NSPersistentContainer *)persistentContainer {
    if (_persistentContainer == nil) {
        _persistentContainer =
            [[NSPersistentContainer alloc] initWithName:@"DataModel"];

        [_persistentContainer loadPersistentStoresWithCompletionHandler:
            ^(NSPersistentStoreDescription *description, NSError *error) {
                if (error != nil) {
                    NSLog(@"Core Data 저장소 로드 실패: %@", error);
                }
            }];
    }

    return _persistentContainer;
}

- (void)saveContext {
    NSManagedObjectContext *context = self.persistentContainer.viewContext;
    if (![context hasChanges]) {
        return;
    }

    NSError *error = nil;
    if (![context save:&error]) {
        NSLog(@"Core Data 저장 실패: %@", error);
    }
}

@end
```

`@synthesize` 줄을 빼면 안 된다. `readonly` 프로퍼티의 getter를 직접 만들면 컴파일러가 `_persistentContainer` 변수를 자동으로 만들어 주지 않는다. 이 줄이 없으면 `use of undeclared identifier '_persistentContainer'` 오류가 난다. (Xcode의 clang으로 직접 컴파일해서 확인했다.)

샘플 코드에서는 오류를 로그로 남겼지만, 실제 앱에서는 복구 가능 여부와 사용자 데이터 보호 정책에 맞게 오류를 전달하고 처리해야 한다. 배포 앱에서 무조건 `abort()`를 호출하는 방식은 피한다.

### 모델과 `NSManagedObject` 생성

`.xcdatamodeld` 편집기에서 엔티티, 속성, 관계를 정의한다. Codegen 설정을 사용하거나 **Editor > Create NSManagedObject Subclass**로 클래스를 생성할 수 있다.

`Employee` 엔티티에 대응하는 `EmployeeMO` 클래스가 있다고 가정하면 객체 생성과 저장은 다음과 같다.

```objc
NSManagedObjectContext *context =
    [CoreDataStack sharedStack].persistentContainer.viewContext;

EmployeeMO *employee =
    [NSEntityDescription insertNewObjectForEntityForName:@"Employee"
                                  inManagedObjectContext:context];

employee.name = @"yep";

NSError *error = nil;
if (![context save:&error]) {
    NSLog(@"Employee 저장 실패: %@", error);
}
```

### 데이터 조회

`NSFetchRequest`로 엔티티를 조회하고, 필요하면 predicate와 sort descriptor를 추가한다.

```objc
NSFetchRequest<EmployeeMO *> *request =
    [EmployeeMO fetchRequest];

request.predicate =
    [NSPredicate predicateWithFormat:@"name == %@", @"yep"];
request.sortDescriptors = @[
    [NSSortDescriptor sortDescriptorWithKey:@"name" ascending:YES]
];

NSError *error = nil;
NSArray<EmployeeMO *> *employees =
    [context executeFetchRequest:request error:&error];

if (employees == nil) {
    NSLog(@"Employee 조회 실패: %@", error);
}
```

조회 결과가 없는 경우에는 빈 배열이 반환된다. `nil`은 요청 자체가 실패했다는 뜻이다.

### 삭제

객체를 컨텍스트에서 삭제한 뒤 저장해야 영구 저장소에 반영된다.

```objc
[context deleteObject:employee];

NSError *error = nil;
if (![context save:&error]) {
    NSLog(@"Employee 삭제 실패: %@", error);
}
```

### 백그라운드 작업

`viewContext`는 일반적으로 메인 큐에서 UI와 함께 사용한다. 많은 데이터를 가져오거나 수정하는 작업은 별도 컨텍스트에서 수행한다.

```objc
NSPersistentContainer *container =
    [CoreDataStack sharedStack].persistentContainer;

[container performBackgroundTask:^(NSManagedObjectContext *context) {
    // 이 블록 안에서 생성·조회·수정하고 context를 저장한다.
}];
```

`NSManagedObject` 인스턴스를 서로 다른 큐의 컨텍스트 사이에서 직접 전달하지 않는다. 대신 `NSManagedObjectID`를 전달한 뒤 대상 컨텍스트에서 다시 객체를 가져온다.

### 테스트용 메모리 저장소

단위 테스트에서는 디스크 대신 메모리 저장소를 사용하면 테스트를 빠르고 독립적으로 실행할 수 있다. 저장소를 로드하기 전에 description을 설정해야 한다.

```objc
NSPersistentContainer *container =
    [[NSPersistentContainer alloc] initWithName:@"DataModel"];

NSPersistentStoreDescription *description =
    [NSPersistentStoreDescription new];
description.type = NSInMemoryStoreType;
container.persistentStoreDescriptions = @[description];

[container loadPersistentStoresWithCompletionHandler:
    ^(NSPersistentStoreDescription *storeDescription, NSError *error) {
        NSAssert(error == nil, @"메모리 저장소 로드 실패: %@", error);
    }];
```

### Objective-C API 대응표

| API | 역할 |
| --- | --- |
| `NSPersistentContainer` | 모델, 코디네이터, 컨텍스트를 묶어 준비한다 |
| `loadPersistentStoresWithCompletionHandler:` | 저장소 열기 |
| `viewContext` | 메인 큐 컨텍스트 |
| `newBackgroundContext` / `performBackgroundTask:` | 백그라운드 컨텍스트 |
| `NSPersistentStoreDescription` | 저장소 종류·위치 설정. 테스트용 `NSInMemoryStoreType` |
| `NSEntityDescription insertNewObjectForEntityForName:inManagedObjectContext:` | 새 객체 생성 |
| `NSFetchRequest`, `predicate`, `sortDescriptors` | 조회 조건과 정렬 |
| `executeFetchRequest:error:` | 조회 실행 |
| `save:`, `hasChanges` | 변경 저장 |
| `NSManagedObject` 하위 클래스 | 엔티티를 나타내는 객체 |

</details>

## 자주 하는 실수

### Core Data를 SQLite 테이블처럼만 생각한다

객체 ID, context, 관계, 변경 추적과 faulting을 무시하면 큐 문제와 오래된 객체 상태를 만나기 쉽다.

### 저장을 한 번만 하면 모든 것이 자동 저장된다고 생각한다

부모·자식 컨텍스트를 사용하면 자식 save가 부모 컨텍스트까지만 전달될 수 있다. 최종 persistent store까지 저장 경로를 확인한다.

### NSManagedObject를 다른 큐로 넘긴다

object ID를 전달하고 대상 context에서 다시 가져온다.

### 대량 삭제 후 UI가 자동 갱신될 것으로 기대한다

batch request는 context를 우회하므로 변경 병합이나 history 처리가 필요하다.

### 모든 오류에서 저장소를 삭제한다

일시 오류나 마이그레이션 오류 때문에 사용자 데이터를 삭제하면 복구가 불가능할 수 있다. 오류 종류와 복구 정책을 설계한다.

## 초보자를 위한 사용 순서

1. 데이터 모델에 엔티티와 속성을 만든다.
2. `NSPersistentContainer`로 저장소를 로드한다.
3. 화면에서는 `viewContext`를 사용한다.
4. `NSManagedObject`를 만들고 속성을 채운다.
5. `context.save()`로 저장한다.
6. `NSFetchRequest`와 predicate·sort로 조회한다.
7. 수정·삭제 후 다시 저장한다.
8. 대량 작업이 필요할 때 background context를 추가한다.
9. 큐 사이에는 object ID만 전달한다.
10. 출시 전 마이그레이션과 오류 복구를 테스트한다.
{: .steps}

## 정리

- `NSPersistentContainer`는 Core Data 스택을 조립한다.
- `NSManagedObjectModel`은 데이터의 설계도다.
- `NSManagedObjectContext`는 객체를 편집하고 변경을 추적하는 작업 공간이다.
- `NSManagedObject`는 context에 속한 실제 데이터 객체다.
- `NSFetchRequest`는 조회 조건과 정렬을 표현한다.
- 객체를 다른 큐로 직접 넘기지 말고 `NSManagedObjectID`를 사용한다.
- batch 작업, history, migration은 기본 CRUD를 이해한 뒤 추가한다.
{: .summary}


## 참고

- [Apple Developer Documentation: Core Data](https://developer.apple.com/documentation/coredata)
- [Apple: Core Data stack](https://developer.apple.com/documentation/coredata/core-data-stack)
- [Apple: Using Core Data in the background](https://developer.apple.com/documentation/coredata/using-core-data-in-the-background)
- [Apple: NSFetchedResultsController](https://developer.apple.com/documentation/coredata/nsfetchedresultscontroller)
- [Apple: Batch processing](https://developer.apple.com/documentation/coredata/batch-processing)
- [Apple: Persistent history](https://developer.apple.com/documentation/coredata/persistent-history)
