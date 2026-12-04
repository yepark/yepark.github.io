from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat, pkcs12

from lab_common import make_ca, make_leaf, password_file, public_der, run


with TemporaryDirectory(prefix="pkcs12-identity-") as folder:
    make_ca(folder)
    make_leaf(folder)
    make_ca(folder, "other")
    password = password_file(folder)
    wrong = password_file(folder, "wrong.txt", b"wrong-public-lab-password")
    run(folder, "pkcs12", "-export", "-inkey", "leaf.key", "-in", "leaf.pem",
        "-certfile", "ca.pem", "-name", "study-identity", "-out", "identity.p12",
        "-keypbe", "AES-256-CBC", "-certpbe", "AES-256-CBC", "-macalg", "sha256",
        "-iter", "200000", "-passout", password)
    info = run(folder, "pkcs12", "-in", "identity.p12", "-passin", password, "-info", "-noout")
    assert info.stdout == b""
    assert b"MAC: sha256, Iteration 200000" in info.stderr
    assert b"PBES2, PBKDF2, AES-256-CBC, Iteration 200000" in info.stderr
    print("PKCS12 MAC=SHA256; key/certificate encryption=PBES2 AES-256-CBC")
    print("info -noout: no credential output=ok")
    run(folder, "pkcs12", "-in", "identity.p12", "-passin", wrong, "-info", "-noout", success=False)
    print("wrong bundle password=rejected")
    data = (Path(folder) / "identity.p12").read_bytes()
    identity = pkcs12.load_pkcs12(data, b"public-lab-password")
    key = identity.key
    certificate = identity.cert.certificate
    assert identity.cert.friendly_name == b"study-identity"
    assert len(identity.additional_certs) == 1
    key_public = key.public_key().public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo)
    cert_public = certificate.public_key().public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo)
    assert key_public == cert_public == public_der(folder, "leaf.key")
    print("loaded key/certificate SPKI equality=ok; additional certificates=1")
    print("friendlyName=study-identity (display label only)")
    run(folder, "verify", "-CAfile", "ca.pem", "-purpose", "sslserver",
        "-verify_hostname", "api.example.test", "leaf.pem")
    run(folder, "verify", "-CAfile", "other.pem", "-purpose", "sslserver",
        "-verify_hostname", "api.example.test", "leaf.pem", success=False)
    print("same decoded certificate: expected CA=accepted; unrelated CA=rejected")
    run(folder, "pkcs12", "-export", "-inkey", "other.key", "-in", "leaf.pem",
        "-out", "mismatch.p12", "-passout", password, success=False)
    print("exporting a mismatched key/certificate pair=rejected")
