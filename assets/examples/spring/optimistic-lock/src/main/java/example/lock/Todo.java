package example.lock;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class Todo {
	@Id
	@GeneratedValue
	private Long id;

	private String title;

	private boolean done;

	@Version
	private long version;

	protected Todo() {
	}

	public Todo(String title) {
		this.title = title;
	}

	public Long getId() { return id; }
	public String getTitle() { return title; }
	public boolean isDone() { return done; }
	public long getVersion() { return version; }

	public void setTitle(String title) { this.title = title; }
	public void setDone(boolean done) { this.done = done; }

	// 흔한 실수를 재현하려고만 둔 메서드다. 실제 코드에서는 만들지 않는다.
	void overwriteVersionForDemo(long version) { this.version = version; }
}
