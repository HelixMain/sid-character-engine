"""Export/import conformance (handoff §25 export/import, §48 asset refs).

Groundwork only: moving the genome *document* between systems with its
hash integrity verified. Nothing here mints or publishes an identity.
"""
import copy
import json
import pathlib
import unittest

from sid_character_engine import (
    GenomeError,
    build_genome,
    export_genome,
    import_genome,
)

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "examples" / "example-genome.json"

# Asset references ride in passthrough/character sections and must survive
# export/import verbatim (§48: "Export/import preserves asset references").
RAW = {
    "schema_version": "sid-character-genome/1.0",
    "sid": "did:sid:export-test-1",
    "age": 29,
    "face": {"eyes": {"color": "brown"}},
    "character": {
        "reference_sheet_hashes": ["a" * 64, "b" * 64],
        "renderer_bindings": {"image": {"adapter": "flux", "version": "1"}},
    },
    "future_asset_section": {"gloss_maps": ["c" * 64]},
}


class ExportImportTests(unittest.TestCase):
    def test_round_trip_preserves_hashes_and_asset_references(self):
        genome = build_genome(RAW)
        text = export_genome(genome)
        back = import_genome(text)
        self.assertEqual(back.to_dict(), genome.to_dict())
        self.assertEqual(back.manifest_hash, genome.manifest_hash)
        self.assertEqual(back.genome_hash, genome.genome_hash)
        self.assertEqual(
            back.section("character")["reference_sheet_hashes"], ["a" * 64, "b" * 64]
        )
        self.assertEqual(back.section("future_asset_section"), {"gloss_maps": ["c" * 64]})
        # re-export is byte-identical (deterministic, order-independent)
        self.assertEqual(export_genome(back), text)

    def test_example_fixture_round_trips(self):
        data = json.loads(EXAMPLE.read_text())
        back = import_genome(export_genome(data))
        self.assertEqual(back.manifest_hash, data["manifest_hash"])

    def test_tampered_import_rejected(self):
        text = export_genome(build_genome(RAW))
        tampered = text.replace('"brown"', '"blue"')
        self.assertNotEqual(tampered, text)
        with self.assertRaises(GenomeError):
            import_genome(tampered)

    def test_unstamped_import_rejected(self):
        raw = copy.deepcopy(RAW)  # no manifest_hash
        with self.assertRaises(GenomeError):
            import_genome(json.dumps(raw))

    def test_garbage_import_rejected(self):
        with self.assertRaises(GenomeError):
            import_genome("not json at all")
        with self.assertRaises(GenomeError):
            import_genome('["an", "array"]')


if __name__ == "__main__":
    unittest.main()
