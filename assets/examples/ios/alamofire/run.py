#!/usr/bin/env python3
"""Run an isolated HTTP fixture and the Swift client; no pip dependencies."""
import json
import os
from pathlib import Path
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


class Fixture(BaseHTTPRequestHandler):
    flaky_gets = 0
    flaky_posts = 0
    slow_started = threading.Event()

    def log_message(self, *_):
        pass

    def reply(self, status, body, content_type="application/json"):
        data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/slow/api/todos":
            self.slow_started.set()
            time.sleep(2)
        elif url.path == "/drop/api/todos":
            self.connection.shutdown(socket.SHUT_RDWR)
            self.connection.close()
            return
        elif url.path == "/html/api/todos":
            self.reply(502, "<html>upstream unavailable</html>", "text/html")
            return
        elif url.path == "/malformed/api/todos":
            self.reply(200, '{"broken":')
            return
        elif url.path == "/flaky/api/todos":
            type(self).flaky_gets += 1
            if self.flaky_gets < 3:
                self.reply(503, {"detail": "retry later"})
            else:
                self.reply(200, [{"id": 3, "title": "세 번째 요청", "done": False}])
            return
        elif url.path == "/api/todos":
            query = parse_qs(url.query)
            if query != {"done": ["false"], "q": ["장보기 & 우유"]}:
                self.reply(400, {"detail": "query encoding mismatch"})
                return
        else:
            self.reply(404, {"detail": "not found"})
            return
        self.reply(200, [{"id": 1, "title": "장보기 & 우유", "done": False}])

    def do_POST(self):
        if urlsplit(self.path).path == "/flaky/api/todos":
            type(self).flaky_posts += 1
            self.reply(503, {"detail": "no POST retry"})
            return
        if self.headers.get_content_type() != "application/json":
            self.reply(415, {"detail": "expected JSON"})
            return
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        title = body["title"]
        if not title:
            self.reply(400, {
                "title": "입력 오류", "detail": "요청 값을 확인하세요",
                "errors": {"title": "제목을 입력하세요"}
            }, "application/problem+json")
            return
        self.reply(201, {"id": 2, "title": title, "done": False})


def main():
    package = Path(__file__).resolve().parent / "AlamofireStudy"
    server = ThreadingHTTPServer(("127.0.0.1", 0), Fixture)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    command = ["swift", "run", "--package-path", str(package)]
    if os.environ.get("ALAMOFIRE_SCRATCH_PATH"):
        command += ["--scratch-path", os.environ["ALAMOFIRE_SCRATCH_PATH"]]
    command += ["AlamofireStudy", "http://127.0.0.1:%d" % server.server_port]
    try:
        subprocess.run(command, check=True)
        assert Fixture.flaky_gets == 3, Fixture.flaky_gets
        assert Fixture.flaky_posts == 1, Fixture.flaky_posts
        assert Fixture.slow_started.is_set(), "slow request never reached server"
        print("Fixture verified: GET attempts=3, POST attempts=1, slow request received", flush=True)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
