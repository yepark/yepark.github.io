package example.outbox;

import java.time.Clock;
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
	private final OrderRepository orders;
	private final OutboxRepository outbox;
	private final ApplicationEventPublisher events;
	private final Clock clock;

	public OrderService(OrderRepository orders, OutboxRepository outbox, ApplicationEventPublisher events, Clock clock) {
		this.orders = orders;
		this.outbox = outbox;
		this.events = events;
		this.clock = clock;
	}

	/** failAfterPublish가 true면 이벤트를 발행한 뒤 예외를 던져 트랜잭션을 롤백한다(예: 재고 확인 실패). */
	@Transactional
	public long placeWithPlainListener(String item, boolean failAfterPublish) {
		PurchaseOrder order = orders.save(new PurchaseOrder(item));
		events.publishEvent(new Events.PlacedForPlainListener(order.getId(), item));
		failIf(failAfterPublish);
		return order.getId();
	}

	@Transactional
	public long placeWithAfterCommit(String item, boolean failAfterPublish) {
		PurchaseOrder order = orders.save(new PurchaseOrder(item));
		events.publishEvent(new Events.PlacedForAfterCommit(order.getId(), item));
		failIf(failAfterPublish);
		return order.getId();
	}

	@Transactional
	public long placeWithLogInListener(String item) {
		PurchaseOrder order = orders.save(new PurchaseOrder(item));
		events.publishEvent(new Events.PlacedForLogInListener(order.getId(), item));
		return order.getId();
	}

	@Transactional
	public long placeWithLogRequiresNew(String item) {
		PurchaseOrder order = orders.save(new PurchaseOrder(item));
		events.publishEvent(new Events.PlacedForLogRequiresNew(order.getId(), item));
		return order.getId();
	}

	/** 아웃박스: 주문과 "보낼 메시지"를 한 트랜잭션에 저장한다. 실제 전송은 OutboxRelay가 한다. */
	@Transactional
	public long placeWithOutbox(String item, boolean failAfterSave) {
		PurchaseOrder order = orders.save(new PurchaseOrder(item));
		String message = "주문 " + order.getId() + " 접수: " + item;
		outbox.save(new OutboxEvent(UUID.randomUUID().toString(), "OrderPlaced", message, clock.instant()));
		failIf(failAfterSave);
		return order.getId();
	}

	private static void failIf(boolean fail) {
		if (fail) {
			throw new IllegalStateException("재고가 부족합니다");
		}
	}
}
