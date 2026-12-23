package example.outbox;

import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Component
public class NotificationLogWriter {
	private final NotificationLogRepository logs;

	public NotificationLogWriter(NotificationLogRepository logs) {
		this.logs = logs;
	}

	@Transactional(propagation = Propagation.REQUIRES_NEW)
	public void write(long orderId) {
		logs.save(new NotificationLog(orderId));
	}
}
