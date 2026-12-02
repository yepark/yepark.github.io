package example.health;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = "demo.dependency-up=false")
@AutoConfigureMockMvc
class HealthTest {
  @Autowired MockMvc mvc;

  @Test
  void downDependencyBlocksReadinessButNotLiveness() throws Exception {
    mvc.perform(get("/actuator/health/readiness"))
        .andExpect(status().isServiceUnavailable())
        .andExpect(content().json("{\"status\":\"DOWN\"}"))
        .andExpect(jsonPath("$.components").doesNotExist())
        .andExpect(jsonPath("$.details").doesNotExist());
    mvc.perform(get("/actuator/health/liveness"))
        .andExpect(status().isOk())
        .andExpect(content().json("{\"status\":\"UP\"}"));
    mvc.perform(get("/actuator/health"))
        .andExpect(status().isServiceUnavailable())
        .andExpect(jsonPath("$.components").doesNotExist());
  }

  @Test
  void otherEndpointsAreNotExposed() throws Exception {
    for (String endpoint : new String[] {"env", "beans", "configprops", "metrics"}) {
      mvc.perform(get("/actuator/" + endpoint)).andExpect(status().isNotFound());
    }
  }
}
