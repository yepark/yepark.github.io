from pathlib import Path
from tempfile import TemporaryDirectory
import time

from lab_common import make_ca, make_leaf, run


with TemporaryDirectory(prefix="certificate-policy-") as folder:
    make_ca(folder)
    make_leaf(folder)
    make_leaf(folder, "client", "clientAuth")
    make_leaf(folder, "unknown", extra="1.3.6.1.4.1.55555.1=DER:05:00\n")
    make_leaf(folder, "critical", extra="1.3.6.1.4.1.55555.1=critical,DER:05:00\n")
    verify = ("verify", "-CAfile", "ca.pem", "-purpose", "sslserver",
              "-verify_hostname", "api.example.test")
    run(folder, *verify, "leaf.pem")
    print("trusted CA + serverAuth + matching SAN=accepted")
    run(folder, *verify, "unknown.pem")
    print("unknown noncritical extension=accepted by this verifier")
    result = run(folder, *verify, "critical.pem", success=False)
    assert b"unhandled critical extension" in result.stderr
    print("unknown critical extension=rejected")
    run(folder, "verify", "-CAfile", "ca.pem", "client.pem")
    result = run(folder, *verify, "client.pem", success=False)
    assert b"unsuitable certificate purpose" in result.stderr
    print("clientAuth leaf: default purpose=accepted; sslserver=rejected")
    result = run(folder, "verify", "-CAfile", "ca.pem", "-purpose", "sslserver",
                 "-verify_hostname", "other.example.test", "leaf.pem", success=False)
    assert b"hostname mismatch" in result.stderr
    print("wrong hostname=rejected")
    result = run(folder, *verify, "-attime", str(int(time.time()) + 10 * 86400), "leaf.pem", success=False)
    assert b"certificate has expired" in result.stderr
    print("leaf validity evaluated ten days later=rejected")
    run(folder, "verify", "-no-CAfile", "-no-CApath", "-no-CAstore", "leaf.pem", success=False)
    print("missing trust anchor=rejected")
    der = run(folder, "x509", "-in", "leaf.pem", "-outform", "DER").stdout
    (Path(folder) / "changed.der").write_bytes(der[:-1] + bytes([der[-1] ^ 1]))
    run(folder, "x509", "-inform", "DER", "-in", "changed.der", "-out", "changed.pem")
    run(folder, *verify, "changed.pem", success=False)
    print("modified certificate signature=rejected")
