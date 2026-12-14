import Foundation
import SwiftData

enum SchemaV1: VersionedSchema {
    static let versionIdentifier = Schema.Version(1, 0, 0)
    static var models: [any PersistentModel.Type] { [TodoItem.self] }

    @Model
    final class TodoItem {
        var title: String
        var isDone: Bool

        init(title: String, isDone: Bool) {
            self.title = title
            self.isDone = isDone
        }
    }
}

// title의 이름을 name으로 바꾸고, 기본값이 있는 memo와 priority를 더했다.
enum SchemaV2: VersionedSchema {
    static let versionIdentifier = Schema.Version(2, 0, 0)
    static var models: [any PersistentModel.Type] { [TodoItem.self] }

    @Model
    final class TodoItem {
        @Attribute(originalName: "title") var name: String
        var isDone: Bool
        var memo: String = ""
        var priority: Int = 0

        init(name: String, isDone: Bool) {
            self.name = name
            self.isDone = isDone
        }
    }
}

// 기본값이 없는 프로퍼티를 더했다.
enum SchemaNoDefault: VersionedSchema {
    static let versionIdentifier = Schema.Version(2, 0, 0)
    static var models: [any PersistentModel.Type] { [TodoItem.self] }

    @Model
    final class TodoItem {
        var title: String
        var isDone: Bool
        var priority: Int

        init(title: String, isDone: Bool, priority: Int) {
            self.title = title
            self.isDone = isDone
            self.priority = priority
        }
    }
}

// originalName을 적지 않고 이름만 바꿨다.
enum SchemaRenameOnly: VersionedSchema {
    static let versionIdentifier = Schema.Version(2, 0, 0)
    static var models: [any PersistentModel.Type] { [TodoItem.self] }

    @Model
    final class TodoItem {
        var name: String = ""
        var isDone: Bool

        init(name: String, isDone: Bool) {
            self.name = name
            self.isDone = isDone
        }
    }
}

enum TodoMigrationPlan: SchemaMigrationPlan {
    static var schemas: [any VersionedSchema.Type] { [SchemaV1.self, SchemaV2.self] }
    static var stages: [MigrationStage] { [v1ToV2] }

    // 모양을 옮긴 뒤, 제목이 "!"로 시작하면 우선순위로 바꾼다.
    static let v1ToV2 = MigrationStage.custom(
        fromVersion: SchemaV1.self,
        toVersion: SchemaV2.self,
        willMigrate: nil,
        didMigrate: { context in
            for item in try context.fetch(FetchDescriptor<SchemaV2.TodoItem>()) where item.name.hasPrefix("!") {
                item.name.removeFirst()
                item.priority = 1
            }
            try context.save()
        }
    )
}

func writeV1(to url: URL) throws {
    let container = try ModelContainer(
        for: Schema(versionedSchema: SchemaV1.self),
        configurations: ModelConfiguration(url: url)
    )
    let context = ModelContext(container)
    context.insert(SchemaV1.TodoItem(title: "!세금 내기", isDone: false))
    context.insert(SchemaV1.TodoItem(title: "책 반납", isDone: true))
    try context.save()
    for item in try context.fetch(FetchDescriptor<SchemaV1.TodoItem>(sortBy: [SortDescriptor(\.title)])) {
        print("  title=\(item.title) isDone=\(item.isDone)")
    }
}

func readV2(at url: URL, plan: (any SchemaMigrationPlan.Type)?) throws {
    let container = try ModelContainer(
        for: Schema(versionedSchema: SchemaV2.self),
        migrationPlan: plan,
        configurations: ModelConfiguration(url: url)
    )
    let context = ModelContext(container)
    for item in try context.fetch(FetchDescriptor<SchemaV2.TodoItem>(sortBy: [SortDescriptor(\.name)])) {
        print("  name=\(item.name) isDone=\(item.isDone) memo=\"\(item.memo)\" priority=\(item.priority)")
    }
}

let folder = FileManager.default.temporaryDirectory.appending(path: "swiftdata-\(UUID().uuidString)")
try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
defer { try? FileManager.default.removeItem(at: folder) }

print("[1] V1로 저장")
try writeV1(to: folder.appending(path: "light.store"))
print("[2] V2로 열기, 계획 없음")
try readV2(at: folder.appending(path: "light.store"), plan: nil)

print("[3] V1로 저장")
try writeV1(to: folder.appending(path: "custom.store"))
print("[4] V2로 열기, 값을 바꾸는 계획")
try readV2(at: folder.appending(path: "custom.store"), plan: TodoMigrationPlan.self)

print("[5] V1로 저장한 뒤 기본값 없는 프로퍼티 추가")
try writeV1(to: folder.appending(path: "no-default.store"))
do {
    let container = try ModelContainer(
        for: Schema(versionedSchema: SchemaNoDefault.self),
        configurations: ModelConfiguration(url: folder.appending(path: "no-default.store"))
    )
    let items = try ModelContext(container).fetch(FetchDescriptor<SchemaNoDefault.TodoItem>())
    print("  열림: \(items.map(\.priority))")
} catch {
    print("  열지 못함: \(error)")
}
let old = try ModelContainer(
    for: Schema(versionedSchema: SchemaV1.self),
    configurations: ModelConfiguration(url: folder.appending(path: "no-default.store"))
)
print("  V1으로 다시 열기: \(try ModelContext(old).fetchCount(FetchDescriptor<SchemaV1.TodoItem>()))개")

print("[6] V1로 저장한 뒤 originalName 없이 이름 변경")
try writeV1(to: folder.appending(path: "rename.store"))
let renamed = try ModelContainer(
    for: Schema(versionedSchema: SchemaRenameOnly.self),
    configurations: ModelConfiguration(url: folder.appending(path: "rename.store"))
)
for item in try ModelContext(renamed).fetch(FetchDescriptor<SchemaRenameOnly.TodoItem>()) {
    print("  name=\"\(item.name)\" isDone=\(item.isDone)")
}
