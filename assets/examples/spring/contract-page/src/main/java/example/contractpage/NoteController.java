package example.contractpage;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.net.URI;
import java.time.Instant;
import java.util.List;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/notes")
public class NoteController {
  private final NoteRepository notes;

  public NoteController(NoteRepository notes) {
    this.notes = notes;
  }

  public record CreateNote(
      @NotBlank(message = "title must not be blank")
          @Size(max = 80, message = "title must be at most 80 characters")
          String title) {}

  public record NoteView(long id, String title, Instant createdAt) {
    static NoteView of(Note note) {
      return new NoteView(note.getId(), note.getTitle(), note.getCreatedAt());
    }
  }

  public record PageView(
      List<NoteView> content, int page, int size, long totalElements, int totalPages) {}

  public record SliceView(List<NoteView> content, int page, int size, boolean hasNext) {}

  @PostMapping
  ResponseEntity<NoteView> create(@Valid @RequestBody CreateNote input) {
    Note note = notes.save(new Note(input.title(), Instant.now()));
    return ResponseEntity.created(URI.create("/notes/" + note.getId())).body(NoteView.of(note));
  }

  @GetMapping("/{id}")
  NoteView get(@PathVariable long id) {
    return NoteView.of(notes.findById(id).orElseThrow(NoteMissing::new));
  }

  @GetMapping
  PageView page(
      @RequestParam(defaultValue = "0") String page,
      @RequestParam(defaultValue = "2") String size) {
    var input = PageInput.parse(page, size);
    var result = notes.findAll(input.request());
    return new PageView(
        result.map(NoteView::of).getContent(),
        input.page(),
        input.size(),
        result.getTotalElements(),
        result.getTotalPages());
  }

  @GetMapping("/slice")
  SliceView slice(
      @RequestParam(defaultValue = "0") String page,
      @RequestParam(defaultValue = "2") String size) {
    var input = PageInput.parse(page, size);
    var result = notes.findByIdGreaterThan(0, input.request());
    return new SliceView(
        result.map(NoteView::of).getContent(), input.page(), input.size(), result.hasNext());
  }
}
