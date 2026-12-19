package example.idem;

import java.time.Instant;

import org.springframework.data.domain.Persistable;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Lob;
import jakarta.persistence.PostLoad;
import jakarta.persistence.PostPersist;
import jakarta.persistence.Transient;

/**
 * 멱등 키 하나에 대한 기록. 키가 기본 키라서 같은 키로 두 번 INSERT하면 두 번째가 실패한다.
 */
@Entity
public class IdempotencyRecord implements Persistable<String> {
	public enum Status {
		IN_PROGRESS, COMPLETED
	}

	@Id
	@Column(name = "idem_key", length = 255)
	private String key;

	@Column(nullable = false, length = 64)
	private String requestHash;

	@Enumerated(EnumType.STRING)
	@Column(nullable = false)
	private Status status;

	private Integer responseStatus;

	@Lob
	private String responseBody;

	@Column(nullable = false)
	private Instant createdAt;

	// 키를 직접 정하는 엔티티라서 Spring Data가 merge(SELECT 후 UPDATE)를 하지 않고
	// 항상 persist(INSERT)를 하도록 새 엔티티임을 알려 준다.
	@Transient
	private boolean isNew = true;

	protected IdempotencyRecord() {
	}

	public IdempotencyRecord(String key, String requestHash, Instant createdAt) {
		this.key = key;
		this.requestHash = requestHash;
		this.status = Status.IN_PROGRESS;
		this.createdAt = createdAt;
	}

	public void complete(int status, String body) {
		this.status = Status.COMPLETED;
		this.responseStatus = status;
		this.responseBody = body;
	}

	@PostLoad
	@PostPersist
	void markNotNew() {
		this.isNew = false;
	}

	@Override
	public String getId() {
		return key;
	}

	@Override
	public boolean isNew() {
		return isNew;
	}

	public String getRequestHash() {
		return requestHash;
	}

	public Status getStatus() {
		return status;
	}

	public Integer getResponseStatus() {
		return responseStatus;
	}

	public String getResponseBody() {
		return responseBody;
	}
}
