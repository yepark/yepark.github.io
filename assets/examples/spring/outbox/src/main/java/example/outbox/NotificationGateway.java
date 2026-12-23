package example.outbox;

import java.util.List;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.stereotype.Component;

/**
 * 바깥 알림 서버를 흉내 낸다. 받은 메시지를 모두 기록하고, 이벤트 ID로 중복을 걸러 "처리한 것"을 따로 센다.
 * failNext가 0보다 크면 그만큼 연달아 실패한다.
 */
@Component
public class NotificationGateway {
	private final List<String> deliveries = new CopyOnWriteArrayList<>();
	private final Set<String> processedIds = ConcurrentHashMap.newKeySet();
	private final AtomicInteger failNext = new AtomicInteger();

	public void send(String eventId, String message) {
		if (failNext.getAndUpdate(n -> Math.max(0, n - 1)) > 0) {
			throw new IllegalStateException("알림 서버가 응답하지 않습니다");
		}
		deliveries.add(message);
		processedIds.add(eventId);   // 받는 쪽: 같은 ID는 한 번만 처리한다
	}

	public void failNext(int times) {
		failNext.set(times);
	}

	public int deliveries() {
		return deliveries.size();
	}

	public int processed() {
		return processedIds.size();
	}

	public void reset() {
		deliveries.clear();
		processedIds.clear();
		failNext.set(0);
	}
}
