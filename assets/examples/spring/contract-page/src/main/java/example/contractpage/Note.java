package example.contractpage;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
public class Note {
  @Id
  @GeneratedValue(strategy = GenerationType.IDENTITY)
  private Long id;

  @Column(nullable = false, length = 80)
  private String title;

  @Column(nullable = false)
  private Instant createdAt;

  protected Note() {}

  public Note(String title, Instant createdAt) {
    this.title = title;
    this.createdAt = createdAt;
  }

  public Long getId() {
    return id;
  }

  public String getTitle() {
    return title;
  }

  public Instant getCreatedAt() {
    return createdAt;
  }
}
