package example.idem;

/** 결제·재고 같은 바깥 시스템이 응답하지 않을 때. 클라이언트가 다시 시도해도 되는 실패다. */
public class UpstreamUnavailableException extends RuntimeException {
	public UpstreamUnavailableException(String message) {
		super(message);
	}
}
