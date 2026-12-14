// 실패했을 때 재개를 빠뜨린 어댑터다.
func requestToken(succeeds: Bool) async -> String {
    await withCheckedContinuation { continuation in
        guard succeeds else {
            return
        }
        continuation.resume(returning: "토큰")
    }
}

print("성공: \(await requestToken(succeeds: true))")

let task = Task {
    let token = await requestToken(succeeds: false)
    print("실패: \(token)")
}
try await Task.sleep(for: .seconds(1))
print("1초 뒤: 아직 끝나지 않음")
task.cancel()
try await Task.sleep(for: .seconds(1))
print("취소하고 1초 뒤: 아직 끝나지 않음")
