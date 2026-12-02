package example.contractpage;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.time.Instant;
import java.util.*;
import org.hibernate.resource.jdbc.spi.StatementInspector;
import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.hibernate.autoconfigure.HibernatePropertiesCustomizer;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Import(PaginationTest.SqlConfig.class)
class PaginationTest {
  @Autowired MockMvc mvc;
  @Autowired NoteRepository notes;
  static final List<String> sql = new ArrayList<>();

  @TestConfiguration
  static class SqlConfig {
    @Bean
    HibernatePropertiesCustomizer captureSql() {
      return properties ->
          properties.put(
              "hibernate.session_factory.statement_inspector",
              (StatementInspector)
                  statement -> {
                    sql.add(statement);
                    return statement;
                  });
    }
  }

  @BeforeEach
  void seed() {
    notes.deleteAll();
    for (int i = 1; i <= 5; i++) {
      notes.save(new Note("same-" + i, Instant.parse("2026-12-02T00:00:00Z")));
    }
    sql.clear();
  }

  @Test
  void pageCountsAndOrders() throws Exception {
    mvc.perform(get("/notes"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.content[0].title").value("same-5"))
        .andExpect(jsonPath("$.content[1].title").value("same-4"))
        .andExpect(jsonPath("$.totalElements").value(5))
        .andExpect(jsonPath("$.totalPages").value(3));
    assertThat(sql).anyMatch(s -> s.toLowerCase().contains("count("));
    sql.forEach(s -> System.out.println("PAGE SQL: " + s));
    mvc.perform(get("/notes").param("page", "1"))
        .andExpect(jsonPath("$.content[0].title").value("same-3"))
        .andExpect(jsonPath("$.content[1].title").value("same-2"));
  }

  @Test
  void sliceDoesNotCount() throws Exception {
    mvc.perform(get("/notes/slice"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.content[0].title").value("same-5"))
        .andExpect(jsonPath("$.hasNext").value(true))
        .andExpect(jsonPath("$.totalElements").doesNotExist());
    assertThat(sql).noneMatch(s -> s.toLowerCase().contains("count("));
    assertThat(sql).hasSize(1);
    sql.forEach(s -> System.out.println("SLICE SQL: " + s));
    mvc.perform(get("/notes/slice").param("page", "2"))
        .andExpect(jsonPath("$.content.length()").value(1))
        .andExpect(jsonPath("$.hasNext").value(false));
  }
}
