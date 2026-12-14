func countJobs() async -> Int {
    var total = 0
    await withTaskGroup(of: Void.self) { group in
        for _ in 0..<10 {
            group.addTask {
                total += 1
            }
        }
    }
    return total
}
