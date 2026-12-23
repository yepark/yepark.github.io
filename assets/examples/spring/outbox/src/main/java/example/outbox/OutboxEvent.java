package example.outbox;

import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;

/** 주문과 같은 트랜잭션에 저장하는 "보내야 할 메시지" 한 건. */
@Entity
public class OutboxEvent {
	public enum Status {
		PENDING, SENT
	}

	@Id
	private String id;          // 받는 쪽이 중복을 거를 때 쓰는 이벤트 ID

	@Column(nullable = false)
	private String type;

	@Column(nullable = false, length = 1000)
	private String payload;

	@Enumerated(EnumType.STRING)
	@Column(nullable = false)
	private Status status = Status.PENDING;

	private int attempts;

	@Column(nullable = false)
	private Instant createdAt;

	private Instant sentAt;

	protected OutboxEvent() {
	}

	public OutboxEvent(String id, String type, String payload, Instant createdAt) {
		this.id = id;
		this.type = type;
		this.payload = payload;
		this.createdAt = createdAt;
	}

	public void markSent(Instant at) {
		this.status = Status.SENT;
		this.sentAt = at;
	}

	public void recordFailure() {
		this.attempts++;
	}

	public String getId() {
		return id;
	}

	public String getType() {
		return type;
	}

	public String getPayload() {
		return payload;
	}

	public Status getStatus() {
		return status;
	}

	public int getAttempts() {
		return attempts;
	}
}
