package example.cache;

import static org.assertj.core.api.Assertions.assertThat;

import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCache;

@SpringBootTest
class CacheTest {
  @Autowired BookService books;
  @Autowired BookStore store;
  @Autowired CacheManager manager;

  @BeforeEach
  void reset() {
    manager.getCache("books").clear();
    store.reset();
  }

  @Test
  void hitSkipsStore() {
    assertThat(books.title(1)).isEqualTo("first");
    assertThat(books.title(1)).isEqualTo("first");
    assertThat(store.reads()).isEqualTo(1);
    System.out.println("CACHE hit: two calls, store reads=" + store.reads());
  }

  @Test
  void externalWriteIsStaleUntilEviction() {
    books.title(1);
    store.save(1, "outside");
    assertThat(books.title(1)).isEqualTo("first");
    books.rename(1, "changed");
    assertThat(books.title(1)).isEqualTo("changed");
    assertThat(store.reads()).isEqualTo(2);
    System.out.println("CACHE stale=first, after eviction=changed, store reads=" + store.reads());
  }

  @Test
  void selfInvocationSkipsProxy() {
    books.internalTitle(1);
    books.internalTitle(1);
    assertThat(store.reads()).isEqualTo(2);
    assertThat(manager.getCache("books").get(1L)).isNull();
    System.out.println("CACHE self invocation: two calls, store reads=" + store.reads());
  }

  @Test
  void configuredCacheIsBoundedAndExpires() {
    var nativeCache = ((CaffeineCache) manager.getCache("books")).getNativeCache();
    assertThat(nativeCache.policy().eviction().orElseThrow().getMaximum()).isEqualTo(1000);
    assertThat(nativeCache.policy().expireAfterWrite().orElseThrow().getExpiresAfter())
        .isEqualTo(Duration.ofSeconds(60));
  }

  @Test
  void expiryWithControlledClock() {
    var nanos = new AtomicLong();
    var cache =
        Caffeine.newBuilder()
            .maximumSize(2)
            .expireAfterWrite(Duration.ofSeconds(60))
            .ticker(nanos::get)
            .build();
    cache.put(1L, "old");
    assertThat(cache.getIfPresent(1L)).isEqualTo("old");
    nanos.set(Duration.ofSeconds(61).toNanos());
    assertThat(cache.getIfPresent(1L)).isNull();
    System.out.println("CACHE expiry: present at 0s, absent at 61s");
  }
}
