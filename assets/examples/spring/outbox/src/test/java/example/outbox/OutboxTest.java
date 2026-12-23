package example.outbox;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(properties = "outbox.relay.scheduled=false")
class OutboxTest {
	@Autowired OrderService service;
	@Autowired OrderRepository orders;
	@Autowired OutboxRepository outbox;
	@Autowired NotificationLogRepository logs;
	@Autowired NotificationGateway gateway;
	@Autowired OutboxRelay relay;
	@Autowired RelayFault fault;

	@BeforeEach
	void clean() {
		orders.deleteAll();
		outbox.deleteAll();
		logs.deleteAll();
		gateway.reset();
		fault.crashNext(0);
	}

	private void print(String label) {
		System.out.printf("%s 주문 %d건, 알림 전송 %d번%n", label, orders.count(), gateway.deliveries());
	}

	@Test
	void plainListenerSendsEvenWhenTransactionRollsBack() {
		assertThatThrownBy(() -> service.placeWithPlainListener("원두 1kg", true))
			.hasMessage("재고가 부족합니다");
		print("[@EventListener, 롤백]");
		assertThat(orders.count()).isZero();
		assertThat(gateway.deliveries()).isEqualTo(1);
	}

	@Test
	void afterCommitListenerSkipsRolledBackTransaction() {
		assertThatThrownBy(() -> service.placeWithAfterCommit("원두 1kg", true));
		print("[AFTER_COMMIT, 롤백]");
		assertThat(gateway.deliveries()).isZero();

		service.placeWithAfterCommit("원두 1kg", false);
		print("[AFTER_COMMIT, 커밋]");
		assertThat(gateway.deliveries()).isEqualTo(1);
	}

	@Test
	void afterCommitListenerFailureLosesNotification() {
		gateway.failNext(1);
		String outcome;
		try {
			service.placeWithAfterCommit("원두 1kg", false);
			outcome = "호출한 쪽은 성공으로 받음";
		} catch (RuntimeException e) {
			outcome = "호출한 쪽에 예외 전달: " + e.getMessage();
		}
		print("[AFTER_COMMIT, 알림 서버 실패] " + outcome + " /");
		assertThat(orders.count()).isEqualTo(1);
		assertThat(gateway.deliveries()).isZero();
	}

	@Test
	void savingInAfterCommitListenerIsNotCommittedWithoutRequiresNew() {
		service.placeWithLogInListener("원두 1kg");
		long plain = logs.count();
		service.placeWithLogRequiresNew("원두 1kg");
		long total = logs.count();
		System.out.printf("[AFTER_COMMIT에서 저장] 그냥 save: 기록 %d건 / REQUIRES_NEW: 기록 %d건%n", plain, total - plain);
		assertThat(plain).isZero();
		assertThat(total - plain).isEqualTo(1);
	}

	@Test
	void outboxRollsBackTogetherWithOrder() {
		assertThatThrownBy(() -> service.placeWithOutbox("원두 1kg", true));
		System.out.printf("[아웃박스, 롤백] 주문 %d건, 아웃박스 %d건%n", orders.count(), outbox.count());
		assertThat(outbox.count()).isZero();
	}

	@Test
	void outboxRetriesUntilGatewayRecovers() {
		service.placeWithOutbox("원두 1kg", false);
		gateway.failNext(2);
		for (int run = 1; run <= 3; run++) {
			int sent = relay.relayOnce();
			OutboxEvent e = outbox.findAll().get(0);
			System.out.printf("[아웃박스, 알림 서버 2번 실패] 릴레이 %d회차: 보냄 %d, 상태 %s, 실패 %d번%n",
				run, sent, e.getStatus(), e.getAttempts());
		}
		assertThat(outbox.countByStatus(OutboxEvent.Status.SENT)).isEqualTo(1);
		assertThat(gateway.deliveries()).isEqualTo(1);
	}

	@Test
	void crashAfterSendCausesDuplicateDeliveryThatConsumerFiltersById() {
		service.placeWithOutbox("원두 1kg", false);
		fault.crashNext(1);
		assertThatThrownBy(() -> relay.relayOnce()).hasMessageContaining("기록하기 전에 중단");
		relay.relayOnce();
		System.out.printf("[아웃박스, 보낸 뒤 기록 전 중단] 전송 %d번, 받는 쪽이 처리한 이벤트 %d건, 상태 %s%n",
			gateway.deliveries(), gateway.processed(), outbox.findAll().get(0).getStatus());
		assertThat(gateway.deliveries()).isEqualTo(2);
		assertThat(gateway.processed()).isEqualTo(1);
	}
}
