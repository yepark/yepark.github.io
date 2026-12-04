from tempfile import TemporaryDirectory

from lab_common import run


with TemporaryDirectory(prefix="dh-agreement-") as folder:
    run(folder, "genpkey", "-genparam", "-algorithm", "DH", "-pkeyopt", "group:ffdhe2048",
        "-out", "parameters.pem")
    for peer in ("alice", "bob", "eve"):
        run(folder, "genpkey", "-paramfile", "parameters.pem", "-out", f"{peer}.key")
        run(folder, "pkey", "-in", f"{peer}.key", "-pubout", "-out", f"{peer}.pub")
    derive = lambda local, remote: run(folder, "pkeyutl", "-derive", "-inkey", f"{local}.key",
                                       "-peerkey", f"{remote}.pub").stdout
    alice_bob = derive("alice", "bob")
    bob_alice = derive("bob", "alice")
    alice_eve = derive("alice", "eve")
    eve_alice = derive("eve", "alice")
    bob_eve = derive("bob", "eve")
    eve_bob = derive("eve", "bob")
    assert alice_bob == bob_alice and 0 < len(alice_bob) <= 256
    assert alice_eve == eve_alice and alice_bob != alice_eve
    assert bob_eve == eve_bob and alice_eve != bob_eve
    print(f"ffdhe2048: Alice/Bob shared-secret equality=ok; bytes={len(alice_bob)}")
    print("peer replacement: Alice/Eve and Bob/Eve each agree on different secrets=ok")
    print("peer identity authentication and application KDF are not implemented")
