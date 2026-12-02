package example.cache;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.stereotype.Component;

@Component
public class BookStore {
  private final ConcurrentHashMap<Long, String> titles = new ConcurrentHashMap<>();
  private final AtomicInteger reads = new AtomicInteger();

  public BookStore() {
    titles.put(1L, "first");
  }

  public String load(long id) {
    reads.incrementAndGet();
    String title = titles.get(id);
    if (title == null) {
      throw new IllegalArgumentException("Unknown book");
    }
    return title;
  }

  public void save(long id, String title) {
    titles.put(id, title);
  }

  public int reads() {
    return reads.get();
  }

  public void reset() {
    titles.clear();
    titles.put(1L, "first");
    reads.set(0);
  }
}
