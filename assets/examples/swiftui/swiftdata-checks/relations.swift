import Foundation
import SwiftData

@Model
final class Project {
    var name: String
    @Relationship(deleteRule: .cascade, inverse: \TodoItem.project)
    var items: [TodoItem] = []

    init(name: String) {
        self.name = name
    }
}

@Model
final class TodoItem {
    var title: String
    var isDone: Bool
    var project: Project?

    init(title: String, isDone: Bool = false) {
        self.title = title
        self.isDone = isDone
    }
}

// 삭제 규칙을 적지 않은 관계
@Model
final class Folder {
    var name: String
    @Relationship(inverse: \Note.folder)
    var notes: [Note] = []

    init(name: String) {
        self.name = name
    }
}

@Model
final class Note {
    var title: String
    var folder: Folder?

    init(title: String) {
        self.title = title
    }
}

@ModelActor
actor TodoImporter {
    func autosaves() -> Bool {
        modelContext.autosaveEnabled
    }
}

let container = try ModelContainer(
    for: Project.self, TodoItem.self, Folder.self, Note.self,
    configurations: ModelConfiguration(isStoredInMemoryOnly: true)
)
let context = ModelContext(container)

print("[1] 관계 맞추기")
let trip = Project(name: "여행")
let ticket = TodoItem(title: "표 예매", isDone: true)
let bag = TodoItem(title: "가방 싸기")
context.insert(trip)
trip.items = [ticket, bag]
context.insert(TodoItem(title: "장보기 목록 쓰기"))
try context.save()
print("  표 예매의 프로젝트: \(ticket.project?.name ?? "없음")")

print("[2] 조건으로 조회")
let remaining = FetchDescriptor<TodoItem>(
    predicate: #Predicate { !$0.isDone },
    sortBy: [SortDescriptor(\.title)]
)
print("  안 끝난 일: \(try context.fetch(remaining).map(\.title))")
let shopping = FetchDescriptor<TodoItem>(predicate: #Predicate { $0.title.contains("장보기") })
print("  장보기: \(try context.fetch(shopping).map(\.title))")
let inTrip = FetchDescriptor<TodoItem>(
    predicate: #Predicate { $0.project?.name == "여행" },
    sortBy: [SortDescriptor(\.title)]
)
print("  여행: \(try context.fetch(inTrip).map(\.title))")

print("[3] cascade: 프로젝트 삭제")
print("  삭제 전 할 일: \(try context.fetchCount(FetchDescriptor<TodoItem>()))")
context.delete(trip)
try context.save()
print("  삭제 후 할 일: \(try context.fetchCount(FetchDescriptor<TodoItem>()))")
print("  남은 할 일: \(try context.fetch(FetchDescriptor<TodoItem>()).map(\.title))")

print("[4] 기본값: 폴더 삭제")
let work = Folder(name: "업무")
let memo = Note(title: "회의 메모")
context.insert(work)
work.notes = [memo]
try context.save()
context.delete(work)
try context.save()
let notes = try context.fetch(FetchDescriptor<Note>())
print("  남은 메모: \(notes.map(\.title)), 폴더: \(notes.first?.folder?.name ?? "없음")")

print("[5] 저장하지 않은 변경")
let draft = ModelContext(container)
draft.insert(TodoItem(title: "임시"))
let other = ModelContext(container)
print("  저장 전 다른 컨텍스트: \(try other.fetchCount(FetchDescriptor<TodoItem>()))")
try draft.save()
print("  저장 후 다른 컨텍스트: \(try other.fetchCount(FetchDescriptor<TodoItem>()))")

print("[6] 자동 저장이 켜져 있는지")
print("  mainContext: \(container.mainContext.autosaveEnabled)")
print("  직접 만든 ModelContext: \(draft.autosaveEnabled)")
print("  @ModelActor: \(await TodoImporter(modelContainer: container).autosaves())")
