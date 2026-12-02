package example.cache;

import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class BookService {
  private final BookStore store;

  public BookService(BookStore store) {
    this.store = store;
  }

  @Cacheable(cacheNames = "books", key = "#id")
  public String title(long id) {
    return store.load(id);
  }

  @CacheEvict(cacheNames = "books", key = "#id")
  public void rename(long id, String title) {
    store.save(id, title);
  }

  public String internalTitle(long id) {
    return title(id);
  }
}
