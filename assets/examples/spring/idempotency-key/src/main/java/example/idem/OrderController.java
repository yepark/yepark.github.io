package example.idem;

import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {
	static final String KEY_HEADER = "Idempotency-Key";
	/** 저장해 둔 응답을 다시 보낼 때 이 예제가 붙이는 헤더. 표준 헤더가 아니다. */
	static final String REPLAYED_HEADER = "Idempotency-Replayed";

	private final OrderService service;

	public OrderController(OrderService service) {
		this.service = service;
	}

	@PostMapping("/plain-orders")
	ResponseEntity<OrderResponse> createPlain(@RequestBody CreateOrderRequest request) {
		return ResponseEntity.status(HttpStatus.CREATED).body(service.createWithoutKey(request));
	}

	@PostMapping("/orders")
	ResponseEntity<String> create(@RequestHeader(name = KEY_HEADER, required = false) String rawKey,
			@RequestBody CreateOrderRequest request) {
		Outcome outcome = service.create(parseKey(rawKey), request);
		ResponseEntity.BodyBuilder response = ResponseEntity.status(outcome.status())
			.contentType(MediaType.APPLICATION_JSON);
		if (outcome.replayed()) {
			response.header(REPLAYED_HEADER, "true");
		}
		return response.body(outcome.body());
	}

	/** 초안은 값을 Structured Field의 String, 즉 큰따옴표로 감싼 문자열로 정한다. */
	static String parseKey(String raw) {
		if (raw == null || raw.isBlank()) {
			throw new IdempotencyException(HttpStatus.BAD_REQUEST, "Idempotency-Key 헤더가 필요합니다.");
		}
		String value = raw.strip();
		if (value.length() >= 2 && value.startsWith("\"") && value.endsWith("\"")) {
			value = value.substring(1, value.length() - 1);
		}
		if (value.isEmpty() || value.length() > 255) {
			throw new IdempotencyException(HttpStatus.BAD_REQUEST, "Idempotency-Key는 1자 이상 255자 이하여야 합니다.");
		}
		return value;
	}

	@ExceptionHandler(IdempotencyException.class)
	ProblemDetail idempotency(IdempotencyException e) {
		return ProblemDetail.forStatusAndDetail(e.getStatus(), e.getMessage());
	}

	@ExceptionHandler(UpstreamUnavailableException.class)
	ProblemDetail upstream(UpstreamUnavailableException e) {
		return ProblemDetail.forStatusAndDetail(HttpStatus.SERVICE_UNAVAILABLE, e.getMessage());
	}
}
