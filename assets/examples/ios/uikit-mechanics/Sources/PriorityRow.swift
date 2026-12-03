import UIKit

final class PriorityRow: UIView {
	let label = UILabel()
	let field = UITextField()

	init(fontSize: CGFloat = 17) {
		super.init(frame: .zero)
		label.text = "이름"
		label.font = .systemFont(ofSize: fontSize)
		field.text = "yep"
		field.font = .systemFont(ofSize: fontSize)
		field.borderStyle = .roundedRect
		label.setContentHuggingPriority(.init(251), for: .horizontal)
		field.setContentHuggingPriority(.init(250), for: .horizontal)
		label.setContentCompressionResistancePriority(.init(751), for: .horizontal)
		field.setContentCompressionResistancePriority(.init(750), for: .horizontal)
		for child in [label, field] {
			child.translatesAutoresizingMaskIntoConstraints = false
			addSubview(child)
		}
		NSLayoutConstraint.activate([
			label.leadingAnchor.constraint(equalTo: leadingAnchor, constant: 16),
			field.leadingAnchor.constraint(equalTo: label.trailingAnchor, constant: 8),
			field.trailingAnchor.constraint(equalTo: trailingAnchor, constant: -16),
			label.firstBaselineAnchor.constraint(equalTo: field.firstBaselineAnchor),
			field.centerYAnchor.constraint(equalTo: centerYAnchor),
			field.widthAnchor.constraint(greaterThanOrEqualToConstant: 0)
		])
	}

	required init?(coder: NSCoder) { fatalError("init(coder:) is not used") }
}

final class LayoutViewController: UIViewController {
	override func viewDidLoad() {
		super.viewDidLoad()
		title = "CHCR 우선순위"
		view.backgroundColor = .systemBackground
		let row = PriorityRow()
		row.translatesAutoresizingMaskIntoConstraints = false
		view.addSubview(row)
		NSLayoutConstraint.activate([
			row.leadingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.leadingAnchor),
			row.trailingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.trailingAnchor),
			row.centerYAnchor.constraint(equalTo: view.centerYAnchor),
			row.heightAnchor.constraint(equalToConstant: 80)
		])
	}
}
