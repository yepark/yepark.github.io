"""ML-DSA(FIPS 204) 서명 실험.

cryptography 50.0.1 기준. 키는 매번 새로 만들므로 키·서명 값은 실행마다 다르다.
비밀 키 값은 출력하지 않고 길이만 출력한다.
"""
import hashlib
import platform
import statistics
import time

import cryptography
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, mldsa, padding, rsa

MSG = b"firmware v1.2.3 image digest"
ML_DSA = {
    "ML-DSA-44": mldsa.MLDSA44PrivateKey,
    "ML-DSA-65": mldsa.MLDSA65PrivateKey,
    "ML-DSA-87": mldsa.MLDSA87PrivateKey,
}


def verify_ok(pub, sig, msg, **kw) -> str:
    try:
        pub.verify(sig, msg, **kw)
        return "통과"
    except InvalidSignature:
        return "InvalidSignature"


def section(title: str) -> None:
    print(f"\n== {title} ==")


def main() -> None:
    print(f"Python {platform.python_version()}, cryptography {cryptography.__version__}")

    # 1. 키 생성, 서명, 검증
    section("1. ML-DSA 키 생성 -> 서명 -> 검증")
    for name, cls in ML_DSA.items():
        sk = cls.generate()
        pk = sk.public_key()
        sig = sk.sign(MSG)
        print(f"{name}: 검증={verify_ok(pk, sig, MSG)}, 서명 앞 8바이트={sig[:8].hex()}")

    # 2. 크기 측정
    section("2. 크기 측정 (바이트)")
    print(f"{'알고리즘':<12} {'공개 키':>8} {'개인 키':>8} {'서명':>8}")
    for name, cls in ML_DSA.items():
        sk = cls.generate()
        pub = sk.public_key().public_bytes_raw()
        seed = sk.private_bytes_raw()
        sig = sk.sign(MSG)
        print(f"{name:<12} {len(pub):>8} {len(seed):>8} {len(sig):>8}   (개인 키 = 시드)")
        # 시드만으로 같은 키가 복원되는지
        again = cls.from_seed_bytes(seed)
        same = again.public_key().public_bytes_raw() == pub
        print(f"{'':<12} 시드에서 복원한 공개 키 일치: {same}")

    ed = ed25519.Ed25519PrivateKey.generate()
    print(f"{'Ed25519':<12} {len(ed.public_key().public_bytes_raw()):>8} "
          f"{len(ed.private_bytes_raw()):>8} {len(ed.sign(MSG)):>8}")

    p256 = ec.generate_private_key(ec.SECP256R1())
    p256_pub = p256.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    p256_priv = p256.private_numbers().private_value.to_bytes(32, "big")
    p256_sig_lens = sorted({len(p256.sign(MSG, ec.ECDSA(hashes.SHA256()))) for _ in range(200)})
    print(f"{'ECDSA P-256':<12} {len(p256_pub):>8} {len(p256_priv):>8} "
          f"{str(p256_sig_lens[0]) + "~" + str(p256_sig_lens[-1]):>8}   (공개 키=비압축 점, 서명=DER, 200회)")

    r = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    r_mod = r.public_key().public_numbers().n.to_bytes(256, "big")
    r_pkcs8 = r.private_bytes(serialization.Encoding.DER,
                              serialization.PrivateFormat.PKCS8,
                              serialization.NoEncryption())
    r_sig = r.sign(MSG, padding.PSS(padding.MGF1(hashes.SHA256()), padding.PSS.DIGEST_LENGTH), hashes.SHA256())
    print(f"{'RSA-2048':<12} {len(r_mod):>8} {len(r_pkcs8):>8} {len(r_sig):>8}"
          f"   (공개 키=모듈러스, 개인 키=PKCS#8 DER)")
    lens = sorted({len(rsa.generate_private_key(65537, 2048).private_bytes(
        serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption())) for _ in range(20)})
    print(f"RSA-2048 PKCS#8 DER 길이 범위(키 20개): {lens[0]}~{lens[-1]}")
    k65 = mldsa.MLDSA65PrivateKey.generate()
    der_priv = k65.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                                 serialization.NoEncryption())
    der_pub = k65.public_key().public_bytes(serialization.Encoding.DER,
                                            serialization.PublicFormat.SubjectPublicKeyInfo)
    print(f"ML-DSA-65 PKCS#8 DER 개인 키: {len(der_priv)} 바이트, SPKI DER 공개 키: {len(der_pub)} 바이트")

    # 3. 변조 실험
    section("3. 변조하면 검증이 실패한다 (ML-DSA-65)")
    sk = mldsa.MLDSA65PrivateKey.generate()
    pk = sk.public_key()
    sig = sk.sign(MSG)
    bad_msg = bytes([MSG[0] ^ 0x01]) + MSG[1:]
    bad_sig = sig[:100] + bytes([sig[100] ^ 0x01]) + sig[101:]
    other_pk = mldsa.MLDSA65PrivateKey.generate().public_key()
    print(f"원본: {verify_ok(pk, sig, MSG)}")
    print(f"메시지 1바이트 변경: {verify_ok(pk, sig, bad_msg)}")
    print(f"서명 1바이트 변경: {verify_ok(pk, bad_sig, MSG)}")
    print(f"다른 공개 키로 검증: {verify_ok(other_pk, sig, MSG)}")

    # 4. 컨텍스트 문자열
    section("4. 컨텍스트 문자열 (ctx)")
    sig_ctx = sk.sign(MSG, context=b"app-v1")
    print(f"ctx=app-v1로 서명, ctx=app-v1로 검증: {verify_ok(pk, sig_ctx, MSG, context=b'app-v1')}")
    print(f"ctx=app-v1로 서명, ctx=app-v2로 검증: {verify_ok(pk, sig_ctx, MSG, context=b'app-v2')}")
    print(f"ctx=app-v1로 서명, ctx 없이 검증: {verify_ok(pk, sig_ctx, MSG)}")
    print(f"ctx 255바이트로 서명: {len(sk.sign(MSG, context=b'x' * 255))} 바이트 서명")
    try:
        sk.sign(MSG, context=b"x" * 256)
    except ValueError as e:
        print(f"ctx 256바이트로 서명: ValueError: {e}")

    # 5. 같은 메시지를 두 번 서명
    section("5. 같은 메시지를 두 번 서명")
    s1, s2 = sk.sign(MSG), sk.sign(MSG)
    print(f"두 서명이 같은가: {s1 == s2}")
    print(f"서명1 앞 8바이트: {s1[:8].hex()}")
    print(f"서명2 앞 8바이트: {s2[:8].hex()}")
    print(f"둘 다 검증: {verify_ok(pk, s1, MSG)}, {verify_ok(pk, s2, MSG)}")
    e1, e2 = ed.sign(MSG), ed.sign(MSG)
    print(f"비교: Ed25519 두 서명이 같은가: {e1 == e2}")

    # 6. external mu
    section("6. external mu (메시지 대표값을 따로 계산)")
    hasher = mldsa.MLDSAMuHasher(pk, context=b"app-v1")
    for chunk in (b"firmware v1.2.3 ", b"image digest"):  # 조각으로 나눠 넣는다
        hasher.update(chunk)
    mu = hasher.finalize()
    print(f"mu 길이: {len(mu)} 바이트")
    # FIPS 204 Algorithm 7: tr = H(pk, 64), M' = 0 || len(ctx) || ctx || M, mu = H(tr || M', 64)
    tr = hashlib.shake_256(pk.public_bytes_raw()).digest(64)
    m_prime = bytes([0, len(b"app-v1")]) + b"app-v1" + MSG
    mu_manual = hashlib.shake_256(tr + m_prime).digest(64)
    print(f"SHAKE256으로 직접 계산한 mu와 같은가: {mu == mu_manual}")
    sig_mu = sk.sign_mu(mu)
    print(f"sign_mu 서명을 verify(ctx=app-v1)로 검증: {verify_ok(pk, sig_mu, MSG, context=b'app-v1')}")
    try:
        pk.verify_mu(sig_ctx, mu)
        print("sign(ctx=app-v1) 서명을 verify_mu로 검증: 통과")
    except InvalidSignature:
        print("sign(ctx=app-v1) 서명을 verify_mu로 검증: InvalidSignature")

    # 7. 속도
    section("7. 연산 시간 (이 컨테이너, 중앙값, 마이크로초)")

    def bench(fn, n):
        ts = []
        for _ in range(n):
            t = time.perf_counter()
            fn()
            ts.append(time.perf_counter() - t)
        return statistics.median(ts) * 1e6

    rows = []
    for name, cls in ML_DSA.items():
        k = cls.generate()
        p = k.public_key()
        s = k.sign(MSG)
        rows.append((name, bench(cls.generate, 300), bench(lambda: k.sign(MSG), 300),
                     bench(lambda: p.verify(s, MSG), 300)))
    ek = ed25519.Ed25519PrivateKey.generate()
    ep, es = ek.public_key(), ek.sign(MSG)
    rows.append(("Ed25519", bench(ed25519.Ed25519PrivateKey.generate, 300),
                 bench(lambda: ek.sign(MSG), 300), bench(lambda: ep.verify(es, MSG), 300)))
    pk256 = ec.generate_private_key(ec.SECP256R1())
    pp, ps = pk256.public_key(), pk256.sign(MSG, ec.ECDSA(hashes.SHA256()))
    rows.append(("ECDSA P-256", bench(lambda: ec.generate_private_key(ec.SECP256R1()), 300),
                 bench(lambda: pk256.sign(MSG, ec.ECDSA(hashes.SHA256())), 300),
                 bench(lambda: pp.verify(ps, MSG, ec.ECDSA(hashes.SHA256())), 300)))
    pss = padding.PSS(padding.MGF1(hashes.SHA256()), padding.PSS.DIGEST_LENGTH)
    rp, rs = r.public_key(), r.sign(MSG, pss, hashes.SHA256())
    rows.append(("RSA-2048", bench(lambda: rsa.generate_private_key(65537, 2048), 20),
                 bench(lambda: r.sign(MSG, pss, hashes.SHA256()), 300),
                 bench(lambda: rp.verify(rs, MSG, pss, hashes.SHA256()), 300)))
    print(f"{'알고리즘':<12} {'키 생성':>9} {'서명':>9} {'검증':>9}")
    for name, g, s_, v in rows:
        print(f"{name:<12} {g:>9.1f} {s_:>9.1f} {v:>9.1f}")

    # 서명 시간은 재시도 횟수에 따라 들쭉날쭉하다
    k = mldsa.MLDSA65PrivateKey.generate()
    ts = []
    for i in range(500):
        m = MSG + i.to_bytes(4, "big")
        t = time.perf_counter()
        k.sign(m)
        ts.append((time.perf_counter() - t) * 1e6)
    ts.sort()
    print(f"ML-DSA-65 서명 500회(메시지마다 다름): 최소 {ts[0]:.1f}, 중앙값 {statistics.median(ts):.1f}, "
          f"최대 {ts[-1]:.1f}, 최대/최소 {ts[-1] / ts[0]:.1f}배")
    v = []
    p65 = k.public_key()
    sigs = [(MSG + i.to_bytes(4, "big"), k.sign(MSG + i.to_bytes(4, "big"))) for i in range(500)]
    for m, sg in sigs:
        t = time.perf_counter()
        p65.verify(sg, m)
        v.append((time.perf_counter() - t) * 1e6)
    v.sort()
    print(f"ML-DSA-65 검증 500회: 최소 {v[0]:.1f}, 중앙값 {statistics.median(v):.1f}, "
          f"최대 {v[-1]:.1f}, 최대/최소 {v[-1] / v[0]:.1f}배")


if __name__ == "__main__":
    main()
