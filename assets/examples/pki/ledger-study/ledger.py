"""Educational SHA-256 chain and RFC 9162-style Merkle hash construction.

Not a Bitcoin/Ethereum implementation or a Certificate Transparency client.
"""

from hashlib import sha256
import json


def leaf_hash(data):
    return sha256(b"\x00" + data).digest()


def branch_hash(left, right):
    return sha256(b"\x01" + left + right).digest()


def split_size(count):
    return 1 << ((count - 1).bit_length() - 1)


def merkle_root(leaves):
    values = tuple(leaves)

    def subtree(start, count):
        if count == 0:
            return sha256(b"").digest()
        if count == 1:
            return leaf_hash(values[start])
        left_count = split_size(count)
        return branch_hash(
            subtree(start, left_count),
            subtree(start + left_count, count - left_count),
        )

    return subtree(0, len(values))


def inclusion_proof(leaves, index):
    values = tuple(leaves)
    if not 0 <= index < len(values):
        raise ValueError("Leaf index outside tree")

    def path(start, count, relative_index):
        if count == 1:
            return []
        left_count = split_size(count)
        if relative_index < left_count:
            sibling = merkle_root(values[start + left_count:start + count])
            return path(start, left_count, relative_index) + [sibling]
        sibling = merkle_root(values[start:start + left_count])
        return path(start + left_count, count - left_count, relative_index - left_count) + [sibling]

    return path(0, len(values), index)


def verify_inclusion(data, index, size, proof, expected_root):
    if not 0 <= index < size or len(expected_root) != 32:
        return False

    def directions(count, relative_index):
        if count == 1:
            return []
        left_count = split_size(count)
        if relative_index < left_count:
            return directions(left_count, relative_index) + ["right"]
        return directions(count - left_count, relative_index - left_count) + ["left"]

    sides = directions(size, index)
    if len(sides) != len(proof) or any(len(sibling) != 32 for sibling in proof):
        return False
    calculated = leaf_hash(data)
    for side, sibling in zip(sides, proof):
        calculated = branch_hash(calculated, sibling) if side == "right" else branch_hash(sibling, calculated)
    return calculated == expected_root


def block_hash(body):
    encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return sha256(b"block\x00" + encoded).hexdigest()


def make_block(height, previous, transactions):
    body = {"height": height, "previous": previous, "transactions": list(transactions)}
    return {"body": body, "hash": block_hash(body)}


def verify_chain(chain):
    previous = "0" * 64
    for height, block in enumerate(chain):
        body = block["body"]
        if body["height"] != height or body["previous"] != previous:
            return False
        if block["hash"] != block_hash(body):
            return False
        previous = block["hash"]
    return True
