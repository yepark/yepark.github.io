package com.example.nplusone;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import java.util.function.Supplier;
import org.hibernate.LazyInitializationException;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.data.jpa.test.autoconfigure.DataJpaTest;

@DataJpaTest
class NPlusOneTest {

    @Autowired EagerTodoRepository eagerTodos;
    @Autowired LazyTodoRepository lazyTodos;
    @Autowired EntityManager em;
    @Autowired EntityManagerFactory factory;

    @Test
    void 기본_매핑() {
        save(2, 2);
        assertThat(count("기본 매핑, findAll", () -> eagerTodos.findAll())).isEqualTo(3);
    }

    @Test
    void 지연_로딩만_하고_이름은_읽지_않음() {
        save(2, 2);
        assertThat(count("LAZY, 이름을 읽지 않음", () -> lazyTodos.findAll())).isEqualTo(1);
    }

    @Test
    void 지연_로딩_뒤_이름을_읽음() {
        save(2, 2);
        assertThat(count("LAZY, 반복문에서 이름을 읽음", () -> lazyTodos.findAll().stream()
                .map(todo -> todo.getCategory().getName()).toList())).isEqualTo(3);
    }

    @Test
    void join_fetch() {
        save(2, 2);
        assertThat(count("join fetch", () -> lazyTodos.findAllWithCategory().stream()
                .map(todo -> todo.getCategory().getName()).toList())).isEqualTo(1);
    }

    @Test
    void entity_graph() {
        save(2, 2);
        assertThat(count("@EntityGraph", () -> lazyTodos.findAllWithGraph().stream()
                .map(todo -> todo.getCategory().getName()).toList())).isEqualTo(1);
    }

    @Test
    void DTO로_조회() {
        save(2, 2);
        assertThat(count("DTO", () -> lazyTodos.findRows())).isEqualTo(1);
    }

    @Test
    void 할_일_100개() {
        save(100, 100);
        assertThat(count("할 일 100개, 카테고리 100개", () -> eagerTodos.findAll())).isEqualTo(101);
    }

    @Test
    void 카테고리를_함께_씀() {
        save(100, 3);
        assertThat(count("할 일 100개, 카테고리 3개", () -> eagerTodos.findAll())).isEqualTo(4);
    }

    @Test
    void 영속성_컨텍스트를_비운_뒤_읽음() {
        save(1, 1);
        LazyTodo todo = lazyTodos.findAll().getFirst();
        em.clear();
        assertThatThrownBy(() -> todo.getCategory().getName())
                .isInstanceOf(LazyInitializationException.class)
                .satisfies(error -> System.out.println("[비운 뒤 읽음] " + error.getMessage()));
    }

    @Test
    void 카테고리가_없는_할_일() {
        em.persist(new LazyTodo("분류 없음", null));
        em.flush();
        em.clear();
        int fetched = lazyTodos.findAllWithCategory().size();
        int graph = lazyTodos.findAllWithGraph().size();
        int leftFetched = lazyTodos.findAllWithOptionalCategory().size();
        int rows = lazyTodos.findRows().size();
        var leftRows = lazyTodos.findRowsWithOptionalCategory();
        System.out.println("[카테고리 없는 할 일] join fetch " + fetched + "건, @EntityGraph " + graph
                + "건, left join fetch " + leftFetched + "건");
        System.out.println("[카테고리 없는 할 일] DTO join " + rows + "건, DTO left join " + leftRows);
        assertThat(fetched).isZero();
        assertThat(graph).isEqualTo(1);
        assertThat(leftFetched).isEqualTo(1);
        assertThat(rows).isZero();
        assertThat(leftRows).containsExactly(new TodoRow("분류 없음", null));
    }

    private void save(int todoCount, int categoryCount) {
        Category[] categories = new Category[categoryCount];
        for (int i = 0; i < categoryCount; i++) {
            categories[i] = new Category("카테고리" + i);
            em.persist(categories[i]);
        }
        for (int i = 0; i < todoCount; i++) {
            em.persist(new EagerTodo("할 일" + i, categories[i % categoryCount]));
            em.persist(new LazyTodo("할 일" + i, categories[i % categoryCount]));
        }
        em.flush();
        em.clear();
    }

    private long count(String name, Supplier<?> query) {
        Statistics statistics = factory.unwrap(SessionFactory.class).getStatistics();
        statistics.clear();
        System.out.println("== " + name);
        query.get();
        long count = statistics.getPrepareStatementCount();
        System.out.println("== 실행한 SQL " + count + "번");
        return count;
    }
}
