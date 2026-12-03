import StateFlowCore

@main
struct StateFlowProbe {
    @MainActor
    static func main() {
        let name = ValueBox("initial")
        let first = name.observe { print("A:", $0) }
        let second = name.observe { print("B:", $0) }
        name.value = "one"
        first.cancel()
        first.cancel()
        name.value = "two"
        withExtendedLifetime(second) {}
    }
}
