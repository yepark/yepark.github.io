# Caffeine 캐시

Spring Boot 4.2.0, Java 대상 21. JDK 21 이상과 Maven이 필요하다.
JDK 27.0.1.1 / Maven 3.9.12에서 2026-12-02 실행했다.

```bash
mvn test package
java -jar target/cache-1.0.0.jar
```

서버는 127.0.0.1:8081에서 실행된다. 원본은 메모리의 BookStore이며 DB는 쓰지 않는다.

```bash
curl http://127.0.0.1:8081/books/1
curl http://127.0.0.1:8081/books/1
```

두 응답 모두 first다. 조회 횟수는 CacheTest에서 검사한다.
책 1만 초기 데이터에 있다. 이 앱은 캐시 실습용이며 없는 ID의 공개 오류 계약은 제공하지 않는다.
Caffeine 정책은 maximumSize=1000, expireAfterWrite=60s다.
로컬 프로세스 캐시라 여러 서버의 삭제가 동기화되지 않는다.

테스트 5개 통과. 캐시 적중은 원본 1회 조회, 자기 호출은 2회 조회를 확인한다.
원본 직접 변경 후 stale 값이 남고 서비스 rename의 CacheEvict 후 새 값을 읽는지 검사한다.
실제 CacheManager에서 정책을 검사하고 별도 Caffeine에 조절 가능한 ticker를 넣어 만료를 검사한다.
61초 대기나 응답 속도 측정이 아니다.
