import XCTest
import UIKit
@testable import UIKitMechanics

@MainActor
final class MechanicsTests: XCTestCase {
	private func host(_ coordinator: AppCoordinator) async throws -> UIWindow {
		let scene = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first!
		let window = UIWindow(windowScene: scene)
		window.rootViewController = coordinator.navigationController
		coordinator.start()
		window.makeKeyAndVisible()
		window.layoutIfNeeded()
		try await waitUntil { coordinator.navigationController.visibleViewController?.view.window != nil }
		return window
	}

	private func waitUntil(_ condition: () -> Bool) async throws {
		for _ in 0..<200 {
			if condition() { return }
			try await Task.sleep(for: .milliseconds(10))
		}
		XCTFail("UIKit did not reach the expected state")
	}

	func testFinishRemovesChildAndReleasesScreen() async throws {
		let app = AppCoordinator()
		let window = try await host(app)
		app.showLogin(animated: false)
		try await waitUntil { app.navigationController.topViewController?.isViewLoaded == true && app.navigationController.topViewController?.view.window != nil }
		weak var child = app.children.first
		weak var screen = child?.root
		XCTAssertEqual(app.children.count, 1)
		XCTAssertEqual(app.navigationController.viewControllers.count, 2)
		autoreleasepool { app.children.first?.root.onFinish?() }
		try await waitUntil { screen == nil }
		XCTAssertTrue(app.children.isEmpty)
		XCTAssertEqual(app.navigationController.viewControllers.count, 1)
		XCTAssertNil(child)
		XCTAssertNil(screen)
		print("FLOW finish: stack=\(app.navigationController.viewControllers.count) children=\(app.children.count) childNil=\(child == nil) screenNil=\(screen == nil)")
		window.isHidden = true
	}

	func testPopRemovesChildWithoutCompletionCallback() async throws {
		let app = AppCoordinator()
		let window = try await host(app)
		app.showLogin(animated: false)
		try await waitUntil { app.navigationController.topViewController?.isViewLoaded == true && app.navigationController.topViewController?.view.window != nil }
		weak var child = app.children.first
		weak var screen = child?.root
		autoreleasepool { _ = app.navigationController.popViewController(animated: false) }
		try await waitUntil { screen == nil && app.children.isEmpty }
		XCTAssertTrue(app.children.isEmpty)
		XCTAssertNil(child)
		XCTAssertNil(screen)
		print("FLOW pop: children=\(app.children.count) childNil=\(child == nil) screenNil=\(screen == nil)")
		window.isHidden = true
	}

	func testReconcileKeepsAChildWhoseRootIsStillInTheStack() async throws {
		let app = AppCoordinator()
		let window = try await host(app)
		app.showLogin(animated: false)
		let screen = try XCTUnwrap(app.navigationController.topViewController)
		app.navigationController(app.navigationController, didShow: screen, animated: true)
		XCTAssertEqual(app.children.count, 1)
		app.showLogin(animated: false)
		XCTAssertEqual(app.children.count, 1)
		XCTAssertEqual(app.navigationController.viewControllers.count, 2)
		print("FLOW retained stack: children=1 duplicate start ignored")
		window.isHidden = true
	}

	func testLayoutAtWideNarrowAndLargeFontSizes() {
		for (width, fontSize): (CGFloat, CGFloat) in [(320, 17), (80, 17), (320, 34)] {
			let row = PriorityRow(fontSize: fontSize)
			row.frame = CGRect(x: 0, y: 0, width: width, height: 100)
			row.layoutIfNeeded()
			let natural = row.label.intrinsicContentSize.width
			XCTAssertEqual(row.label.frame.width, natural, accuracy: 0.01)
			XCTAssertEqual(row.field.frame.maxX, width - 16, accuracy: 0.01)
			XCTAssertFalse(row.hasAmbiguousLayout)
			XCTAssertFalse(row.label.hasAmbiguousLayout)
			XCTAssertFalse(row.field.hasAmbiguousLayout)
			print(String(format: "LAYOUT width=%.0f font=%.0f label=%.2f field=%.2f", width, fontSize, row.label.frame.width, row.field.frame.width))
		}
	}

	func testRequiredConflictAndAmbiguityAreDifferent() {
		let scene = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first!
		let window = UIWindow(windowScene: scene)
		let controller = UIViewController()
		window.rootViewController = controller
		window.makeKeyAndVisible()
		let parent = controller.view!
		let child = UIView()
		child.translatesAutoresizingMaskIntoConstraints = false
		parent.addSubview(child)
		NSLayoutConstraint.activate([
			child.leadingAnchor.constraint(equalTo: parent.leadingAnchor),
			child.topAnchor.constraint(equalTo: parent.topAnchor),
			child.heightAnchor.constraint(equalToConstant: 20)
		])
		parent.layoutIfNeeded()
		XCTAssertTrue(child.hasAmbiguousLayout)
		let width100 = child.widthAnchor.constraint(equalToConstant: 100)
		width100.identifier = "width-is-100"
		width100.isActive = true
		parent.layoutIfNeeded()
		XCTAssertFalse(child.hasAmbiguousLayout)
		let width200 = child.widthAnchor.constraint(equalToConstant: 200)
		width200.identifier = "width-is-200"
		width200.isActive = true
		parent.layoutIfNeeded()
		XCTAssertTrue(width100.isActive)
		XCTAssertTrue(width200.isActive)
		XCTAssertTrue(child.frame.width == 100 || child.frame.width == 200)
		print("LAYOUT missing width: ambiguous=true; conflicting widths: both constraints active, solver chooses one frame")
		width200.isActive = false
		window.isHidden = true
	}
}
