package example.outbox;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

/** 알림을 보냈다는 기록. 커밋 뒤 리스너에서 저장하면 어떻게 되는지 보려고 둔다. */
@Entity
public class NotificationLog {
	@Id
	@GeneratedValue
	private Long id;

	private long orderId;

	protected NotificationLog() {
	}

	public NotificationLog(long orderId) {
		this.orderId = orderId;
	}

	public long getOrderId() {
		return orderId;
	}
}
