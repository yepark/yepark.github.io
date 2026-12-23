package example.outbox;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

/** 테스트는 릴레이를 직접 부르므로 outbox.relay.scheduled=false로 끈다. */
@Configuration
@EnableScheduling
@ConditionalOnProperty(name = "outbox.relay.scheduled", havingValue = "true", matchIfMissing = true)
class SchedulingConfig {
}
