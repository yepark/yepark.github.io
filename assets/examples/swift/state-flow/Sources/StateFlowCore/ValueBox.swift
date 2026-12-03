import Foundation

@MainActor
public final class ObservationToken {
    private var cancellation: (() -> Void)?

    init(_ cancellation: @escaping () -> Void) {
        self.cancellation = cancellation
    }

    public func cancel() {
        let action = cancellation
        cancellation = nil
        action?()
    }

    isolated deinit {
        cancellation?()
    }
}

@MainActor
public final class ValueBox<Value> {
    public typealias Listener = @MainActor (Value) -> Void
    private var listeners: [UUID: Listener] = [:]
    private var order: [UUID] = []
    private var pending: [Value] = []
    private var isDelivering = false
    private var storedValue: Value

    public init(_ value: Value) {
        storedValue = value
    }

    public var value: Value {
        get { storedValue }
        set {
            storedValue = newValue
            pending.append(newValue)
            drain()
        }
    }

    public func observe(_ listener: @escaping Listener) -> ObservationToken {
        let id = UUID()
        listeners[id] = listener
        order.append(id)
        let token = ObservationToken { [weak self] in
            self?.listeners.removeValue(forKey: id)
            self?.order.removeAll { $0 == id }
        }
        listener(storedValue)
        return token
    }

    private func drain() {
        guard !isDelivering else { return }
        isDelivering = true
        defer { isDelivering = false }
        var index = 0
        while index < pending.count {
            let event = pending[index]
            index += 1
            let ids = order
            for id in ids {
                listeners[id]?(event)
            }
        }
        pending.removeAll(keepingCapacity: true)
    }
}
