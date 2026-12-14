// 같은 continuation을 두 번 재개한다. 실행하면 일부러 종료된다.
func requestToken() async -> String {
    await withCheckedContinuation { continuation in
        continuation.resume(returning: "첫 번째")
        continuation.resume(returning: "두 번째")
    }
}

print("요청 시작")
let token = await requestToken()
print("받은 값: \(token)")
