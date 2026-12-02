package example.contractpage;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.jpa.repository.JpaRepository;

public interface NoteRepository extends JpaRepository<Note, Long> {
  Slice<Note> findByIdGreaterThan(long id, Pageable pageable);
}
