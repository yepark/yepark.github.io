package example.contractpage;

import java.net.URI;
import java.util.Comparator;
import java.util.List;
import org.springframework.http.*;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public class ApiErrors {
  public record FieldIssue(String field, String message) {}

  static ProblemDetail problem(HttpStatus status, String code, String detail) {
    var problem = ProblemDetail.forStatusAndDetail(status, detail);
    problem.setType(URI.create("urn:problem:" + code));
    problem.setTitle(code);
    return problem;
  }

  @ExceptionHandler(MethodArgumentNotValidException.class)
  ProblemDetail invalid(MethodArgumentNotValidException ex) {
    var result = problem(HttpStatus.BAD_REQUEST, "invalid-fields", "Check the request fields.");
    List<FieldIssue> fields =
        ex.getBindingResult().getFieldErrors().stream()
            .map(error -> new FieldIssue(error.getField(), error.getDefaultMessage()))
            .sorted(Comparator.comparing(FieldIssue::field).thenComparing(FieldIssue::message))
            .toList();
    result.setProperty("errors", fields);
    return result;
  }

  @ExceptionHandler(HttpMessageNotReadableException.class)
  ProblemDetail unreadable() {
    return problem(HttpStatus.BAD_REQUEST, "unreadable-body", "Send a readable JSON body.");
  }

  @ExceptionHandler(NoteMissing.class)
  ProblemDetail missing() {
    return problem(HttpStatus.NOT_FOUND, "note-not-found", "The note does not exist.");
  }

  @ExceptionHandler(InvalidPage.class)
  ProblemDetail page() {
    return problem(
        HttpStatus.BAD_REQUEST,
        "invalid-page",
        "Use page >= 0, size 1..100, and offset <= 2147483647.");
  }
}
