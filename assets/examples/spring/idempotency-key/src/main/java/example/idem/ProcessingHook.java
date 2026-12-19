package example.idem;

/**
 * 주문을 만드는 도중에 끼어드는 지점. 실제 앱이라면 결제나 재고 서버 호출이 있을 자리다.
 * 테스트에서 이 지점을 멈추거나 실패시켜 동시 요청과 장애를 재현한다.
 */
@FunctionalInterface
public interface ProcessingHook {
	void beforeSave(CreateOrderRequest request);
}
