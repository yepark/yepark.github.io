import os
from pathlib import Path
import subprocess

OPENSSL = os.environ.get("OPENSSL", "openssl")


def run(folder, *args, success=True):
    result = subprocess.run(
        [OPENSSL, *map(str, args)], cwd=folder, capture_output=True,
        timeout=30, umask=0o077,
    )
    if success and result.returncode:
        raise RuntimeError(f"openssl {args[0]} failed: {result.stderr.decode(errors='replace')}")
    if not success and result.returncode == 0:
        raise AssertionError(f"openssl {args[0]} unexpectedly succeeded")
    return result


def password_file(folder, name="password.txt", value=b"public-lab-password"):
    path = Path(folder) / name
    with path.open("xb") as handle:
        path.chmod(0o600)
        handle.write(value + b"\n")
    return f"file:{path}"


def public_der(folder, key, password=None):
    args = ["pkey", "-in", key, "-pubout", "-outform", "DER"]
    if password:
        args += ["-passin", password]
    return run(folder, *args).stdout


def make_ca(folder, prefix="ca"):
    run(folder, "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
        "-noenc", "-keyout", f"{prefix}.key", "-out", f"{prefix}.pem", "-days", "30",
        "-subj", f"/CN=Temporary {prefix} CA", "-set_serial", "1",
        "-addext", "basicConstraints=critical,CA:TRUE",
        "-addext", "keyUsage=critical,keyCertSign,cRLSign")


def make_leaf(folder, name="leaf", eku="serverAuth", extra=""):
    run(folder, "req", "-new", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
        "-noenc", "-keyout", f"{name}.key", "-out", f"{name}.csr",
        "-subj", "/CN=api.example.test")
    (Path(folder) / f"{name}.ext").write_text(
        "basicConstraints=critical,CA:FALSE\n"
        "keyUsage=critical,digitalSignature\n"
        f"extendedKeyUsage={eku}\n"
        "subjectAltName=DNS:api.example.test\n" + extra
    )
    run(folder, "x509", "-req", "-in", f"{name}.csr", "-CA", "ca.pem", "-CAkey", "ca.key",
        "-set_serial", str(100 + sum(name.encode())), "-days", "3", "-extfile", f"{name}.ext",
        "-out", f"{name}.pem")
