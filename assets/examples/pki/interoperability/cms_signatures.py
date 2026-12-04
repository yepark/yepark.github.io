from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from lab_common import make_ca, make_leaf, run


with TemporaryDirectory(prefix="cms-signatures-") as folder:
    make_ca(folder)
    make_leaf(folder, "signer", "emailProtection")
    original = b"amount=100\nrecipient=study\n"
    (Path(folder) / "content.txt").write_bytes(original)
    sign_args = ("cms", "-sign", "-binary", "-in", "content.txt", "-signer", "signer.pem",
                 "-inkey", "signer.key", "-md", "sha256", "-outform", "DER")
    run(folder, *sign_args, "-out", "detached.der")
    run(folder, *sign_args, "-nodetach", "-out", "attached.der")
    verify_args = ("cms", "-verify", "-binary", "-inform", "DER")
    detached = run(folder, *verify_args, "-in", "detached.der", "-content", "content.txt",
                   "-CAfile", "ca.pem")
    attached = run(folder, *verify_args, "-in", "attached.der", "-CAfile", "ca.pem")
    assert detached.stdout == attached.stdout == original
    print("CMS attached/detached verified output equality=ok")

    details = run(folder, "cms", "-cmsout", "-print", "-inform", "DER", "-in", "detached.der").stdout.decode()
    for attribute in ("contentType", "messageDigest", "signingTime"):
        assert attribute in details
    print("signed attributes: contentType, messageDigest, signingTime=present")

    (Path(folder) / "changed.txt").write_bytes(original.replace(b"100", b"900"))
    run(folder, *verify_args, "-in", "detached.der", "-content", "changed.txt",
        "-CAfile", "ca.pem", success=False)
    print("changed detached content=rejected")
    (Path(folder) / "crlf.txt").write_bytes(original.replace(b"\n", b"\r\n"))
    run(folder, *verify_args, "-in", "detached.der", "-content", "crlf.txt",
        "-CAfile", "ca.pem", success=False)
    print("LF to CRLF with binary verification=rejected")

    encoded = (Path(folder) / "detached.der").read_bytes()
    digest = sha256(original).digest()
    assert encoded.count(digest) == 1
    changed = encoded.replace(digest, bytes([digest[0] ^ 1]) + digest[1:], 1)
    (Path(folder) / "changed-attribute.der").write_bytes(changed)
    run(folder, *verify_args, "-in", "changed-attribute.der", "-content", "content.txt",
        "-CAfile", "ca.pem", success=False)
    print("changed signed messageDigest attribute=rejected")

    run(folder, *verify_args, "-in", "detached.der", "-content", "content.txt",
        "-no-CAfile", "-no-CApath", "-no-CAstore", success=False)
    assert run(folder, *verify_args, "-in", "detached.der", "-content", "content.txt",
               "-noverify").stdout == original
    print("embedded certificate without trusted CA=rejected")
    print("noverify: signature/content checked, certificate trust skipped=ok")
