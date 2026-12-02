package example.contractpage;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ContractTest {
  @Autowired MockMvc mvc;

  @Test
  void createsValidNote() throws Exception {
    mvc.perform(
            post("/notes").contentType(MediaType.APPLICATION_JSON).content("{\"title\":\"hello\"}"))
        .andExpect(status().isCreated())
        .andExpect(header().exists("Location"))
        .andExpect(jsonPath("$.title").value("hello"));
  }

  @Test
  void invalidFields() throws Exception {
    mvc.perform(post("/notes").contentType(MediaType.APPLICATION_JSON).content("{\"title\":\" \"}"))
        .andExpect(status().isBadRequest())
        .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON))
        .andExpect(jsonPath("$.type").value("urn:problem:invalid-fields"))
        .andExpect(jsonPath("$.errors[0].field").value("title"));
    mvc.perform(post("/notes").contentType(MediaType.APPLICATION_JSON).content("{}"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.title").value("invalid-fields"));
    mvc.perform(
            post("/notes")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"" + "x".repeat(81) + "\"}"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.title").value("invalid-fields"));
  }

  @Test
  void unreadableBodies() throws Exception {
    for (String body : new String[] {"{", "", "null"}) {
      mvc.perform(post("/notes").contentType(MediaType.APPLICATION_JSON).content(body))
          .andExpect(status().isBadRequest())
          .andExpect(jsonPath("$.type").value("urn:problem:unreadable-body"));
    }
  }

  @Test
  void missingNote() throws Exception {
    mvc.perform(get("/notes/999999"))
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.type").value("urn:problem:note-not-found"))
        .andExpect(jsonPath("$.instance").doesNotExist());
  }

  @Test
  void invalidPagination() throws Exception {
    for (String[] pair :
        new String[][] {
          {"-1", "2"},
          {"0", "0"},
          {"0", "101"},
          {"abc", "2"},
          {"9223372036854775807", "100"},
          {"21474837", "100"}
        }) {
      mvc.perform(get("/notes").param("page", pair[0]).param("size", pair[1]))
          .andExpect(status().isBadRequest())
          .andExpect(jsonPath("$.type").value("urn:problem:invalid-page"));
    }
    mvc.perform(get("/notes").param("page", "21474836").param("size", "100"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.content").isEmpty());
  }
}
