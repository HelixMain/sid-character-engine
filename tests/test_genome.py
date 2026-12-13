"""Genome model + producer validation tests."""
import copy
import json
import pathlib
import unittest

from sid_character_engine import (
    AGE_FLOOR,
    GenomeError,
    build_genome,
    finalize_genome,
    load_genome,
    validate_genome,
    verify_manifest_hash,
)

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "examples" / "example-genome.json"

RAW = {
    "schema_version": "sid-character-genome/1.0",
    "sid": "did:sid:test",
    "age": 34,
    "face": {"eyes": {"color": "green"}},
    "hair": {"color": "auburn"},
    "future_section": {"unknown": "passthrough"},
}


class GenomeModelTests(unittest.TestCase):
    def test_build_stamps_correct_manifest_hash(self):
        g = build_genome(RAW)
        self.assertEqual(len(g.manifest_hash), 64)
        self.assertTrue(verify_manifest_hash(g.to_dict()))
        self.assertEqual(g.age, 34)
        self.assertEqual(g.section("future_section"), {"unknown": "passthrough"})

    def test_finalize_is_idempotent_and_replaces_stale_hash(self):
        stamped = finalize_genome(dict(RAW, manifest_hash="0" * 64))
        self.assertEqual(stamped["manifest_hash"], finalize_genome(RAW)["manifest_hash"])
        self.assertEqual(finalize_genome(stamped), stamped)

    def test_example_fixture_loads_and_verifies(self):
        data = json.loads(EXAMPLE.read_text())
        g = load_genome(data)
        self.assertTrue(verify_manifest_hash(data))
        self.assertEqual(g.manifest_hash, data["manifest_hash"])
        self.assertEqual(g.schema_version, "sid-character-genome/1.0")

    def test_age_floor_enforced(self):
        bad = dict(RAW, age=AGE_FLOOR - 1)
        with self.assertRaises(GenomeError) as ctx:
            validate_genome(bad)
        self.assertIn("age floor", str(ctx.exception))
        with self.assertRaises(GenomeError):
            validate_genome(dict(RAW, age=True))  # bool is not an integer age

    def test_missing_schema_version_rejected(self):
        bad = copy.deepcopy(RAW)
        del bad["schema_version"]
        with self.assertRaises(GenomeError):
            validate_genome(bad)

    def test_non_mapping_rejected(self):
        with self.assertRaises(GenomeError):
            validate_genome(["not", "a", "genome"])  # type: ignore[arg-type]

    def test_consumed_sections_must_be_objects(self):
        with self.assertRaises(GenomeError):
            validate_genome(dict(RAW, face="green eyes"))

    def test_bad_manifest_hash_shape_rejected_on_validate(self):
        with self.assertRaises(GenomeError):
            validate_genome(dict(RAW, manifest_hash="not-hex"))


if __name__ == "__main__":
    unittest.main()
