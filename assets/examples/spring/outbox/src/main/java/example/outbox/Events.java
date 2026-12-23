package example.outbox;

/** 방식마다 다른 리스너가 받도록 이벤트 타입을 나눴다. */
public final class Events {
	private Events() {
	}

	public record PlacedForPlainListener(long orderId, String item) {
	}

	public record PlacedForAfterCommit(long orderId, String item) {
	}

	public record PlacedForLogInListener(long orderId, String item) {
	}

	public record PlacedForLogRequiresNew(long orderId, String item) {
	}
}
