package com.example.nplusone;

import static org.assertj.core.api.Assertions.assertThat;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.data.jpa.test.autoconfigure.DataJpaTest;

@DataJpaTest(properties = "spring.jpa.properties.hibernate.default_batch_fetch_size=100")
class BatchFetchTest {

    @Autowired LazyTodoRepository todos;
    @Autowired EntityManager em;
    @Autowired EntityManagerFactory factory;

    @Test
    void 묶어서_읽기() {
        for (int i = 0; i < 100; i++) {
            Category category = new Category("카테고리" + i);
            em.persist(category);
            em.persist(new LazyTodo("할 일" + i, category));
        }
        em.flush();
        em.clear();
        Statistics statistics = factory.unwrap(SessionFactory.class).getStatistics();
        statistics.clear();

        todos.findAll().forEach(todo -> todo.getCategory().getName());

        System.out.println("== 묶어서 읽기, 할 일 100개: SQL " + statistics.getPrepareStatementCount() + "번");
        assertThat(statistics.getPrepareStatementCount()).isEqualTo(2);
    }
}
