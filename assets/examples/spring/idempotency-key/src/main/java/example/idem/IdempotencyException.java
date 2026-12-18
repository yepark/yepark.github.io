package example.idem;

import org.springframework.http.HttpStatus;

public class IdempotencyException extends RuntimeException {
	private final HttpStatus status;

	public IdempotencyException(HttpStatus status, String detail) {
		super(detail);
		this.status = status;
	}

	public HttpStatus getStatus() {
		return status;
	}
}
