package example.outbox;

import java.time.Clock;
import java.util.List;

import org.springframework.data.domain.Limit;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * 아웃박스에 쌓인 PENDING 메시지를 꺼내 보내고 SENT로 바꾼다.
 * 보내기에 실패하면 PENDING으로 두고 시도 횟수만 올려, 다음 실행에서 다시 보낸다.
 */
@Component
public class OutboxRelay {
	static final int BATCH = 50;

	private final OutboxRepository outbox;
	private final NotificationGateway gateway;
	private final TransactionTemplate tx;
	private final Clock clock;
	private final RelayFault fault;

	public OutboxRelay(OutboxRepository outbox, NotificationGateway gateway, TransactionTemplate tx, Clock clock,
			RelayFault fault) {
		this.outbox = outbox;
		this.gateway = gateway;
		this.tx = tx;
		this.clock = clock;
		this.fault = fault;
	}

	@Scheduled(fixedDelay = 1000)
	public void scheduled() {
		relayOnce();
	}

	/** 한 번 돌고, 보낸 건수를 돌려준다. */
	public synchronized int relayOnce() {
		List<OutboxEvent> pending = outbox.findByStatusOrderByCreatedAt(OutboxEvent.Status.PENDING, Limit.of(BATCH));
		int sent = 0;
		for (OutboxEvent event : pending) {
			try {
				gateway.send(event.getId(), event.getPayload());
			} catch (RuntimeException e) {
				tx.executeWithoutResult(s -> outbox.findById(event.getId()).orElseThrow().recordFailure());
				continue;
			}
			fault.afterSendBeforeMark();   // 테스트에서 "보냈는데 기록 전에 죽은" 상황을 만든다
			tx.executeWithoutResult(s -> outbox.findById(event.getId()).orElseThrow().markSent(clock.instant()));
			sent++;
		}
		return sent;
	}
}
