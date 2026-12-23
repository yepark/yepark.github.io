CREATE TABLE notes (
    id BIGINT PRIMARY KEY,
    title VARCHAR(100) NOT NULL
);

INSERT INTO notes (id, title) VALUES (1, 'First note');
