package example.outbox;

import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.stereotype.Component;

/** 보낸 직후, SENT로 기록하기 전에 프로세스가 죽는 경우를 흉내 낸다. 기본은 아무 일도 없다. */
@Component
public class RelayFault {
	private final AtomicInteger crashes = new AtomicInteger();

	public void crashNext(int times) {
		crashes.set(times);
	}

	void afterSendBeforeMark() {
		if (crashes.getAndUpdate(n -> Math.max(0, n - 1)) > 0) {
			throw new IllegalStateException("보낸 뒤 기록하기 전에 중단됨");
		}
	}
}
