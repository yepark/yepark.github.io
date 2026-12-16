package example.lock;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.CyclicBarrier;
import java.util.function.Consumer;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.orm.ObjectOptimisticLockingFailureException;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class RaceTest {
	@Autowired TodoRepository todos;
	@Autowired PlainTodoRepository plainTodos;
	@Autowired TransactionTemplate tx;

	// A와 B가 같은 행을 읽은 뒤, A가 먼저 커밋하고 B가 나중에 커밋한다
	private void race(Runnable readA, Runnable writeA, Runnable readB, Runnable writeB) throws Exception {
		CyclicBarrier bothRead = new CyclicBarrier(2);
		CountDownLatch aCommitted = new CountDownLatch(1);
		CompletableFuture<Void> a = CompletableFuture.runAsync(() -> {
			tx.executeWithoutResult(s -> { readA.run(); await(bothRead); writeA.run(); });
			aCommitted.countDown();
		});
		CompletableFuture<Void> b = CompletableFuture.runAsync(() ->
			tx.executeWithoutResult(s -> { readB.run(); await(bothRead); awaitLatch(aCommitted); writeB.run(); }));
		a.join();
		try {
			b.join();
		} catch (java.util.concurrent.CompletionException e) {
			throw (Exception) e.getCause();
		}
	}

	@Test
	void withoutVersionTheFirstChangeIsLost() throws Exception {
		long id = plainTodos.save(new PlainTodo("장보기")).getId();
		PlainTodo[] seen = new PlainTodo[2];

		race(() -> seen[0] = plainTodos.findById(id).orElseThrow(),
			() -> seen[0].setDone(true),                  // A: 완료 표시
			() -> seen[1] = plainTodos.findById(id).orElseThrow(),
			() -> seen[1].setTitle("장보기: 우유 추가"));   // B: 제목 수정

		PlainTodo result = plainTodos.findById(id).orElseThrow();
		System.out.println("[no version] title=" + result.getTitle() + " done=" + result.isDone());
		assertThat(result.getTitle()).isEqualTo("장보기: 우유 추가");
		assertThat(result.isDone()).isFalse(); // A가 한 완료 표시가 사라졌다
	}

	@Test
	void withVersionTheLaterCommitFails() throws Exception {
		long id = todos.save(new Todo("장보기")).getId();
		Todo[] seen = new Todo[2];

		assertThatThrownBy(() -> race(
			() -> seen[0] = todos.findById(id).orElseThrow(),
			() -> seen[0].setDone(true),
			() -> seen[1] = todos.findById(id).orElseThrow(),
			() -> seen[1].setTitle("장보기: 우유 추가")))
			.isInstanceOf(ObjectOptimisticLockingFailureException.class)
			.satisfies(e -> System.out.println("[version] B: " + e.getClass().getSimpleName()));

		Todo result = todos.findById(id).orElseThrow();
		System.out.println("[version] title=" + result.getTitle() + " done=" + result.isDone()
			+ " version=" + result.getVersion());
		assertThat(result.isDone()).isTrue();
		assertThat(result.getTitle()).isEqualTo("장보기");
		assertThat(result.getVersion()).isEqualTo(1);
	}

	private static void await(CyclicBarrier barrier) {
		try { barrier.await(); } catch (Exception e) { throw new IllegalStateException(e); }
	}

	private static void awaitLatch(CountDownLatch latch) {
		try { latch.await(); } catch (InterruptedException e) { throw new IllegalStateException(e); }
	}
}
