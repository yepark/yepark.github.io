package com.example.nplusone;

import org.springframework.data.jpa.repository.JpaRepository;

public interface EagerTodoRepository extends JpaRepository<EagerTodo, Long> {
}
