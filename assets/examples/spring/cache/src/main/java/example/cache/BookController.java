package example.cache;

import org.springframework.web.bind.annotation.*;

@RestController
public class BookController {
  private final BookService books;

  public BookController(BookService books) {
    this.books = books;
  }

  @GetMapping("/books/{id}")
  String title(@PathVariable long id) {
    return books.title(id);
  }
}
