package example.lock;

import org.springframework.data.jpa.repository.JpaRepository;

public interface PlainTodoRepository extends JpaRepository<PlainTodo, Long> {
}
