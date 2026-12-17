"""Web3 지갑 키와 서명을 오프라인으로 확인하는 예제.

- 네트워크에 연결하지 않는다. RPC 호출도, 트랜잭션 전송도 하지 않는다.
- 공개 테스트 니모닉만 쓴다. 이 니모닉의 주소는 누구나 계산할 수 있으므로
  실제 자산을 넣으면 바로 잃는다.
"""
import hashlib
import hmac
import os
import re
import unicodedata
from datetime import datetime, timezone

import eth_account
from eth_abi import encode as abi_encode
from eth_account import Account
from eth_account.messages import encode_defunct, encode_typed_data
from eth_keys import keys
from eth_keys.backends.native.ecdsa import G, N, fast_add, fast_multiply
from eth_keys.datatypes import Signature
from eth_utils import is_checksum_address, keccak, to_checksum_address
from Crypto.Hash import RIPEMD160

TEST_MNEMONIC = "abandon " * 11 + "about"
TEST_MNEMONIC = TEST_MNEMONIC.strip()
HARDENED = 0x80000000


def title(text):
    print(f"\n== {text} ==")


# ---------------------------------------------------------------- BIP-39
WORDLIST = open(
    os.path.join(os.path.dirname(eth_account.__file__), "hdaccount", "wordlist", "english.txt"),
    encoding="utf-8",
).read().split()


def mnemonic_checksum_ok(mnemonic):
    words = mnemonic.split()
    bits = "".join(f"{WORDLIST.index(w):011b}" for w in words)
    ent_len = len(bits) * 32 // 33  # 132비트면 128비트가 엔트로피, 4비트가 체크섬
    entropy = int(bits[:ent_len], 2).to_bytes(ent_len // 8, "big")
    checksum = bits[ent_len:]
    expected = f"{int.from_bytes(hashlib.sha256(entropy).digest(), 'big'):0256b}"[: len(checksum)]
    return entropy, checksum, expected, checksum == expected


def mnemonic_to_seed(mnemonic, passphrase=""):
    password = unicodedata.normalize("NFKD", mnemonic).encode()
    salt = unicodedata.normalize("NFKD", "mnemonic" + passphrase).encode()
    return hashlib.pbkdf2_hmac("sha512", password, salt, 2048, dklen=64)


# ---------------------------------------------------------------- BIP-32
def point_of(k):
    return fast_multiply(G, k)


def compress(point):
    x, y = point
    return bytes([2 + (y & 1)]) + x.to_bytes(32, "big")


def master_key(seed):
    i = hmac.new(b"Bitcoin seed", seed, hashlib.sha512).digest()
    return int.from_bytes(i[:32], "big"), i[32:]


def ckd_priv(k_par, c_par, index):
    if index >= HARDENED:
        data = b"\x00" + k_par.to_bytes(32, "big") + index.to_bytes(4, "big")
    else:
        data = compress(point_of(k_par)) + index.to_bytes(4, "big")
    i = hmac.new(c_par, data, hashlib.sha512).digest()
    return (int.from_bytes(i[:32], "big") + k_par) % N, i[32:]


def ckd_pub(K_par, c_par, index):
    if index >= HARDENED:
        raise ValueError("공개 키만으로는 강화(hardened) 자식을 만들 수 없다")
    i = hmac.new(c_par, compress(K_par) + index.to_bytes(4, "big"), hashlib.sha512).digest()
    return fast_add(point_of(int.from_bytes(i[:32], "big")), K_par), i[32:]


def parse_path(path):
    out = []
    for part in path.split("/")[1:]:
        hard = part.endswith("'") or part.endswith("H")
        out.append(int(part.rstrip("'H")) + (HARDENED if hard else 0))
    return out


def derive(seed, path):
    k, c = master_key(seed)
    for index in parse_path(path):
        k, c = ckd_priv(k, c, index)
    return k, c


B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58check(payload):
    data = payload + hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    n = int.from_bytes(data, "big")
    out = ""
    while n:
        n, r = divmod(n, 58)
        out = B58[r] + out
    return "1" * (len(data) - len(data.lstrip(b"\0"))) + out


def hash160(b):
    return RIPEMD160.new(hashlib.sha256(b).digest()).digest()


def xprv(seed, path):
    k, c = master_key(seed)
    depth, fpr, child = 0, b"\0" * 4, 0
    for index in parse_path(path):
        fpr = hash160(compress(point_of(k)))[:4]
        k, c = ckd_priv(k, c, index)
        depth, child = depth + 1, index
    payload = (bytes.fromhex("0488ADE4") + bytes([depth]) + fpr + child.to_bytes(4, "big")
               + c + b"\0" + k.to_bytes(32, "big"))
    return b58check(payload)


# ---------------------------------------------------------------- 주소
def address_from_private(k):
    x, y = point_of(k)
    pub64 = x.to_bytes(32, "big") + y.to_bytes(32, "big")
    return "0x" + keccak(pub64)[-20:].hex(), pub64


def eip55(addr_hex):
    lower = addr_hex.lower().removeprefix("0x")
    h = keccak(text=lower).hex()
    return "0x" + "".join(ch.upper() if ch in "abcdef" and int(h[i], 16) >= 8 else ch
                          for i, ch in enumerate(lower))


Account.enable_unaudited_hdwallet_features()

# ======================================================================
title("1. BIP-39 니모닉 체크섬과 시드")
entropy, cs, expected_cs, ok = mnemonic_checksum_ok(TEST_MNEMONIC)
print("단어 수:", len(TEST_MNEMONIC.split()), "/ 엔트로피:", entropy.hex())
print("체크섬 비트:", cs, "기대값:", expected_cs, "일치:", ok)
broken = TEST_MNEMONIC.replace("about", "above")
print("마지막 단어를 above로 바꾸면 체크섬 일치:", mnemonic_checksum_ok(broken)[3])
seed_trezor = mnemonic_to_seed(TEST_MNEMONIC, "TREZOR")
VECTOR_SEED = ("c55257c360c07c72029aebc1b53c05ed0362ada38ead3e3e9efa3708e53495531f"
               "09a6987599d18264c1e1c92f2cf141630c7a3c4ab7c81b2f001698e7463b04")
print("passphrase TREZOR 시드 앞 16바이트:", seed_trezor[:16].hex())
print("공식 테스트 벡터와 일치:", seed_trezor.hex() == VECTOR_SEED)
VECTOR_XPRV = ("xprv9s21ZrQH143K3h3fDYiay8mocZ3afhfULfb5GX8kCBdno77K4HiA15Tg23wpbeF1pLfs1c5SPmYHrEpTuuRhxMwvKDwqdKiGJS9XFKzUsAF")
print("마스터 xprv 일치:", xprv(seed_trezor, "m") == VECTOR_XPRV)

title("2. BIP-32 테스트 벡터 1")
tv1 = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
print("m    :", xprv(tv1, "m") == "xprv9s21ZrQH143K3QTDL4LXw2F7HEK3wJUD2nW2nRk4stbPy6cq3jPPqjiChkVvvNKmPGJxWUtg6LnF5kejMRNNU3TGtRBeJgk33yuGBxrMPHi")
print("m/0H :", xprv(tv1, "m/0H") == "xprv9uHRZZhk6KAJC1avXpDAp4MDc3sQKNxDiPvvkX8Br5ngLNv1TxvUxt4cV1rGL5hj6KCesnDYUhd7oWgT11eZG7XnxHrnYeSvkzY7d2bhkJ7")

title("3. BIP-44 경로 m/44'/60'/0'/0/0 에서 이더리움 주소")
PATH = "m/44'/60'/0'/0/0"
doc_mn = "health embark april buyer eternal leopard want before nominee head thing tackle"
k_doc, _ = derive(mnemonic_to_seed(doc_mn), PATH)
print("eth-account 문서 예제 주소와 일치:",
      eip55(address_from_private(k_doc)[0]) == "0x61Cc15522D06983Ac7aADe23f9d5433d38e78195")
seed = mnemonic_to_seed(TEST_MNEMONIC)
k0, _ = derive(seed, PATH)
addr_raw, pub64 = address_from_private(k0)
addr = eip55(addr_raw)
lib = Account.from_mnemonic(TEST_MNEMONIC, account_path=PATH)
print("공개 키(접두 없는 64바이트) 길이:", len(pub64))
print("keccak256(공개 키) 마지막 20바이트:", addr_raw)
print("EIP-55 체크섬 주소:", addr)
print("직접 구현 == eth-account:", addr == lib.address)
for i in range(1, 3):
    print(f"m/44'/60'/0'/0/{i}:", eip55(address_from_private(derive(seed, f"m/44'/60'/0'/0/{i}")[0])[0]))
k_hidden, _ = derive(mnemonic_to_seed(TEST_MNEMONIC, "TREZOR"), PATH)
print("passphrase 'TREZOR'를 더하면:", eip55(address_from_private(k_hidden)[0]))

title("4. EIP-55 체크섬")
for a in ["0x52908400098527886E0F7030069857D2E4169EE7", "0xde709f2102306220921060314715629080e2fb77"]:
    print(a, "->", eip55(a), "| 체크섬 주소인가:", is_checksum_address(a))
i = next(j for j in range(2, len(addr)) if addr[j].isalpha())
flipped = addr[:i] + addr[i].swapcase() + addr[i + 1:]
print("한 글자 대소문자만 바꾼 주소:", flipped)
print("체크섬 통과:", is_checksum_address(flipped))

title("5. 강화 유도와 일반 유도: xpub 유출 실험")
parent_path = "m/44'/60'/0'/0"
k_par, c_par = derive(seed, parent_path)
K_par = point_of(k_par)
K_child, _ = ckd_pub(K_par, c_par, 0)
print("xpub만으로 만든 /0 주소:", eip55("0x" + keccak(K_child[0].to_bytes(32, "big") + K_child[1].to_bytes(32, "big"))[-20:].hex()))
print("개인 키로 만든 주소와 같음:", eip55("0x" + keccak(K_child[0].to_bytes(32, "big") + K_child[1].to_bytes(32, "big"))[-20:].hex()) == addr)
try:
    ckd_pub(K_par, c_par, HARDENED)
except ValueError as e:
    print("강화 자식 공개 유도:", e)
# 공격자가 아는 것: 부모 xpub(K_par, c_par) + 자식 /0 개인 키 하나
il = int.from_bytes(hmac.new(c_par, compress(K_par) + (0).to_bytes(4, "big"), hashlib.sha512).digest()[:32], "big")
recovered_parent = (k0 - il) % N
print("자식 개인 키 + 부모 xpub으로 부모 개인 키 복원:", recovered_parent == k_par)
k5, _ = ckd_priv(recovered_parent, c_par, 5)
print("복원한 부모 키로 형제 /5 키 계산 == 실제 /5:", k5 == derive(seed, "m/44'/60'/0'/0/5")[0])

# ---------------------------------------------------------------- 서명
acct = Account.from_key(k0.to_bytes(32, "big"))
assert acct.address == addr

title("6. EIP-191 personal_sign")
msg = encode_defunct(text="hello")
print("서명 대상 바이트:", repr(b"\x19" + msg.version + msg.header + msg.body))
signed = acct.sign_message(msg)
print("서명 길이:", len(signed.signature), "바이트 (r 32 + s 32 + v 1)")
print("r 앞 8바이트:", signed.r.to_bytes(32, "big")[:8].hex(), "/ v:", signed.v)
print("복원 주소 == 서명자:", Account.recover_message(msg, signature=signed.signature) == addr)
other = Account.recover_message(encode_defunct(text="hellp"), signature=signed.signature)
print("메시지 한 글자 바꿔 복원:", other, "| 서명자와 같음:", other == addr)

title("7. low-s 규칙 (EIP-2)")
half_n = N // 2
print("s <= n/2:", signed.s <= half_n)
high = Signature(vrs=(signed.v - 27 ^ 1, signed.r, N - signed.s))
pk = high.recover_public_key_from_msg_hash(signed.message_hash)
print("s를 n-s로, v를 뒤집은 서명으로 복원:", pk.to_checksum_address(), "| 서명자와 같음:", pk.to_checksum_address() == addr)
try:
    Account.recover_message(msg, signature=high.to_bytes()[:64] + bytes([high.v + 27]))
    print("eth-account recover_message: 통과")
except Exception as e:
    print("eth-account recover_message:", type(e).__name__, str(e)[:60])

title("8. 트랜잭션 서명 (전송하지 않음)")
tx = {"type": 2, "chainId": 1, "nonce": 0, "to": "0x0000000000000000000000000000000000000001",
      "value": 0, "gas": 21000, "maxFeePerGas": 30_000_000_000, "maxPriorityFeePerGas": 1_000_000_000}
stx = acct.sign_transaction(tx)
print("raw 트랜잭션 첫 바이트:", f"0x{stx.raw_transaction[0]:02x}", "(EIP-1559 타입 2) / 길이:", len(stx.raw_transaction))
print("복원한 송신자 == 서명자:", Account.recover_transaction(stx.raw_transaction) == addr)
stx10 = acct.sign_transaction({**tx, "chainId": 10})
print("chainId만 10으로 바꾼 트랜잭션 해시가 같은가:", stx.hash == stx10.hash)

title("9. EIP-712 구조화 데이터")
domain = {"name": "Yep Demo", "version": "1", "chainId": 1,
          "verifyingContract": "0xCcCCccccCCCCcCCCCCCcCcCccCcCCCcCcccccccC"}
types = {"Approval": [{"name": "owner", "type": "address"}, {"name": "action", "type": "string"},
                      {"name": "nonce", "type": "uint256"}, {"name": "deadline", "type": "uint256"}]}
message = {"owner": addr, "action": "delete-backup", "nonce": 7, "deadline": 1797465600}


def digest712(d, m):
    dt = keccak(text="EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)")
    sep = keccak(abi_encode(["bytes32", "bytes32", "bytes32", "uint256", "address"],
                            [dt, keccak(text=d["name"]), keccak(text=d["version"]), d["chainId"], d["verifyingContract"]]))
    th = keccak(text="Approval(address owner,string action,uint256 nonce,uint256 deadline)")
    hs = keccak(abi_encode(["bytes32", "address", "bytes32", "uint256", "uint256"],
                           [th, m["owner"], keccak(text=m["action"]), m["nonce"], m["deadline"]]))
    return keccak(b"\x19\x01" + sep + hs), sep


sig712 = Account.sign_typed_data(acct.key, domain, types, message)
mine, sep = digest712(domain, message)
print("domainSeparator 앞 8바이트:", sep[:8].hex())
print("직접 계산한 digest == eth-account:", mine == sig712.message_hash)
recovered = Account._recover_hash(mine, signature=sig712.signature)
print("같은 도메인에서 복원 == 서명자:", recovered == addr)
for label, d in [("chainId 10", {**domain, "chainId": 10}),
                 ("verifyingContract 다름", {**domain, "verifyingContract": "0xdDdDddDdDDddDDdDdDDdDdddDDddDddDDdDDddDd"}),
                 ("name 다름", {**domain, "name": "Other App"})]:
    r = Account._recover_hash(digest712(d, message)[0], signature=sig712.signature)
    print(f"{label} 검증자에서 복원:", r[:10] + "...", "| 서명자와 같음:", r == addr)
r = Account._recover_hash(digest712(domain, {**message, "nonce": 8})[0], signature=sig712.signature)
print("nonce를 8로 바꿔 복원 == 서명자:", r == addr)
print("같은 메시지·서명을 두 번 검증:", all(Account._recover_hash(mine, signature=sig712.signature) == addr for _ in range(2)),
      "-> 재사용 차단은 nonce를 기록하는 쪽의 몫")

# ---------------------------------------------------------------- SIWE
title("10. Sign-In with Ethereum (EIP-4361)")


def build_siwe(domain, address, uri, nonce, issued_at, expiration, chain_id=1,
               statement="Sign in to Yep Demo."):
    return (f"{domain} wants you to sign in with your Ethereum account:\n{address}\n\n{statement}\n\n"
            f"URI: {uri}\nVersion: 1\nChain ID: {chain_id}\nNonce: {nonce}\n"
            f"Issued At: {issued_at}\nExpiration Time: {expiration}")


SIWE_RE = re.compile(
    r"^(?P<domain>[^ ]+) wants you to sign in with your Ethereum account:\n"
    r"(?P<address>0x[0-9a-fA-F]{40})\n\n(?:(?P<statement>[^\n]+)\n)?\n"
    r"URI: (?P<uri>[^\n]+)\nVersion: (?P<version>1)\nChain ID: (?P<chain_id>[0-9]+)\n"
    r"Nonce: (?P<nonce>[a-zA-Z0-9]{8,})\nIssued At: (?P<issued_at>[^\n]+)"
    r"(?:\nExpiration Time: (?P<expiration>[^\n]+))?$")


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


class Server:
    def __init__(self, domain, origin):
        self.domain, self.origin = domain, origin
        self.issued, self.used = set(), set()

    def new_nonce(self, value):  # 실제 서버는 secrets.token_urlsafe 등으로 만든다
        self.issued.add(value)
        return value

    def verify(self, text, signature, now):
        m = SIWE_RE.match(text)
        if not m:
            return "형식 오류"
        f = m.groupdict()
        if f["domain"] != self.domain:
            return f"도메인 불일치({f['domain']})"
        if not f["uri"].startswith(self.origin):
            return "URI 불일치"
        if f["chain_id"] != "1":
            return "체인 불일치"
        if not is_checksum_address(f["address"]):
            return "EIP-55 주소 아님"
        if f["nonce"] not in self.issued:
            return "발급하지 않은 nonce"
        if f["nonce"] in self.used:
            return "이미 쓴 nonce"
        if f["expiration"] and now >= ts(f["expiration"]):
            return "만료"
        if now < ts(f["issued_at"]):
            return "발급 시각 이전"
        signer = Account.recover_message(encode_defunct(text=text), signature=signature)
        if signer != f["address"]:
            return "서명자 불일치"
        self.used.add(f["nonce"])
        return f"성공: 세션 주체 {signer[:10]}..."


server = Server("app.example.com", "https://app.example.com")
NOW = ts("2026-12-17T03:00:30Z")
nonce = server.new_nonce("k3Pq9ZxT4mWa")
text = build_siwe("app.example.com", addr, "https://app.example.com/login", nonce,
                  "2026-12-17T03:00:00Z", "2026-12-17T03:05:00Z")
print(text)
print("--")
sig = acct.sign_message(encode_defunct(text=text)).signature
print("정상 로그인:", server.verify(text, sig, NOW))
print("같은 메시지 재전송:", server.verify(text, sig, NOW))

n2 = server.new_nonce("Rv8LmN2qYc5d")
phish = build_siwe("app-example.evil.test", addr, "https://app.example.com/login", n2,
                   "2026-12-17T03:00:00Z", "2026-12-17T03:05:00Z")
print("다른 도메인에서 받은 서명:", server.verify(phish, acct.sign_message(encode_defunct(text=phish)).signature, NOW))

n3 = server.new_nonce("Hd4Tw7PzQ1sB")
late = build_siwe("app.example.com", addr, "https://app.example.com/login", n3,
                  "2026-12-17T03:00:00Z", "2026-12-17T03:05:00Z")
late_sig = acct.sign_message(encode_defunct(text=late)).signature
print("만료 뒤 제출:", server.verify(late, late_sig, ts("2026-12-17T03:06:00Z")))
print("문구를 바꿔 제출:", server.verify(late.replace("Sign in to Yep Demo.", "Sign in to Yep Demo!"), late_sig, NOW))
print("만들어 낸 nonce:", server.verify(late.replace(n3, "AAAAAAAAAAAA"), late_sig, NOW))
print("주소를 소문자로:", server.verify(late.replace(addr, addr.lower()), late_sig, NOW))
print("원래 메시지를 기한 안에 제출:", server.verify(late, late_sig, NOW))
print("그 메시지를 한 번 더:", server.verify(late, late_sig, NOW))

print("\n네트워크 호출 없음. 전송한 트랜잭션 없음.")
