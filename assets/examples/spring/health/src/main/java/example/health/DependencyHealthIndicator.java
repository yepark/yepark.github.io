package example.health;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.health.contributor.Health;
import org.springframework.boot.health.contributor.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("dependency")
public class DependencyHealthIndicator implements HealthIndicator {
  private final boolean available;

  public DependencyHealthIndicator(@Value("${demo.dependency-up:true}") boolean available) {
    this.available = available;
  }

  @Override
  public Health health() {
    return available
        ? Health.up().build()
        : Health.down().withDetail("reason", "demo dependency unavailable").build();
  }
}
