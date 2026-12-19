package example.idem;

/** 컨트롤러가 그대로 응답으로 바꾸는 처리 결과. replayed는 저장해 둔 응답을 다시 돌려준 경우다. */
public record Outcome(int status, String body, boolean replayed) {
}
