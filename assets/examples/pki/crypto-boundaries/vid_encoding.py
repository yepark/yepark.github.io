"""Inspect a synthetic GPKI HashContent encoding. Does not produce a VID."""

from hashlib import sha256
from pathlib import Path
import os
import subprocess
import tempfile


OPENSSL = os.environ.get("OPENSSL", "openssl")


def encode_hash_content(idn, random_bytes):
    if not idn.isascii() or not idn.isdigit() or len(idn) not in (10, 13):
        raise ValueError("Study IDN must contain 10 or 13 ASCII digits")
    if len(random_bytes) != 20:
        raise ValueError("This profile requires 160 random bits")
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        config = folder / "input.cnf"
        target = folder / "hash-content.der"
        config.write_text(
            "asn1=SEQUENCE:content\n[content]\n"
            f"idn=PRINTABLESTRING:{idn}\n"
            f"randomNum=FORMAT:HEX,BITSTRING:{random_bytes.hex()}\n"
        )
        subprocess.run([OPENSSL, "asn1parse", "-genconf", str(config), "-out", str(target), "-noout"], check=True)
        return target.read_bytes()


def main():
    idn = "0000000000000"
    random_bytes = bytes(range(20))
    encoded = encode_hash_content(idn, random_bytes)
    expected = b"\x30\x26\x13\x0d" + idn.encode("ascii") + b"\x03\x15\x00" + random_bytes
    assert encoded == expected
    concatenated = idn.encode("ascii") + random_bytes
    assert sha256(encoded).digest() != sha256(concatenated).digest()
    assert encode_hash_content(idn, random_bytes[:-1] + b"\xff") != encoded
    for bad_idn, bad_random in [("000-0000000000", random_bytes), (idn, bytes(19))]:
        try:
            encode_hash_content(bad_idn, bad_random)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid profile input accepted")
    print(f"HashContent DER ({len(encoded)} bytes): {encoded.hex()}")
    print(f"DER SHA-256 fingerprint: {sha256(encoded).hexdigest()}")
    print(f"Concatenated SHA-256 fingerprint: {sha256(concatenated).hexdigest()}")
    print("PASS encoding changes hash input; random bit changes encoding")
    print("PASS separators and a 19-byte random value rejected by study wrapper")
    print("NO VID/EVID OR CA INTEROPERABILITY CLAIMED")


if __name__ == "__main__":
    main()
