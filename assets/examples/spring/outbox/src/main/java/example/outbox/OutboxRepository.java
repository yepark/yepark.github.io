package example.outbox;

import java.util.List;

import org.springframework.data.domain.Limit;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OutboxRepository extends JpaRepository<OutboxEvent, String> {
	List<OutboxEvent> findByStatusOrderByCreatedAt(OutboxEvent.Status status, Limit limit);

	long countByStatus(OutboxEvent.Status status);
}
