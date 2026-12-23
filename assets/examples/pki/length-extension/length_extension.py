"""SHA-256 길이 확장 공격: hash(key + message)는 키 없이도 위조된다.
표준 라이브러리만 쓴다. 실행: python3 length_extension.py
비밀 키를 실행마다 새로 만들므로 태그 값은 매번 달라진다.
"""
import hashlib, hmac, secrets, struct

# ---- SHA-256 압축 함수 (FIPS 180-4). 중간 상태에서 이어서 계산하기 위해 직접 구현한다.
K = [
    0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
    0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
    0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]
IV = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]

def rotr(x, n): return ((x >> n) | (x << (32 - n))) & 0xffffffff

def compress(state, block):
    w = list(struct.unpack(">16I", block))
    for i in range(16, 64):
        s0 = rotr(w[i-15], 7) ^ rotr(w[i-15], 18) ^ (w[i-15] >> 3)
        s1 = rotr(w[i-2], 17) ^ rotr(w[i-2], 19) ^ (w[i-2] >> 10)
        w.append((w[i-16] + s0 + w[i-7] + s1) & 0xffffffff)
    a, b, c, d, e, f, g, h = state
    for i in range(64):
        t1 = (h + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i]) & 0xffffffff
        t2 = ((rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) & 0xffffffff
        a, b, c, d, e, f, g, h = (t1 + t2) & 0xffffffff, a, b, c, (d + t1) & 0xffffffff, e, f, g
    return [(x + y) & 0xffffffff for x, y in zip(state, (a, b, c, d, e, f, g, h))]

def padding(total_len):
    """total_len 바이트 입력 뒤에 SHA-256이 붙이는 패딩: 0x80, 0x00..., 64비트 길이"""
    return b"\x80" + b"\x00" * ((55 - total_len) % 64) + struct.pack(">Q", total_len * 8)

def sha256_from(state, data, already):
    """이미 already 바이트(패딩 포함)를 처리한 상태 state에서 data를 이어서 해시한다"""
    data = data + padding(already + len(data))
    for i in range(0, len(data), 64):
        state = compress(state, data[i:i+64])
    return struct.pack(">8I", *state)

assert sha256_from(IV, b"abc", 0) == hashlib.sha256(b"abc").digest()  # 직접 구현이 표준과 같은지

# ---- 서버: 비밀 키를 앞에 붙여 해시한 값을 "서명"으로 쓴다 (잘못된 설계)
SECRET = secrets.token_bytes(16)

def naive_tag(msg):  return hashlib.sha256(SECRET + msg).hexdigest()
def hmac_tag(msg):   return hmac.new(SECRET, msg, hashlib.sha256).hexdigest()
def naive_ok(msg, tag): return hmac.compare_digest(naive_tag(msg), tag)
def hmac_ok(msg, tag):  return hmac.compare_digest(hmac_tag(msg), tag)

msg = b"user=yep&amount=100"
tag = naive_tag(msg)
print("원래 메시지:", msg)
print("원래 태그  :", tag)

# ---- 공격자: 키는 모르고 msg, tag만 안다. 키 길이는 모르므로 1~64바이트를 차례로 시도한다.
extra = b"&amount=1000000"
state = list(struct.unpack(">8I", bytes.fromhex(tag)))   # 태그 = 마지막 내부 상태
for key_len in range(1, 65):
    glue = padding(key_len + len(msg))                    # 서버가 원래 붙였던 패딩
    forged_msg = msg + glue + extra
    processed = key_len + len(msg) + len(glue)            # 64의 배수
    forged_tag = sha256_from(state, extra, processed).hex()
    if naive_ok(forged_msg, forged_tag):
        print(f"\n[hash(key + message)] 키 길이 {key_len}바이트로 맞힘, 시도 {key_len}번")
        print("위조 메시지:", forged_msg)
        print("위조 태그  :", forged_tag)
        print("서버 검증  : 통과")
        from urllib.parse import parse_qsl
        parsed = dict(parse_qsl(forged_msg.decode("latin-1")))   # 같은 키가 두 번이면 마지막 값이 남는다
        print("dict(parse_qsl()) 결과 amount:", parsed["amount"])
        break

# ---- 같은 위조를 HMAC 서버에 보내면
tag2 = hmac_tag(msg)
state2 = list(struct.unpack(">8I", bytes.fromhex(tag2)))
passed = 0
for key_len in range(1, 65):
    glue = padding(key_len + len(msg))
    forged_msg = msg + glue + extra
    forged_tag = sha256_from(state2, extra, key_len + len(msg) + len(glue)).hex()
    passed += hmac_ok(forged_msg, forged_tag)
print(f"\n[HMAC-SHA256] 같은 방법으로 64번 시도: 통과 {passed}번")
