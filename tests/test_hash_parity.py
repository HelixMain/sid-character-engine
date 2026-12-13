"""Hash parity with the settled v1 contract (sid-render-adapters).

The expected vectors here are recomputed independently in the test —
a hand-written canonical string plus hashlib, and an explicit
json.dumps(...) call written out in the test — never by calling the
library's own canonicaliser. If this producer's hashing ever drifts
from the render adapters' definition, these tests fail.
"""
import hashlib
import json
import unittest

from sid_character_engine import (
    compute_genome_hash,
    compute_manifest_hash,
)

# Independent vector 1: hand-written canonical string.
TINY = {"age": 30, "schema_version": "sid-character-genome/1.0"}
TINY_CANONICAL = b'{"age":30,"schema_version":"sid-character-genome/1.0"}'
# sha256(TINY_CANONICAL), computed outside this library:
TINY_MANIFEST_HASH = "283401d4e3c7c162bed18b31830a46e64cfb8414c2ea284e99aed569059d77d4"


class HashParityTests(unittest.TestCase):
    def test_manifest_hash_matches_independent_vector(self):
        # sanity: the hand-written string really is the canonical form
        self.assertEqual(
            json.dumps(TINY, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False).encode("utf-8"),
            TINY_CANONICAL,
        )
        self.assertEqual(hashlib.sha256(TINY_CANONICAL).hexdigest(), TINY_MANIFEST_HASH)
        self.assertEqual(compute_manifest_hash(TINY), TINY_MANIFEST_HASH)

    def test_manifest_hash_excludes_itself(self):
        stamped = dict(TINY, manifest_hash="f" * 64)
        self.assertEqual(compute_manifest_hash(stamped), TINY_MANIFEST_HASH)

    def test_genome_hash_includes_manifest_hash_field(self):
        doc = dict(TINY, manifest_hash="f" * 64)
        expected = hashlib.sha256(
            json.dumps(doc, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        self.assertEqual(compute_genome_hash(doc), expected)

    def test_key_order_and_non_ascii(self):
        a = {"schema_version": "sid-character-genome/1.0", "age": 41,
             "voice": {"pitch": "báritone"}}
        b = {"voice": {"pitch": "báritone"}, "age": 41,
             "schema_version": "sid-character-genome/1.0"}
        self.assertEqual(compute_manifest_hash(a), compute_manifest_hash(b))
        expected = hashlib.sha256(
            json.dumps(a, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        self.assertEqual(compute_manifest_hash(a), expected)


if __name__ == "__main__":
    unittest.main()
