package example.cache;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.ArrayList;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

class ConcurrentCacheTest {
  static class Loader {
    final AtomicInteger calls = new AtomicInteger();
    final CountDownLatch entered = new CountDownLatch(1);
    final CountDownLatch release = new CountDownLatch(1);
    final CyclicBarrier twoLoads = new CyclicBarrier(2);
    volatile boolean requireTwoLoads;
    volatile boolean fail;

    String load(long id) {
      calls.incrementAndGet();
      entered.countDown();
      try {
        if (requireTwoLoads) twoLoads.await(5, TimeUnit.SECONDS);
        else if (!release.await(5, TimeUnit.SECONDS)) throw new IllegalStateException("release timeout");
      } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(e);
      } catch (BrokenBarrierException | TimeoutException e) {
        throw new IllegalStateException(e);
      }
      if (fail) throw new IllegalArgumentException("store unavailable");
      return "book:" + id;
    }
  }

  public static class Reader {
    private final Loader loader;
    Reader(Loader loader) { this.loader = loader; }

    @Cacheable(cacheNames = "ordinary", key = "#p0")
    public String ordinary(long id) { return loader.load(id); }

    @Cacheable(cacheNames = "coalesced", key = "#p0", sync = true)
    public String coalesced(long id) { return loader.load(id); }
  }

  @Configuration(proxyBeanMethods = false)
  @EnableCaching
  static class Config {
    @Bean CaffeineCacheManager cacheManager() {
      return new CaffeineCacheManager("ordinary", "coalesced");
    }
    @Bean Reader reader(Loader loader) { return new Reader(loader); }
  }

  private AnnotationConfigApplicationContext context(Loader loader) {
    var context = new AnnotationConfigApplicationContext();
    context.registerBean(Loader.class, () -> loader);
    context.register(Config.class);
    context.refresh();
    return context;
  }

  @Test
  void ordinaryCacheAllowsTwoConcurrentMisses() throws Exception {
    var loader = new Loader();
    loader.requireTwoLoads = true;
    try (var context = context(loader); var pool = Executors.newFixedThreadPool(2)) {
      var reader = context.getBean(Reader.class);
      var first = pool.submit(() -> reader.ordinary(1));
      var second = pool.submit(() -> reader.ordinary(1));
      assertThat(first.get(10, TimeUnit.SECONDS)).isEqualTo("book:1");
      assertThat(second.get(10, TimeUnit.SECONDS)).isEqualTo("book:1");
      assertThat(loader.calls.get()).isEqualTo(2);
      System.out.println("CACHE concurrent ordinary: callers=2, loader calls=2");
    }
  }

  @Test
  void syncCoalescesEightCallersForTheSameKey() throws Exception {
    var loader = new Loader();
    var allStarted = new CountDownLatch(8);
    var start = new CountDownLatch(1);
    try (var context = context(loader); var pool = Executors.newFixedThreadPool(8)) {
      var reader = context.getBean(Reader.class);
      var futures = new ArrayList<Future<String>>();
      for (int i = 0; i < 8; i++) {
        futures.add(pool.submit(() -> {
          if (!start.await(5, TimeUnit.SECONDS)) throw new IllegalStateException("start timeout");
          allStarted.countDown();
          return reader.coalesced(1);
        }));
      }
      start.countDown();
      try {
        assertThat(allStarted.await(5, TimeUnit.SECONDS)).isTrue();
        assertThat(loader.entered.await(5, TimeUnit.SECONDS)).isTrue();
      } finally {
        loader.release.countDown();
      }
      for (var future : futures) assertThat(future.get(10, TimeUnit.SECONDS)).isEqualTo("book:1");
      assertThat(loader.calls.get()).isEqualTo(1);
      System.out.println("CACHE concurrent sync: callers=8, loader calls=1");
    }
  }

  @Test
  void syncDoesNotCacheThrownExceptions() {
    var loader = new Loader();
    loader.release.countDown();
    try (var context = context(loader)) {
      var reader = context.getBean(Reader.class);
      loader.fail = true;
      assertThatThrownBy(() -> reader.coalesced(9)).isInstanceOf(IllegalArgumentException.class);
      loader.fail = false;
      assertThat(reader.coalesced(9)).isEqualTo("book:9");
      assertThat(reader.coalesced(9)).isEqualTo("book:9");
      assertThat(loader.calls.get()).isEqualTo(2);
      System.out.println("CACHE failed load retried: loader calls=2");
    }
  }
}
