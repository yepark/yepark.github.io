package example.lock;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

// @Version이 없는 비교용 엔티티
@Entity
public class PlainTodo {
	@Id
	@GeneratedValue
	private Long id;

	private String title;

	private boolean done;

	protected PlainTodo() {
	}

	public PlainTodo(String title) {
		this.title = title;
	}

	public Long getId() { return id; }
	public String getTitle() { return title; }
	public boolean isDone() { return done; }
	public void setTitle(String title) { this.title = title; }
	public void setDone(boolean done) { this.done = done; }
}
