from copy import deepcopy
import unittest

from ledger import block_hash, inclusion_proof, make_block, merkle_root, verify_chain, verify_inclusion


class MerkleTest(unittest.TestCase):
    def test_all_positions_and_irregular_sizes(self):
        checked = 0
        for count in (1, 3, 5, 6, 9):
            leaves = [f"tx-{index}".encode() for index in range(count)]
            original = leaves.copy()
            root = merkle_root(leaves)
            for index, leaf in enumerate(leaves):
                self.assertTrue(verify_inclusion(leaf, index, count, inclusion_proof(leaves, index), root))
                checked += 1
            self.assertEqual(leaves, original)
        print(f"PASS irregular trees: {checked} positions; original lists unchanged")

    def test_empty_tree_has_no_inclusion_proof(self):
        self.assertEqual(merkle_root([]).hex(), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
        with self.assertRaises(ValueError):
            inclusion_proof([], 0)

    def test_wrong_value_index_size_and_proof_are_rejected(self):
        leaves = [f"tx-{index}".encode() for index in range(5)]
        root = merkle_root(leaves)
        proof = inclusion_proof(leaves, 2)
        self.assertFalse(verify_inclusion(b"forged", 2, 5, proof, root))
        self.assertFalse(verify_inclusion(leaves[2], 1, 5, proof, root))
        self.assertFalse(verify_inclusion(leaves[2], 2, 2, proof, root))
        self.assertFalse(verify_inclusion(leaves[2], 2, 5, proof + [bytes(32)], root))
        changed = proof.copy()
        changed[0] = bytes([proof[0][0] ^ 1]) + proof[0][1:]
        self.assertFalse(verify_inclusion(leaves[2], 2, 5, changed, root))
        print("PASS altered leaf/index/sibling, invalid size and extra proof node rejected")

    def test_odd_tree_is_not_implicit_leaf_duplication(self):
        leaves = [b"a", b"b", b"c"]
        self.assertNotEqual(merkle_root(leaves), merkle_root(leaves + [b"c"]))


class ChainTest(unittest.TestCase):
    def setUp(self):
        self.chain = []
        previous = "0" * 64
        for height, transaction in enumerate(("Alice->Bob:5", "Bob->Carol:3", "Carol->Dave:1")):
            block = make_block(height, previous, [transaction])
            self.chain.append(block)
            previous = block["hash"]

    def test_edit_is_detected(self):
        self.assertTrue(verify_chain(self.chain))
        changed = deepcopy(self.chain)
        changed[1]["body"]["transactions"][0] = "Bob->Carol:30"
        self.assertFalse(verify_chain(changed))
        print("PASS changed middle block detected")

    def test_rewriting_all_hashes_still_passes_local_checks(self):
        trusted_tip = self.chain[-1]["hash"]
        changed = deepcopy(self.chain)
        changed[1]["body"]["transactions"][0] = "Bob->Carol:30"
        previous = "0" * 64
        for block in changed:
            block["body"]["previous"] = previous
            block["hash"] = block_hash(block["body"])
            previous = block["hash"]
        self.assertTrue(verify_chain(changed))
        self.assertNotEqual(changed[-1]["hash"], trusted_tip)
        print("PASS full rewrite passes local consistency; trusted tip differs")


if __name__ == "__main__":
    unittest.main(verbosity=2)
