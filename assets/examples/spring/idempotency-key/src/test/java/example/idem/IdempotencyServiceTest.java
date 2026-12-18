package example.idem;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpStatus;

@SpringBootTest
@Import(ControllableHook.Config.class)
class IdempotencyServiceTest {
	static final CreateOrderRequest COFFEE = new CreateOrderRequest("원두 1kg", 1);

	@Autowired OrderService service;
	@Autowired OrderRepository orders;
	@Autowired IdempotencyRecordRepository records;
	@Autowired ControllableHook hook;

	@BeforeEach
	void clean() {
		orders.deleteAll();
		records.deleteAll();
		hook.reset();
	}

	@Test
	void concurrentSameKeyGets409() throws Exception {
		hook.entered = new CountDownLatch(1);
		hook.release = new CountDownLatch(1);

		// A는 키를 선점한 뒤 처리 도중에 멈춘다
		CompletableFuture<Outcome> a = CompletableFuture.supplyAsync(() -> service.create("k-race", COFFEE));
		assertThat(hook.entered.await(5, TimeUnit.SECONDS)).isTrue();

		// A가 끝나기 전에 같은 키로 B가 온다
		assertThatThrownBy(() -> service.create("k-race", COFFEE))
			.isInstanceOfSatisfying(IdempotencyException.class, e -> {
				System.out.println("[동시 요청] B: " + e.getStatus().value() + " " + e.getMessage());
				assertThat(e.getStatus()).isEqualTo(HttpStatus.CONFLICT);
			});

		hook.release.countDown();
		Outcome first = a.get(5, TimeUnit.SECONDS);
		System.out.println("[동시 요청] A: " + first.status() + " " + first.body());

		// A가 끝난 뒤 다시 보내면 A의 응답을 그대로 받는다
		Outcome retry = service.create("k-race", COFFEE);
		System.out.println("[동시 요청] B 재시도: " + retry.status() + " replayed=" + retry.replayed());
		System.out.println("[동시 요청] 주문 " + orders.count() + "건");
		assertThat(retry.body()).isEqualTo(first.body());
		assertThat(orders.count()).isEqualTo(1);
	}

	@Test
	void failureReleasesKeySoRetrySucceeds() {
		hook.failuresLeft.set(1);

		assertThatThrownBy(() -> service.create("k-fail", COFFEE))
			.isInstanceOf(UpstreamUnavailableException.class);
		System.out.println("[실패 후 재시도] 1번째: 실패, 주문 " + orders.count() + "건, 키 기록 "
			+ (records.existsById("k-fail") ? "있음" : "없음"));

		Outcome retry = service.create("k-fail", COFFEE);
		System.out.println("[실패 후 재시도] 2번째: " + retry.status() + " replayed=" + retry.replayed()
			+ ", 주문 " + orders.count() + "건");
		assertThat(retry.status()).isEqualTo(201);
		assertThat(orders.count()).isEqualTo(1);
	}

	@Test
	void expiredRecordsArePurged() {
		Instant now = Instant.now();
		records.save(new IdempotencyRecord("k-old", "h", now.minus(Duration.ofHours(25))));
		records.save(new IdempotencyRecord("k-new", "h", now.minus(Duration.ofHours(1))));

		int deleted = service.purgeCreatedBefore(now.minus(OrderService.RETENTION));
		System.out.println("[보관 기간] 24시간 지난 기록 " + deleted + "건 삭제, 남은 키 " + records.findAll().stream()
			.map(IdempotencyRecord::getId).toList());
		assertThat(deleted).isEqualTo(1);
		assertThat(records.existsById("k-new")).isTrue();
	}
}
