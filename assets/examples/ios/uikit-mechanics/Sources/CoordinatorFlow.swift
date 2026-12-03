import UIKit

@MainActor
final class AppCoordinator: NSObject, UINavigationControllerDelegate {
	let navigationController = UINavigationController()
	private(set) var children: [LoginCoordinator] = []
	private let home = HomeViewController()

	func start() {
		navigationController.delegate = self
		home.onLogin = { [weak self] in self?.showLogin() }
		home.onLayout = { [weak self] in
			self?.navigationController.pushViewController(LayoutViewController(), animated: true)
		}
		navigationController.setViewControllers([home], animated: false)
	}

	func showLogin(animated: Bool = true) {
		guard children.isEmpty else { return }
		let child = LoginCoordinator(navigationController: navigationController)
		child.onFinish = { [weak self, weak child] in
			guard let self, let child else { return }
			self.navigationController.popToViewController(self.home, animated: animated)
			self.remove(child)
		}
		children.append(child)
		child.start(animated: animated)
	}

	func navigationController(
		_ navigationController: UINavigationController,
		didShow viewController: UIViewController,
		animated: Bool
	) {
		children.removeAll { child in
			!navigationController.viewControllers.contains { $0 === child.root }
		}
	}

	private func remove(_ child: LoginCoordinator) {
		children.removeAll { $0 === child }
	}
}

@MainActor
final class LoginCoordinator {
	let root = LoginViewController()
	var onFinish: (() -> Void)?
	private let navigationController: UINavigationController

	init(navigationController: UINavigationController) {
		self.navigationController = navigationController
		root.onFinish = { [weak self] in self?.onFinish?() }
	}

	func start(animated: Bool) {
		navigationController.pushViewController(root, animated: animated)
	}
}

final class HomeViewController: UIViewController {
	var onLogin: (() -> Void)?
	var onLayout: (() -> Void)?

	override func viewDidLoad() {
		super.viewDidLoad()
		title = "UIKit 실습"
		view.backgroundColor = .systemBackground
		let login = UIButton(type: .system)
		login.setTitle("로그인 흐름 열기", for: .normal)
		login.addAction(UIAction { [weak self] _ in self?.onLogin?() }, for: .touchUpInside)
		let layout = UIButton(type: .system)
		layout.setTitle("우선순위 실습 열기", for: .normal)
		layout.addAction(UIAction { [weak self] _ in self?.onLayout?() }, for: .touchUpInside)
		let stack = UIStackView(arrangedSubviews: [login, layout])
		stack.axis = .vertical
		stack.spacing = 24
		stack.translatesAutoresizingMaskIntoConstraints = false
		view.addSubview(stack)
		NSLayoutConstraint.activate([
			stack.centerXAnchor.constraint(equalTo: view.centerXAnchor),
			stack.centerYAnchor.constraint(equalTo: view.centerYAnchor)
		])
	}
}

final class LoginViewController: UIViewController {
	var onFinish: (() -> Void)?

	override func viewDidLoad() {
		super.viewDidLoad()
		title = "로그인 흐름"
		view.backgroundColor = .systemBackground
		let button = UIButton(type: .system)
		button.setTitle("완료 후 돌아가기", for: .normal)
		button.addAction(UIAction { [weak self] _ in self?.onFinish?() }, for: .touchUpInside)
		button.translatesAutoresizingMaskIntoConstraints = false
		view.addSubview(button)
		NSLayoutConstraint.activate([
			button.centerXAnchor.constraint(equalTo: view.centerXAnchor),
			button.centerYAnchor.constraint(equalTo: view.centerYAnchor)
		])
	}
}
