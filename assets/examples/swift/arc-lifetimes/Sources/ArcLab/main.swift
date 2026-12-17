// swift run ArcLab          : 모든 실험을 순서대로 실행한다
// swift run ArcLab crash    : 마지막에 unowned 참조를 잘못 읽어 일부러 프로그램을 멈춘다

let shouldCrash = CommandLine.arguments.contains("crash")

// 1. 강한 참조가 모두 사라지는 순간 deinit이 불린다
section("1. 강한 참조 두 개")
do {
    var first: Room? = Room("거실")
    var second = first
    print("  first = nil")
    first = nil
    print("  second = nil")
    second = nil
    _ = (first, second)
}

// 2. deinit 본문 → 저장 프로퍼티 해제 순서
section("2. 소멸 순서")
do {
    var house: House? = House()
    print("  house = nil")
    house = nil
    _ = house
}

// 3. 서로를 강하게 잡는 두 객체
section("3-1. 폴더와 파일이 서로를 강하게 잡는다")
weak var leakyFolderProbe: LeakyFolder?
weak var leakyFileProbe: LeakyFile?
do {
    let folder = LeakyFolder("문서")
    let file = LeakyFile("이력서.pdf")
    folder.files.append(file)
    file.folder = folder
    leakyFolderProbe = folder
    leakyFileProbe = file
}
print("  범위를 벗어났다")
report("LeakyFolder", alive: leakyFolderProbe != nil)
report("LeakyFile", alive: leakyFileProbe != nil)

section("3-2. 파일이 폴더를 weak로 잡는다")
weak var folderProbe: Folder?
weak var fileProbe: File?
do {
    let folder = Folder("문서")
    let file = File("이력서.pdf")
    folder.files.append(file)
    file.folder = folder
    folderProbe = folder
    fileProbe = file
}
print("  범위를 벗어났다")
report("Folder", alive: folderProbe != nil)
report("File", alive: fileProbe != nil)

// 4. 클로저 순환
section("4-1. 클로저가 self를 강하게 잡는다")
weak var strongDownloaderProbe: Downloader?
do {
    let downloader = Downloader("강한 캡처")
    downloader.prepareStrong()
    downloader.finish()
    strongDownloaderProbe = downloader
}
print("  범위를 벗어났다")
report("강한 캡처 Downloader", alive: strongDownloaderProbe != nil)
// 순환을 직접 끊으면 그제야 해제된다
print("  onFinish = nil로 순환을 끊는다")
strongDownloaderProbe?.onFinish = nil
report("강한 캡처 Downloader", alive: strongDownloaderProbe != nil)

section("4-2. [weak self]")
weak var weakDownloaderProbe: Downloader?
var keptCallback: (() -> Void)?
do {
    let downloader = Downloader("약한 캡처")
    downloader.prepareWeak()
    downloader.finish()
    keptCallback = downloader.onFinish      // 클로저만 밖에 따로 보관해 둔다
    weakDownloaderProbe = downloader
}
print("  범위를 벗어났다")
report("약한 캡처 Downloader", alive: weakDownloaderProbe != nil)
print("  보관해 둔 클로저를 부른다")
keptCallback?()
keptCallback = nil

section("4-3. 순환이 아니라 수명 연장: 다른 곳이 클로저를 갖고 있을 때")
weak var queuedProbe: Room?
var pendingWork: [() -> Void] = []
do {
    let room = Room("회의실")
    pendingWork.append { print("  예약 작업 실행: \(room.name)") }
    queuedProbe = room
}
print("  범위를 벗어났다")
report("회의실", alive: queuedProbe != nil)
pendingWork.forEach { $0() }
print("  pendingWork.removeAll()")
pendingWork.removeAll()
report("회의실", alive: queuedProbe != nil)

// 5. 캡처 목록은 그 순간의 값을 복사한다
section("5. 캡처 목록의 값 복사")
func captureListDemo() {
    var count = 1
    let readsVariable = { print("  캡처 목록 없음: count = \(count)") }
    let copiedValue = { [count] in print("  [count]로 복사: count = \(count)") }
    count = 2
    readsVariable()
    copiedValue()
}
captureListDemo()

// 6. 끝나지 않는 Task
section("6-1. 반복문 앞에서 guard let self")
weak var holdingProbe: PriceBoard?
let (holdingPrices, holdingFeed) = AsyncStream<Int>.makeStream()
do {
    let board = PriceBoard(name: "반복 앞 guard")
    holdingProbe = board
    board.startHoldingSelf(holdingPrices)
    holdingFeed.yield(100)
    try? await Task.sleep(for: .milliseconds(100))
    print("  받은 값: \(board.lastPrice)")
}
print("  범위를 벗어났다")
try? await Task.sleep(for: .milliseconds(100))
report("반복 앞 guard PriceBoard", alive: holdingProbe != nil)
print("  스트림을 끝낸다")
holdingFeed.finish()
try? await Task.sleep(for: .milliseconds(100))
report("반복 앞 guard PriceBoard", alive: holdingProbe != nil)

section("6-2. 값마다 guard let self")
weak var perValueProbe: PriceBoard?
let (perValuePrices, perValueFeed) = AsyncStream<Int>.makeStream()
do {
    let board = PriceBoard(name: "값마다 guard")
    perValueProbe = board
    board.startWeakPerValue(perValuePrices)
    perValueFeed.yield(200)
    try? await Task.sleep(for: .milliseconds(100))
    print("  받은 값: \(board.lastPrice)")
}
print("  범위를 벗어났다")
try? await Task.sleep(for: .milliseconds(100))
report("값마다 guard PriceBoard", alive: perValueProbe != nil)
perValueFeed.finish()

// 7. unowned
section("7. unowned 영수증")
do {
    var order: Order? = Order(number: 42)
    order!.receipt = Receipt(order: order!)
    print("  \(order!.receipt!.summary)")
    print("  order = nil")
    order = nil
    _ = order
}

if shouldCrash {
    section("8. 해제된 주문을 unowned로 읽는다")
    var order: Order? = Order(number: 7)
    let receipt = Receipt(order: order!)   // 영수증을 주문 밖에서 강하게 보관한다
    order = nil
    _ = order
    print("  영수증만 남았다. summary를 읽는다")
    print("  \(receipt.summary)")           // 여기서 런타임 오류로 멈춘다
    print("  이 줄은 출력되지 않는다")
}

print("\n끝")
