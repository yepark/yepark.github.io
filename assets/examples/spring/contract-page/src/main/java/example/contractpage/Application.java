package example.contractpage;

import java.time.Instant;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class Application {
  public static void main(String[] args) {
    SpringApplication.run(Application.class, args);
  }

  @Bean
  CommandLineRunner seed(NoteRepository notes) {
    return args -> {
      for (int i = 1; i <= 5; i++) {
        notes.save(new Note("note-" + i, Instant.parse("2026-12-02T00:00:00Z")));
      }
    };
  }
}
