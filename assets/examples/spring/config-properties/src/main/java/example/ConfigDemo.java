package example;

import java.time.Duration;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

import org.hibernate.validator.constraints.time.DurationMin;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.validation.annotation.Validated;

@SpringBootApplication
@EnableConfigurationProperties(NotesSettings.class)
public class ConfigDemo {
    public static void main(String[] args) {
        SpringApplication.run(ConfigDemo.class, args);
    }

    @Bean
    ApplicationRunner printSettings(NotesSettings settings) {
        return args -> System.out.printf(
            "timeout-ms=%d, max-retries=%d%n",
            settings.timeout().toMillis(), settings.maxRetries()
        );
    }
}

@Validated
@ConfigurationProperties(prefix = "notes", ignoreUnknownFields = false)
record NotesSettings(
    @NotNull @DurationMin(millis = 1) Duration timeout,
    @NotNull @Min(0) Integer maxRetries
) {}
