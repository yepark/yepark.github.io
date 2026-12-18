package example.idem;

import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AppConfig {
	@Bean
	Clock clock() {
		return Clock.systemUTC();
	}

	/** 기본은 아무것도 하지 않는다. */
	@Bean
	ProcessingHook processingHook() {
		return request -> {
		};
	}
}
