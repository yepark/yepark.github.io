package example.idem;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

/** 테스트에서 처리 도중에 멈추거나 실패하게 만드는 훅. */
class ControllableHook implements ProcessingHook {
	volatile CountDownLatch entered = new CountDownLatch(0);
	volatile CountDownLatch release = new CountDownLatch(0);
	final AtomicInteger failuresLeft = new AtomicInteger();

	void reset() {
		entered = new CountDownLatch(0);
		release = new CountDownLatch(0);
		failuresLeft.set(0);
	}

	@Override
	public void beforeSave(CreateOrderRequest request) {
		entered.countDown();
		try {
			if (!release.await(5, TimeUnit.SECONDS)) {
				throw new IllegalStateException("release 대기 시간 초과");
			}
		} catch (InterruptedException e) {
			Thread.currentThread().interrupt();
			throw new IllegalStateException(e);
		}
		if (failuresLeft.getAndUpdate(n -> Math.max(0, n - 1)) > 0) {
			throw new UpstreamUnavailableException("재고 서버가 응답하지 않습니다.");
		}
	}

	@TestConfiguration
	static class Config {
		@Bean
		@Primary
		ControllableHook controllableHook() {
			return new ControllableHook();
		}
	}
}
