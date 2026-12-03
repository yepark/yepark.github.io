import XCTest
import SwiftUI
@testable import StateFlowDemo

@MainActor
@Observable
final class BridgeHarnessModel {
    var first = "first"
    var second = "second"
    var editingSecond = false
    var visible = true
}

@MainActor
struct BridgeHarness: View {
    @Bindable var model: BridgeHarnessModel
    var body: some View {
        if model.visible {
            BoundTextField(text: model.editingSecond ? $model.second : $model.first)
        }
    }
}

@MainActor
final class BridgeTests: XCTestCase {
    private func field(in view: UIView) -> UITextField? {
        if let textField = view as? UITextField { return textField }
        for child in view.subviews {
            if let found = field(in: child) { return found }
        }
        return nil
    }

    private func waitUntil(_ condition: () -> Bool) async throws {
        for _ in 0..<200 {
            if condition() { return }
            try await Task.sleep(for: .milliseconds(10))
        }
        XCTFail("UIKit/SwiftUI update did not settle")
    }

    func testUIKitEditsAndSwiftUIWritesTravelBothWays() async throws {
        let model = BridgeHarnessModel()
        let host = UIHostingController(rootView: BridgeHarness(model: model))
        let scene = try XCTUnwrap(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        window.frame = scene.coordinateSpace.bounds
        window.rootViewController = host
        window.makeKeyAndVisible()
        host.view.layoutIfNeeded()
        defer { window.isHidden = true }
        try await waitUntil { self.field(in: host.view) != nil }
        let field = try XCTUnwrap(field(in: host.view))
        XCTAssertEqual(field.text, "first")
        field.text = "typed"
        field.sendActions(for: .editingChanged)
        XCTAssertEqual(model.first, "typed")
        model.first = "server"
        try await waitUntil { field.text == "server" }
        XCTAssertEqual(field.text, "server")
        print("BRIDGE UIKit -> Binding=typed; SwiftUI -> UIKit=server")
    }

    func testExistingCoordinatorUsesLatestBinding() async throws {
        let model = BridgeHarnessModel()
        let host = UIHostingController(rootView: BridgeHarness(model: model))
        let scene = try XCTUnwrap(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        window.frame = scene.coordinateSpace.bounds
        window.rootViewController = host
        window.makeKeyAndVisible()
        host.view.layoutIfNeeded()
        defer { window.isHidden = true }
        try await waitUntil { self.field(in: host.view) != nil }
        let field = try XCTUnwrap(field(in: host.view))
        model.editingSecond = true
        try await waitUntil { field.text == "second" }
        field.text = "changed second"
        field.sendActions(for: .editingChanged)
        XCTAssertEqual(model.first, "first")
        XCTAssertEqual(model.second, "changed second")
        print("BRIDGE replaced Binding: first unchanged, second updated")
    }

    func testRemovalClearsTargetAndDelegate() async throws {
        let model = BridgeHarnessModel()
        let host = UIHostingController(rootView: BridgeHarness(model: model))
        let scene = try XCTUnwrap(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        window.frame = scene.coordinateSpace.bounds
        window.rootViewController = host
        window.makeKeyAndVisible()
        host.view.layoutIfNeeded()
        defer { window.isHidden = true }
        try await waitUntil { self.field(in: host.view) != nil }
        let field = try XCTUnwrap(field(in: host.view))
        XCTAssertNotNil(field.delegate)
        XCTAssertFalse(field.allTargets.isEmpty)
        model.visible = false
        try await waitUntil { field.delegate == nil }
        XCTAssertTrue(field.allTargets.isEmpty)
        field.text = "late"
        field.sendActions(for: .editingChanged)
        XCTAssertEqual(model.first, "first")
        print("BRIDGE dismantle: target/delegate removed, late event ignored")
    }

    func testUIKitContainerOwnsHostingController() {
        let parent = ProfileHostController()
        parent.loadViewIfNeeded()
        XCTAssertEqual(parent.children.count, 1)
        XCTAssertTrue(parent.children[0].view.superview === parent.view)
        XCTAssertTrue(parent.children[0].parent === parent)
        print("HOST UIKit containment: child and view attached")
    }
}
