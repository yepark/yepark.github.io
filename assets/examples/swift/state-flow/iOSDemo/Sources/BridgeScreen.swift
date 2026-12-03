import SwiftUI

@MainActor
struct BridgeScreen: View {
    @State private var first = "first"
    @State private var second = "second"
    @State private var editingSecond = false
    @State private var showingField = true

    var body: some View {
        NavigationStack {
            VStack(spacing: 18) {
                if showingField {
                    BoundTextField(text: editingSecond ? $second : $first)
                        .frame(height: 44)
                }
                Text("First: " + first).accessibilityIdentifier("firstValue")
                Text("Second: " + second).accessibilityIdentifier("secondValue")
                Button("Set from SwiftUI") {
                    if editingSecond { second = "server" } else { first = "server" }
                }
                .accessibilityIdentifier("externalChange")
                Button("Switch binding") { editingSecond.toggle() }
                    .accessibilityIdentifier("switchBinding")
                Button("Show or hide field") { showingField.toggle() }
                    .accessibilityIdentifier("toggleField")
            }
            .padding()
            .navigationTitle("Bridge")
        }
    }
}

#Preview("Bridge") {
    BridgeScreen()
}
