package example.outbox;

import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class Listeners {
	private final NotificationGateway gateway;
	private final NotificationLogRepository logs;
	private final NotificationLogWriter writer;

	public Listeners(NotificationGateway gateway, NotificationLogRepository logs, NotificationLogWriter writer) {
		this.gateway = gateway;
		this.logs = logs;
		this.writer = writer;
	}

	/** 1. 발행한 그 자리에서, 트랜잭션이 끝나기 전에 바로 실행된다. */
	@EventListener
	void plain(Events.PlacedForPlainListener e) {
		gateway.send("plain-" + e.orderId(), "주문 " + e.orderId() + " 접수: " + e.item());
	}

	/** 2. 커밋이 성공한 뒤에만 실행된다(기본 단계 AFTER_COMMIT). */
	@TransactionalEventListener
	void afterCommit(Events.PlacedForAfterCommit e) {
		gateway.send("after-" + e.orderId(), "주문 " + e.orderId() + " 접수: " + e.item());
	}

	/** 3. 커밋 뒤 리스너에서 그냥 저장한다. 원래 트랜잭션에 참여하지만 다시 커밋되지 않는다. */
	@TransactionalEventListener
	void logInListener(Events.PlacedForLogInListener e) {
		logs.save(new NotificationLog(e.orderId()));
	}

	/** 4. 같은 저장을 REQUIRES_NEW 메서드로 한다. 새 트랜잭션이 따로 커밋된다. */
	@TransactionalEventListener
	void logRequiresNew(Events.PlacedForLogRequiresNew e) {
		writer.write(e.orderId());
	}
}
