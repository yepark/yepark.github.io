import XCTest
@testable import StateFlowCore

@MainActor
final class ValueBoxTests: XCTestCase {
    func testInitialDeliveryAndIndependentCancellation() {
        let box = ValueBox("initial")
        var first: [String] = []
        var second: [String] = []
        let a = box.observe { first.append($0) }
        let b = box.observe { second.append($0) }
        box.value = "one"
        a.cancel()
        a.cancel()
        box.value = "two"
        XCTAssertEqual(first, ["initial", "one"])
        XCTAssertEqual(second, ["initial", "one", "two"])
        withExtendedLifetime(b) {}
        print("BOX initial+cancel twice: A=[initial, one], B=[initial, one, two]")
    }

    func testTokenDeinitStopsDelivery() {
        let box = ValueBox(0)
        var received: [Int] = []
        var token: ObservationToken? = box.observe { received.append($0) }
        XCTAssertNotNil(token)
        token = nil
        box.value = 1
        XCTAssertEqual(received, [0])
        print("BOX token deinit: no later delivery")
    }

    func testRemovingNextListenerDuringNotification() {
        let box = ValueBox(0)
        var b: ObservationToken?
        var received: [Int] = []
        let a = box.observe { if $0 == 1 { b?.cancel() } }
        b = box.observe { received.append($0) }
        box.value = 1
        XCTAssertEqual(received, [0])
        withExtendedLifetime(a) {}
        print("BOX remove during callback: cancelled listener skipped")
    }

    func testNewListenerReceivesInitialValueButNotCurrentEventTwice() {
        let box = ValueBox(0)
        var added: ObservationToken?
        var received: [Int] = []
        let first = box.observe {
            if $0 == 1 { added = box.observe { received.append($0) } }
        }
        box.value = 1
        box.value = 2
        XCTAssertEqual(received, [1, 2])
        withExtendedLifetime((first, added)) {}
        print("BOX add during callback: one initial delivery, next event delivered")
    }

    func testReentrantWritesAreDrainedAfterCurrentEvent() {
        let box = ValueBox(0)
        var order: [String] = []
        let a = box.observe {
            order.append("A" + String($0))
            if $0 == 1 { box.value = 2 }
        }
        let b = box.observe { order.append("B" + String($0)) }
        order.removeAll()
        box.value = 1
        XCTAssertEqual(order, ["A1", "B1", "A2", "B2"])
        withExtendedLifetime((a, b)) {}
        print("BOX nested writes: A1 B1 A2 B2")
    }

    func testTokenDoesNotKeepBoxAlive() {
        var box: ValueBox<Int>? = ValueBox(0)
        weak var weakBox = box
        let token = box!.observe { _ in }
        box = nil
        XCTAssertNil(weakBox)
        token.cancel()
        print("BOX weak cancellation capture: box released")
    }
}
