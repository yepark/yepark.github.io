package example.idem;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

@SpringBootTest
@AutoConfigureMockMvc
@Import(ControllableHook.Config.class)
class IdempotencyHttpTest {
	static final String COFFEE = "{\"item\":\"원두 1kg\",\"quantity\":1}";
	static final String TWO_COFFEE = "{\"item\":\"원두 1kg\",\"quantity\":2}";

	@Autowired MockMvc mvc;
	@Autowired OrderRepository orders;
	@Autowired IdempotencyRecordRepository records;
	@Autowired ControllableHook hook;

	@BeforeEach
	void clean() {
		orders.deleteAll();
		records.deleteAll();
		hook.reset();
	}

	static MockHttpServletRequestBuilder order(String key, String body) {
		MockHttpServletRequestBuilder request = post("/orders").contentType(MediaType.APPLICATION_JSON).content(body);
		return key == null ? request : request.header("Idempotency-Key", key);
	}

	@Test
	void retryWithoutKeyCreatesDuplicate() throws Exception {
		for (int i = 0; i < 2; i++) {
			mvc.perform(post("/plain-orders").contentType(MediaType.APPLICATION_JSON).content(COFFEE))
				.andExpect(status().isCreated());
		}
		System.out.println("[키 없는 API] 같은 요청 2번 → 주문 " + orders.count() + "건");
		assertThat(orders.count()).isEqualTo(2);
	}

	@Test
	void sameKeyReplaysFirstResponse() throws Exception {
		String key = "\"9f1c2d3e-0000-4000-8000-000000000001\"";

		MvcResult first = mvc.perform(order(key, COFFEE))
			.andExpect(status().isCreated())
			.andExpect(header().doesNotExist("Idempotency-Replayed"))
			.andReturn();
		MvcResult second = mvc.perform(order(key, COFFEE))
			.andExpect(status().isCreated())
			.andExpect(header().string("Idempotency-Replayed", "true"))
			.andReturn();

		String a = first.getResponse().getContentAsString();
		String b = second.getResponse().getContentAsString();
		System.out.println("[같은 키] 1번째 " + first.getResponse().getStatus() + " " + a);
		System.out.println("[같은 키] 2번째 " + second.getResponse().getStatus() + " " + b
			+ " Idempotency-Replayed=" + second.getResponse().getHeader("Idempotency-Replayed"));
		System.out.println("[같은 키] 주문 " + orders.count() + "건");
		assertThat(b).isEqualTo(a);
		assertThat(orders.count()).isEqualTo(1);
	}

	@Test
	void sameKeyWithDifferentBodyIs422() throws Exception {
		String key = "\"9f1c2d3e-0000-4000-8000-000000000002\"";
		mvc.perform(order(key, COFFEE)).andExpect(status().isCreated());

		MvcResult result = mvc.perform(order(key, TWO_COFFEE))
			.andExpect(status().isUnprocessableContent())
			.andExpect(jsonPath("$.status").value(422))
			.andReturn();
		System.out.println("[다른 내용] " + result.getResponse().getStatus() + " "
			+ result.getResponse().getContentAsString());
		assertThat(orders.count()).isEqualTo(1);
	}

	@Test
	void missingKeyIs400() throws Exception {
		MvcResult result = mvc.perform(order(null, COFFEE))
			.andExpect(status().isBadRequest())
			.andReturn();
		System.out.println("[키 없음] " + result.getResponse().getStatus() + " "
			+ result.getResponse().getContentAsString());
		assertThat(orders.count()).isZero();
	}
}
