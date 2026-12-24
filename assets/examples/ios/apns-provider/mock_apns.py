"""APNs 문서에 적힌 검사 몇 가지만 흉내 내는 로컬 모의 서버.

실제 APNs가 아니다. HTTP/1.1로 동작하므로 HTTP/2 스트림, HPACK, GOAWAY는 다루지 않는다.
연결은 클라이언트의 (주소, 포트)로 구분한다.
"""
import base64
import json
import sys
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

KEYS = {}                 # kid -> 공개 키
TOPIC = "com.example.notes"
UNREGISTERED = {"a" * 64: 1766534400000}   # 410을 돌려줄 기기 토큰 -> timestamp(ms)
CONN_TOKEN = {}           # 연결 -> (마지막 토큰, 그 토큰을 처음 쓴 시각)


def b64d(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def check_token(conn, auth, now):
    if not auth or not auth.startswith("bearer "):
        return 403, "MissingProviderToken"
    token = auth[len("bearer "):]
    try:
        h64, c64, s64 = token.split(".")
        header, claims, sig = json.loads(b64d(h64)), json.loads(b64d(c64)), b64d(s64)
    except Exception:
        return 403, "InvalidProviderToken"
    if header.get("alg") != "ES256" or header.get("kid") not in KEYS or len(sig) != 64:
        return 403, "InvalidProviderToken"
    der = encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big"))
    try:
        KEYS[header["kid"]].verify(der, f"{h64}.{c64}".encode(), ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        return 403, "InvalidProviderToken"
    if now - claims["iat"] > 3600:
        return 403, "ExpiredProviderToken"
    last = CONN_TOKEN.get(conn)
    if last and last[0] != token and now - last[1] < 20 * 60:
        return 429, "TooManyProviderTokenUpdates"
    if not last or last[0] != token:
        CONN_TOKEN[conn] = (token, now)
    return None


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def reply(self, status, apns_id, body=None):
        data = json.dumps(body).encode() if body else b""
        self.send_response(status)
        self.send_header("apns-id", apns_id)
        self.send_header("content-length", str(len(data)))
        if data:
            self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.reply(405, str(uuid.uuid4()), {"reason": "MethodNotAllowed"})

    def do_POST(self):
        length = int(self.headers.get("content-length", 0))
        payload = self.rfile.read(length)
        apns_id = self.headers.get("apns-id") or str(uuid.uuid4())
        now = int(self.headers.get("x-mock-now", time.time()))  # 시간 흐름을 흉내 내는 시험용 헤더
        conn = self.client_address

        if not self.path.startswith("/3/device/"):
            return self.reply(404, apns_id, {"reason": "BadPath"})
        device = self.path[len("/3/device/"):]
        bad = check_token(conn, self.headers.get("authorization"), now)
        if bad:
            return self.reply(bad[0], apns_id, {"reason": bad[1]})
        if self.headers.get("apns-topic") != TOPIC:
            return self.reply(400, apns_id, {"reason": "BadTopic"})
        if self.headers.get("apns-priority", "10") not in ("10", "5", "1"):
            return self.reply(400, apns_id, {"reason": "BadPriority"})
        if len(payload) == 0:
            return self.reply(400, apns_id, {"reason": "PayloadEmpty"})
        if len(payload) > 4096:
            return self.reply(413, apns_id, {"reason": "PayloadTooLarge"})
        if device in UNREGISTERED:
            return self.reply(410, apns_id, {"reason": "Unregistered", "timestamp": UNREGISTERED[device]})
        if len(device) != 64 or any(c not in "0123456789abcdef" for c in device):
            return self.reply(400, apns_id, {"reason": "BadDeviceToken"})
        self.reply(200, apns_id)


if __name__ == "__main__":
    kid, pem_path, port = sys.argv[1], sys.argv[2], int(sys.argv[3])
    with open(pem_path, "rb") as f:
        KEYS[kid] = serialization.load_pem_public_key(f.read())
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
