print("[1] 만드는 시점")
let report = Report()
print("  -- 인스턴스를 만들었다")
_ = report.details
_ = report.details
_ = report.summary
_ = report.summary
_ = Report.shared
_ = Report.shared
_ = globalValue
_ = globalValue

print("[2] 부모와 자식의 초기화 순서")
_ = Child()

print("[3] 옵저버가 불리는 때")
let progress = Progress()
progress.value = 2
print("  -- 같은 값을 다시 넣는다")
progress.value = 2

print("[4] 구조체의 일부만 바꿀 때")
let box = Box()
box.size.width = 5

print("[5] didSet 안에서 값을 고칠 때")
let limited = Limited()
limited.percent = 150
print("  최종 값 \(limited.percent)")
