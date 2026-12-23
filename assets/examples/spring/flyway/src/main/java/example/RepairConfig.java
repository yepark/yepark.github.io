package example;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.boot.flyway.autoconfigure.FlywayMigrationStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

// 실습용: demo.repair=true로 실행할 때만 repair() 후 migrate()를 부른다
@Configuration
@ConditionalOnProperty(name = "demo.repair", havingValue = "true")
class RepairConfig {
    @Bean
    FlywayMigrationStrategy repairThenMigrate() {
        return flyway -> {
            System.out.println("repair=" + flyway.repair().repairActions);
            flyway.migrate();
        };
    }
}
