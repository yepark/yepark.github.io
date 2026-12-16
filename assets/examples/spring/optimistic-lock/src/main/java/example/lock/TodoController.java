package example.lock;

import java.util.NoSuchElementException;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.orm.ObjectOptimisticLockingFailureException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/todos")
public class TodoController {
	record TodoBody(long id, String title, boolean done) {
	}

	record UpdateRequest(String title, boolean done) {
	}

	private final TodoService service;

	public TodoController(TodoService service) {
		this.service = service;
	}

	@GetMapping("/{id}")
	ResponseEntity<TodoBody> get(@PathVariable long id) {
		return withEtag(service.get(id));
	}

	@PutMapping("/{id}")
	ResponseEntity<?> update(@PathVariable long id,
			@RequestHeader(name = "If-Match", required = false) String ifMatch,
			@RequestBody UpdateRequest request) {
		if (ifMatch == null) {
			ProblemDetail problem = ProblemDetail.forStatusAndDetail(
				HttpStatus.PRECONDITION_REQUIRED, "If-Match header is required");
			return ResponseEntity.status(HttpStatus.PRECONDITION_REQUIRED).body(problem);
		}
		long expected = parseEtag(ifMatch);
		return withEtag(service.update(id, expected, request.title(), request.done()));
	}

	private static ResponseEntity<TodoBody> withEtag(Todo todo) {
		return ResponseEntity.ok()
			.eTag("\"" + todo.getVersion() + "\"")
			.body(new TodoBody(todo.getId(), todo.getTitle(), todo.isDone()));
	}

	private static long parseEtag(String value) {
		String trimmed = value.trim();
		if (trimmed.startsWith("\"") && trimmed.endsWith("\"") && trimmed.length() > 2) {
			trimmed = trimmed.substring(1, trimmed.length() - 1);
		}
		try {
			return Long.parseLong(trimmed);
		} catch (NumberFormatException e) {
			return -1; // 알 수 없는 ETag는 어떤 version과도 맞지 않는다
		}
	}

	@ExceptionHandler({ StaleVersionException.class, ObjectOptimisticLockingFailureException.class })
	ResponseEntity<ProblemDetail> stale(RuntimeException e) {
		ProblemDetail problem = ProblemDetail.forStatusAndDetail(
			HttpStatus.PRECONDITION_FAILED, "다른 곳에서 먼저 수정했습니다. 다시 조회한 뒤 수정하세요.");
		return ResponseEntity.status(HttpStatus.PRECONDITION_FAILED).body(problem);
	}

	@ExceptionHandler(NoSuchElementException.class)
	ResponseEntity<Void> notFound() {
		return ResponseEntity.notFound().build();
	}
}
