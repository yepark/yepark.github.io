package example.lock;

public class StaleVersionException extends RuntimeException {
	public StaleVersionException(long expected, long current) {
		super("expected version " + expected + " but was " + current);
	}
}
