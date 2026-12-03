import SwiftUI
import UIKit

@MainActor
struct BoundTextField: UIViewRepresentable {
    @Binding var text: String

    func makeUIView(context: Context) -> UITextField {
        let field = UITextField()
        field.borderStyle = .roundedRect
        field.autocorrectionType = .no
        field.autocapitalizationType = .none
        field.accessibilityIdentifier = "bridgedField"
        field.delegate = context.coordinator
        field.addTarget(
            context.coordinator,
            action: #selector(Coordinator.changed(_:)),
            for: .editingChanged
        )
        return field
    }

    func updateUIView(_ field: UITextField, context: Context) {
        context.coordinator.parent = self
        guard field.markedTextRange == nil, field.text != text else { return }
        field.text = text
    }

    func makeCoordinator() -> Coordinator {
        Coordinator(parent: self)
    }

    static func dismantleUIView(_ field: UITextField, coordinator: Coordinator) {
        field.removeTarget(
            coordinator,
            action: #selector(Coordinator.changed(_:)),
            for: .editingChanged
        )
        field.delegate = nil
    }

    final class Coordinator: NSObject, UITextFieldDelegate {
        var parent: BoundTextField

        init(parent: BoundTextField) {
            self.parent = parent
        }

        @objc func changed(_ field: UITextField) {
            guard field.markedTextRange == nil else { return }
            let value = field.text ?? ""
            guard parent.text != value else { return }
            parent.text = value
        }

        func textFieldShouldReturn(_ textField: UITextField) -> Bool {
            textField.resignFirstResponder()
            return true
        }
    }
}
