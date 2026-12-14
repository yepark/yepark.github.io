// 1초씩 걸리는 두 작업을 차례로 부를 때와 함께 부를 때의 시간을 잰다.
func fetchProfile() async throws -> String {
    try await Task.sleep(for: .seconds(1))
    return "프로필"
}

func fetchNotices() async throws -> String {
    try await Task.sleep(for: .seconds(1))
    return "공지"
}

func seconds(_ duration: Duration) -> String {
    let parts = duration.components
    let tenths = (Double(parts.seconds) + Double(parts.attoseconds) / 1e18) * 10
    return "\(tenths.rounded() / 10)초"
}

let clock = ContinuousClock()

let oneByOne = try await clock.measure {
    _ = try await fetchProfile()
    _ = try await fetchNotices()
}
print("차례로: \(seconds(oneByOne))")

let together = try await clock.measure {
    async let profile = fetchProfile()
    async let notices = fetchNotices()
    _ = try await (profile, notices)
}
print("async let: \(seconds(together))")
