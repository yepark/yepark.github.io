package example.contractpage;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

public record PageInput(int page, int size) {
  public static PageInput parse(String pageText, String sizeText) {
    long page;
    long size;
    try {
      page = Long.parseLong(pageText);
      size = Long.parseLong(sizeText);
    } catch (NumberFormatException ex) {
      throw new InvalidPage();
    }
    if (page < 0
        || page > Integer.MAX_VALUE
        || size < 1
        || size > 100
        || page * size > Integer.MAX_VALUE) {
      throw new InvalidPage();
    }
    return new PageInput((int) page, (int) size);
  }

  public PageRequest request() {
    return PageRequest.of(
        page, size, Sort.by("createdAt").descending().and(Sort.by("id").descending()));
  }
}
