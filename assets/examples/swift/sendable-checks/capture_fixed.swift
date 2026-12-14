func countJobs() async -> Int {
    await withTaskGroup(of: Int.self, returning: Int.self) { group in
        for _ in 0..<10 {
            group.addTask { 1 }
        }
        var total = 0
        for await count in group {
            total += count
        }
        return total
    }
}
