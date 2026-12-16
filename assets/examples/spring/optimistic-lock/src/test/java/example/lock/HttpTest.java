package example.lock;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class HttpTest {
	@Autowired MockMvc mvc;
	@Autowired TodoRepository todos;

	@Test
	void staleIfMatchIsRejected() throws Exception {
		long id = todos.save(new Todo("장보기")).getId();
		String body = "{\"title\":\"장보기\",\"done\":true}";

		mvc.perform(get("/todos/{id}", id))
			.andExpect(status().isOk())
			.andExpect(header().string("ETag", "\"0\""));

		mvc.perform(put("/todos/{id}", id).header("If-Match", "\"0\"")
				.contentType(MediaType.APPLICATION_JSON).content(body))
			.andExpect(status().isOk())
			.andExpect(header().string("ETag", "\"1\""));

		mvc.perform(put("/todos/{id}", id).header("If-Match", "\"0\"")
				.contentType(MediaType.APPLICATION_JSON).content(body))
			.andExpect(status().isPreconditionFailed())
			.andExpect(jsonPath("$.status").value(412));

		mvc.perform(put("/todos/{id}", id)
				.contentType(MediaType.APPLICATION_JSON).content(body))
			.andExpect(status().isPreconditionRequired());
	}
}
