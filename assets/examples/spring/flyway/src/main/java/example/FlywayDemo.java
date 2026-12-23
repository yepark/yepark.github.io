package example;

import org.flywaydb.core.Flyway;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.simple.JdbcClient;

@SpringBootApplication
public class FlywayDemo {
    public static void main(String[] args) {
        SpringApplication.run(FlywayDemo.class, args);
    }

    @Bean
    ApplicationRunner inspectDatabase(JdbcClient jdbc, Flyway flyway) {
        return args -> {
            System.out.println("schema-version=" + flyway.info().current().getVersion());
            System.out.println("notes=" + jdbc.sql(
                "select * from notes order by id"
            ).query().listOfRows());
            System.out.println("history=" + jdbc.sql(
                "select \"version\", \"description\", \"success\" from \"flyway_schema_history\" order by \"installed_rank\""
            ).query().listOfRows());
        };
    }
}
