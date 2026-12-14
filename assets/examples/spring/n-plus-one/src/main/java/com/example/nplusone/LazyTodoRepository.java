package com.example.nplusone;

import java.util.List;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

public interface LazyTodoRepository extends JpaRepository<LazyTodo, Long> {

    @Query("select t from LazyTodo t join fetch t.category")
    List<LazyTodo> findAllWithCategory();

    @Query("select t from LazyTodo t left join fetch t.category")
    List<LazyTodo> findAllWithOptionalCategory();

    @EntityGraph(attributePaths = "category")
    @Query("select t from LazyTodo t")
    List<LazyTodo> findAllWithGraph();

    @Query("select new com.example.nplusone.TodoRow(t.title, c.name) from LazyTodo t join t.category c")
    List<TodoRow> findRows();

    @Query("select new com.example.nplusone.TodoRow(t.title, c.name) from LazyTodo t left join t.category c")
    List<TodoRow> findRowsWithOptionalCategory();
}
