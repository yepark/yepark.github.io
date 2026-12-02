# 요청 검증과 페이지 나누기

Spring Boot 4.2.0, Java 대상 21. JDK 21 이상과 Maven이 필요하다.
JDK 27.0.1.1 / Maven 3.9.12에서 2026-12-02 실행했다.

```bash
mvn test package
java -jar target/contract-page-1.0.0.jar
```

서버는 127.0.0.1:8080에서 실행된다. H2 메모리 DB에 노트 5개가 생긴다.
재시작하면 데이터가 초기화된다.

```bash
curl -i http://127.0.0.1:8080/notes -H 'Content-Type: application/json' -d '{"title":"hello"}'
curl -i http://127.0.0.1:8080/notes -H 'Content-Type: application/json' -d '{"title":" "}'
curl -i http://127.0.0.1:8080/notes -H 'Content-Type: application/json' -d '{'
curl -i http://127.0.0.1:8080/notes/999999
curl 'http://127.0.0.1:8080/notes?page=0&size=2'
curl 'http://127.0.0.1:8080/notes/slice?page=0&size=2'
```

정상 생성은 201, 필드 검증 실패와 JSON 읽기 실패는 각각 다른 type의 400,
없는 노트는 404다. ProblemDetail의 선택 필드 instance는 생략한다.
모든 MVC 오류를 사용자 정의 형식으로 바꾸는 예제는 아니다.
Page는 totalElements/totalPages, Slice는 hasNext를 반환한다.
정렬은 createdAt DESC, id DESC다. 크기는 1..100이고 offset은 int 범위로 제한한다.

테스트 7개 통과. ContractTest는 JSON/필드/404/페이지경계의 MVC 계약을 검사한다.
PaginationTest는 같은 시각의 5행으로 정렬과 Page count SQL, Slice no-count를 검사한다.
SQL은 StatementInspector로 수집하고 PAGE SQL/SLICE SQL 접두어로 출력한다.
큰 offset 성능이나 동시 쓰기 중 페이지 일관성을 검증한 테스트는 아니다.
