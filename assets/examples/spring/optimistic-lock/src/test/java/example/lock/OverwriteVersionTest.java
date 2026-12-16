package example.lock;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OverwriteVersionTest {
	@Autowired TodoRepository todos;
	@Autowired TodoService service;

	@Test
	void overwritingVersionOnManagedEntityDoesNotDetectStaleClient() {
		long id = todos.save(new Todo("장보기")).getId();
		service.update(id, 0, "장보기", true); // 다른 화면의 수정: version 0 -> 1

		// 옛 화면이 version 0을 들고 저장한다
		Todo saved = service.updateByOverwritingVersion(id, 0, "옛 화면에서 보낸 제목");

		System.out.println("[overwrite] version=" + saved.getVersion()
			+ " title=" + todos.findById(id).orElseThrow().getTitle());
		assertThat(saved.getVersion()).isEqualTo(2); // 충돌 없이 저장됐다
	}

	@Test
	void comparingVersionExplicitlyRejectsStaleClient() {
		long id = todos.save(new Todo("장보기")).getId();
		service.update(id, 0, "장보기", true);

		assertThatThrownBy(() -> service.update(id, 0, "옛 화면에서 보낸 제목", false))
			.isInstanceOf(StaleVersionException.class)
			.hasMessage("expected version 0 but was 1");
	}
}
