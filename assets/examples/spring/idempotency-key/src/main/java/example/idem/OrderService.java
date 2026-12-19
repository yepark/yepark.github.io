package example.idem;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.HexFormat;
import java.util.concurrent.TimeUnit;

import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpStatus;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

import tools.jackson.databind.json.JsonMapper;

@Service
public class OrderService {
	/** 이 예제가 정한 보관 기간. 클라이언트가 재시도를 멈추는 시간보다 길어야 한다. */
	static final Duration RETENTION = Duration.ofHours(24);

	private final OrderRepository orders;
	private final IdempotencyRecordRepository records;
	private final TransactionTemplate tx;
	private final ProcessingHook hook;
	private final JsonMapper json;
	private final Clock clock;

	public OrderService(OrderRepository orders, IdempotencyRecordRepository records, TransactionTemplate tx,
			ProcessingHook hook, JsonMapper json, Clock clock) {
		this.orders = orders;
		this.records = records;
		this.tx = tx;
		this.hook = hook;
		this.json = json;
		this.clock = clock;
	}

	/** 멱등 키 없이 만든다. 같은 요청을 다시 보내면 주문이 하나 더 생긴다. */
	public OrderResponse createWithoutKey(CreateOrderRequest request) {
		return tx.execute(status -> {
			hook.beforeSave(request);
			return toResponse(orders.save(new PurchaseOrder(request.item(), request.quantity())));
		});
	}

	public Outcome create(String key, CreateOrderRequest request) {
		String hash = fingerprint(request);

		// 1. 키 선점: 짧은 트랜잭션으로 IN_PROGRESS 기록을 먼저 커밋한다
		try {
			tx.executeWithoutResult(status ->
				records.saveAndFlush(new IdempotencyRecord(key, hash, clock.instant())));
		} catch (DataIntegrityViolationException alreadyClaimed) {
			return existing(key, hash);
		}

		// 2. 처리: 주문 저장과 응답 기록을 한 트랜잭션에 묶는다
		try {
			return tx.execute(status -> {
				hook.beforeSave(request);
				PurchaseOrder order = orders.save(new PurchaseOrder(request.item(), request.quantity()));
				String body = json.writeValueAsString(toResponse(order));
				records.findById(key).orElseThrow().complete(201, body);
				return new Outcome(201, body, false);
			});
		} catch (RuntimeException failure) {
			// 3. 실패: 기록을 지워 같은 키로 다시 시도할 수 있게 한다
			tx.executeWithoutResult(status -> records.deleteById(key));
			throw failure;
		}
	}

	private Outcome existing(String key, String hash) {
		IdempotencyRecord record = records.findById(key).orElse(null);
		if (record == null) {
			// 먼저 온 요청이 실패해 기록을 지운 직후다
			throw new IdempotencyException(HttpStatus.CONFLICT, "같은 키의 요청이 방금 실패했습니다. 다시 시도해 주세요.");
		}
		if (!record.getRequestHash().equals(hash)) {
			throw new IdempotencyException(HttpStatus.UNPROCESSABLE_CONTENT,
				"이 Idempotency-Key는 다른 내용의 요청에 이미 쓰였습니다.");
		}
		if (record.getStatus() == IdempotencyRecord.Status.IN_PROGRESS) {
			throw new IdempotencyException(HttpStatus.CONFLICT, "같은 키의 요청을 아직 처리하고 있습니다.");
		}
		return new Outcome(record.getResponseStatus(), record.getResponseBody(), true);
	}

	@Scheduled(fixedDelay = 1, timeUnit = TimeUnit.HOURS)
	public void purgeExpired() {
		purgeCreatedBefore(clock.instant().minus(RETENTION));
	}

	int purgeCreatedBefore(Instant cutoff) {
		return records.deleteCreatedBefore(cutoff);
	}

	/** 요청 본문의 지문. 같은 키로 다른 내용이 오는 것을 알아내는 데 쓴다. */
	static String fingerprint(CreateOrderRequest request) {
		String canonical = request.item() + "\n" + request.quantity();
		try {
			byte[] digest = MessageDigest.getInstance("SHA-256").digest(canonical.getBytes(StandardCharsets.UTF_8));
			return HexFormat.of().formatHex(digest);
		} catch (NoSuchAlgorithmException e) {
			throw new IllegalStateException(e);
		}
	}

	private static OrderResponse toResponse(PurchaseOrder order) {
		return new OrderResponse(order.getId(), order.getItem(), order.getQuantity());
	}
}
