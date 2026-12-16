package example.lock;

import java.util.NoSuchElementException;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TodoService {
	private final TodoRepository todos;

	public TodoService(TodoRepository todos) {
		this.todos = todos;
	}

	@Transactional(readOnly = true)
	public Todo get(long id) {
		return todos.findById(id).orElseThrow(NoSuchElementException::new);
	}

	@Transactional
	public Todo update(long id, long expectedVersion, String title, boolean done) {
		Todo todo = todos.findById(id).orElseThrow(NoSuchElementException::new);
		if (todo.getVersion() != expectedVersion) {
			throw new StaleVersionException(expectedVersion, todo.getVersion());
		}
		todo.setTitle(title);
		todo.setDone(done);
		todos.flush(); // 커밋 전에 UPDATE를 보내 새 version을 응답에 담는다
		return todo;
	}

	// 흔한 실수: 클라이언트가 보낸 version을 영속 엔티티에 덮어쓴다
	@Transactional
	public Todo updateByOverwritingVersion(long id, long clientVersion, String title) {
		Todo todo = todos.findById(id).orElseThrow(NoSuchElementException::new);
		todo.overwriteVersionForDemo(clientVersion);
		todo.setTitle(title);
		todos.flush();
		return todo;
	}
}
