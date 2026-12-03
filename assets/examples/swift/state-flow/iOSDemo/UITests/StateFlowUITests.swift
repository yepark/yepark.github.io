import XCTest

@MainActor
final class StateFlowUITests: XCTestCase {
    func testProfileFailureAndRetryChangeVisibleUI() {
        let app = XCUIApplication()
        app.launch()
        let state = app.staticTexts["profileState"]
        XCTAssertTrue(state.waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["★ yep"].waitForExistence(timeout: 5))
        app.buttons["failProfile"].tap()
        XCTAssertTrue(app.staticTexts["프로필을 불러오지 못했습니다."].waitForExistence(timeout: 5))
        app.buttons["reloadProfile"].tap()
        XCTAssertTrue(app.staticTexts["★ yep"].waitForExistence(timeout: 5))
        print("UI PROFILE loaded -> failed -> loaded visible")
    }

    func testRealTypingAndExternalUpdateAcrossBridge() {
        let app = XCUIApplication()
        app.launch()
        app.tabBars.buttons["Bridge"].tap()
        let field = app.textFields["bridgedField"]
        XCTAssertTrue(field.waitForExistence(timeout: 5))
        field.tap()
        field.typeText("x")
        XCTAssertEqual(app.staticTexts["firstValue"].label, "First: firstx")
        app.buttons["externalChange"].tap()
        XCTAssertEqual(field.value as? String, "server")
        app.buttons["switchBinding"].tap()
        XCTAssertEqual(field.value as? String, "second")
        field.tap()
        field.typeText("y")
        XCTAssertEqual(app.staticTexts["secondValue"].label, "Second: secondy")
        XCTAssertEqual(app.staticTexts["firstValue"].label, "First: server")
        app.buttons["toggleField"].tap()
        XCTAssertFalse(field.exists)
        print("UI BRIDGE typing, SwiftUI write, Binding switch and removal passed")
    }
}
