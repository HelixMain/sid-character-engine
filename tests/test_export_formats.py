"""Export/import round trip across every format the code supports (§4).

Two questions this suite answers with evidence:

1. Does a round trip preserve identity (``manifest_hash``, ``genome_hash``)
   and lineage/provenance sections? — for every implemented format.
2. What happens in formats the standard names but the code does not
   implement? — a clear error naming the implemented ones. Those are the
   reported DEFECTS, listed in ``DECLARED_NOT_IMPLEMENTED``.
"""
import json
import unittest

from sid_character_engine import (
    DECLARED_NOT_IMPLEMENTED,
    IMPLEMENTED_NAMES,
    GenomeError,
    build_genome,
    compute_manifest_hash,
    export_formats,
    export_genome,
    import_genome,
)

# A genome carrying every kind of thing a round trip must not lose: identity,
# appearance, motion, voice, references, lineage and provenance/licences.
RAW = {
    "schema_version": "sid-character-genome/1.0",
    "sid": "did:sid:roundtrip-1",
    "age": 31,
    "face": {"eyes": {"color": "grey"}, "freckles": {"count": "sparse"}},
    "hair": {"color": "chestnut", "style": "short"},
    "skin": {"tone": "medium"},
    "body": {"build": "average", "height_cm": 178},
    "clothing": {"layers": ["shirt", "coat"]},
    "accessories": {"glasses": True},
    "expressions": {"neutral": "calm", "smile": "warm"},
    "motion": {"gait": "measured", "gesture_set": "restrained"},
    "voice": {"reference": "asset:voice-1", "pitch": "baritone"},
    "geometry": {"format": "vrm-1.0", "asset": "asset:body-vrm"},
    "textures": {"skin_map": "asset:tex-skin"},
    "rig": {"standard": "humanoid", "asset": "asset:rig"},
    "character": {
        "reference_sheet_hashes": ["a" * 64, "b" * 64],
        "renderer_bindings": {"flux": "c" * 64},
    },
    "lineage": {
        "parent_sid": "did:sid:roundtrip-parent",
        "template_id": "tpl_actor_01",
        "generation": 2,
    },
    "provenance": {
        "licenses": [{"asset": "asset:body-vrm", "license": "CC0-1.0"}],
        "revisions": [{"rev": 1, "note": "initial genome"}],
    },
}

# The certificate block that binds this genome. It must survive too: the
# certificate only stores hashes, so a lost hash is a lost identity link.
CERT_BLOCK = {
    "genome_version": 1,
    "genome_hash": None,  # filled in setUp
    "manifest_hash": None,
    "renderer_bindings": {"flux": "c" * 64},
}


class RoundTripFormatsTests(unittest.TestCase):
    def setUp(self):
        self.genome = build_genome(RAW)
        self.cert = dict(CERT_BLOCK)
        self.cert["genome_hash"] = self.genome.genome_hash
        self.cert["manifest_hash"] = self.genome.manifest_hash

    def test_generated_document_is_stamped_and_self_consistent(self):
        doc = self.genome.to_dict()
        self.assertEqual(doc["manifest_hash"], compute_manifest_hash(doc))
        self.assertEqual(doc["lineage"], RAW["lineage"])

    def test_every_implemented_format_round_trips_losslessly(self):
        self.assertEqual(IMPLEMENTED_NAMES, ("sid-genome-json/1",))
        for fmt in IMPLEMENTED_NAMES:
            with self.subTest(fmt=fmt):
                text = export_genome(self.genome, fmt=fmt)
                back = import_genome(text, fmt=fmt)
                self.assertEqual(back.to_dict(), self.genome.to_dict())
                # byte-identical re-export: the format is deterministic
                self.assertEqual(export_genome(back, fmt=fmt), text)

    def test_identity_hashes_survive_every_round_trip(self):
        for fmt in IMPLEMENTED_NAMES:
            with self.subTest(fmt=fmt):
                back = import_genome(export_genome(self.genome, fmt=fmt), fmt=fmt)
                self.assertEqual(back.manifest_hash, self.cert["manifest_hash"])
                self.assertEqual(back.genome_hash, self.cert["genome_hash"])
                # the certificate block still binds the re-imported genome
                self.assertEqual(back.genome_hash, self.cert["genome_hash"])
                self.assertEqual(
                    compute_manifest_hash(back.to_dict()), self.cert["manifest_hash"]
                )

    def test_lineage_and_provenance_survive(self):
        back = import_genome(export_genome(self.genome))
        self.assertEqual(back.section("lineage"), RAW["lineage"])
        self.assertEqual(back.section("provenance"), RAW["provenance"])
        self.assertEqual(
            back.section("lineage")["parent_sid"], "did:sid:roundtrip-parent"
        )

    def test_appearance_motion_voice_references_survive(self):
        back = import_genome(export_genome(self.genome))
        for section in ("face", "hair", "skin", "body", "clothing", "accessories",
                        "expressions", "motion", "voice", "geometry", "textures", "rig"):
            with self.subTest(section=section):
                self.assertEqual(back.section(section), RAW[section])

    def test_unimplemented_formats_fail_closed_with_a_clear_error(self):
        names = [fmt.name for fmt in DECLARED_NOT_IMPLEMENTED]
        self.assertEqual(
            names, ["char", "cof", "character-card-v3", "vrm", "soul-md"]
        )
        for fmt in names:
            with self.subTest(fmt=fmt):
                with self.assertRaises(GenomeError) as ctx:
                    export_genome(self.genome, fmt=fmt)
                message = str(ctx.exception)
                self.assertIn(fmt, message)
                self.assertIn("sid-genome-json/1", message)

    def test_import_of_an_unimplemented_format_fails_closed(self):
        text = export_genome(self.genome)
        for fmt in [f.name for f in DECLARED_NOT_IMPLEMENTED]:
            with self.subTest(fmt=fmt):
                with self.assertRaises(GenomeError):
                    import_genome(text, fmt=fmt)

    def test_unknown_format_is_named_in_the_error(self):
        with self.assertRaises(GenomeError) as ctx:
            export_genome(self.genome, fmt="obj-3d")
        self.assertIn("obj-3d", str(ctx.exception))

    def test_format_registry_is_code_derived(self):
        rows = [fmt.to_dict() for fmt in export_formats()]
        implemented = [r for r in rows if r["status"] == "implemented"]
        declared = [r for r in rows if r["status"] == "declared-not-implemented"]
        self.assertEqual([r["format"] for r in implemented], list(IMPLEMENTED_NAMES))
        self.assertEqual(len(declared), len(DECLARED_NOT_IMPLEMENTED))
        # Every registered format states its status and whether it is lossless.
        for row in rows:
            self.assertIn(row["status"], {"implemented", "declared-not-implemented"})
            self.assertIsInstance(row["lossless"], bool)
            self.assertTrue(row["note"])


if __name__ == "__main__":
    unittest.main()
