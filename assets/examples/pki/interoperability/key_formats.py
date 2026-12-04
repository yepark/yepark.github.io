from hashlib import pbkdf2_hmac
from pathlib import Path
from tempfile import TemporaryDirectory

from lab_common import password_file, public_der, run


with TemporaryDirectory(prefix="key-formats-") as folder:
    print(run(folder, "version").stdout.decode().split(" (")[0].strip())
    password = password_file(folder)
    wrong = password_file(folder, "wrong.txt", b"wrong-public-lab-password")
    run(folder, "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048", "-out", "rsa8.pem")
    run(folder, "rsa", "-in", "rsa8.pem", "-traditional", "-out", "rsa1.pem")
    run(folder, "pkey", "-in", "rsa8.pem", "-pubout", "-out", "spki.pem")
    run(folder, "rsa", "-in", "rsa8.pem", "-RSAPublicKey_out", "-out", "rsa-public.pem")
    headers = []
    for filename in ("rsa8.pem", "rsa1.pem", "spki.pem", "rsa-public.pem"):
        headers.append((Path(folder) / filename).read_text().splitlines()[0])
    assert headers == ["-----BEGIN PRIVATE KEY-----", "-----BEGIN RSA PRIVATE KEY-----",
                       "-----BEGIN PUBLIC KEY-----", "-----BEGIN RSA PUBLIC KEY-----"]
    assert public_der(folder, "rsa8.pem") == public_der(folder, "rsa1.pem")
    print("RSA PKCS1/PKCS8 public-key equality=ok")
    spki = run(folder, "pkey", "-pubin", "-in", "spki.pem", "-outform", "DER").stdout
    raw = run(folder, "pkey", "-pubin", "-in", "rsa-public.pem", "-outform", "DER").stdout
    assert spki == raw == public_der(folder, "rsa8.pem")
    print("RSA public-key wrappers normalize to same SPKI=ok")

    run(folder, "genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256", "-out", "ec8.pem")
    run(folder, "ec", "-in", "ec8.pem", "-out", "ec-sec1.pem")
    assert (Path(folder) / "ec-sec1.pem").read_text().startswith("-----BEGIN EC PRIVATE KEY-----")
    assert public_der(folder, "ec8.pem") == public_der(folder, "ec-sec1.pem")
    print("EC SEC1/PKCS8 public-key equality=ok")

    run(folder, "pkcs8", "-topk8", "-in", "rsa8.pem", "-out", "encrypted.pem",
        "-v2", "aes-256-cbc", "-v2prf", "hmacWithSHA256", "-iter", "200000", "-passout", password)
    assert (Path(folder) / "encrypted.pem").read_text().startswith("-----BEGIN ENCRYPTED PRIVATE KEY-----")
    structure = run(folder, "asn1parse", "-in", "encrypted.pem").stdout.decode()
    for expected in ("PBES2", "PBKDF2", "hmacWithSHA256", "aes-256-cbc", "030D40"):
        assert expected in structure, expected
    assert public_der(folder, "encrypted.pem", password) == spki
    run(folder, "pkey", "-in", "encrypted.pem", "-passin", wrong, "-noout", success=False)
    print("PBES2/PBKDF2-HMAC-SHA256/AES-256-CBC iterations=200000")
    print("encrypted-key roundtrip=ok; wrong password=rejected")

    composed = "café".encode("utf-8")
    decomposed = "cafe\u0301".encode("utf-8")
    salt = b"public-lab-salt!"
    derive = lambda value: pbkdf2_hmac("sha256", value, salt, 1000, 32)
    assert composed != decomposed and derive(composed) != derive(decomposed)
    assert derive(composed) == derive(composed)
    assert derive(composed) != pbkdf2_hmac("sha256", composed, salt + b"!", 1000, 32)
    print("PBKDF2: changed password bytes or salt produce different keys=ok")
