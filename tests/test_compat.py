"""Compatibility validation across SID core, genome and render adapters (§4).

Every accepted combination is checked explicitly; every rejected one names
the component, the value received and the supported versions. Nothing is
accepted on a guess.
"""

import pathlib
import re
import unittest

from sid_character_engine import SCHEMA_VERSION
from sid_character_engine.compat import (
    LATEST_CONTRACT_VERSION,
    LATEST_CORE_FORMAT,
    LATEST_GENOME_SCHEMA,
    SUPPORTED_CORE_FORMATS,
    UnsupportedVersionError,
    check_compatibility,
    check_genome_schema,
    supported_versions,
)


class CompatibilityTests(unittest.TestCase):
    def test_the_current_combination_is_accepted(self):
        report = check_compatibility()
        self.assertEqual(report.sid_format, LATEST_CORE_FORMAT)
        self.assertEqual(report.genome_schema, SCHEMA_VERSION)
        self.assertEqual(report.contract_version, LATEST_CONTRACT_VERSION)
        payload = report.to_dict()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["genome_schema"], "sid-character-genome/1.0")

    def test_both_sid_core_formats_are_accepted(self):
        for fmt in SUPPORTED_CORE_FORMATS:
            with self.subTest(fmt=fmt):
                self.assertEqual(check_compatibility(sid_format=fmt).sid_format, fmt)

    def test_unknown_sid_core_format_is_refused_clearly(self):
        with self.assertRaises(UnsupportedVersionError) as ctx:
            check_compatibility(sid_format="sid/0.3")
        message = str(ctx.exception)
        self.assertIn("SID core", message)
        self.assertIn("sid/0.3", message)
        self.assertIn("sid/0.2", message)
        self.assertEqual(ctx.exception.component, "SID core")

    def test_next_major_genome_schema_is_refused_clearly(self):
        with self.assertRaises(UnsupportedVersionError) as ctx:
            check_compatibility(genome_schema="sid-character-genome/2.0")
        message = str(ctx.exception)
        self.assertIn("genome schema", message)
        self.assertIn("sid-character-genome/2.0", message)
        self.assertIn("sid-character-genome/1.x", message)

    def test_broken_genome_schema_string_is_refused(self):
        for value in ("", "character-genome/1.0", "sid-character-genome", None):
            with self.subTest(value=value):
                with self.assertRaises(UnsupportedVersionError):
                    check_compatibility(genome_schema=value)  # type: ignore[arg-type]

    def test_minor_genome_bump_is_accepted(self):
        report = check_compatibility(genome_schema="sid-character-genome/1.4")
        self.assertEqual(report.genome_schema, "sid-character-genome/1.4")

    def test_adapter_contract_mismatch_is_refused_with_the_adapter_named(self):
        with self.assertRaises(UnsupportedVersionError) as ctx:
            check_compatibility(
                adapter="flux",
                adapter_contract_version="sid-render-adapters/genome-contract/0.9",
            )
        message = str(ctx.exception)
        self.assertIn("adapter 'flux'", message)
        self.assertIn("0.9", message)
        self.assertIn("genome-contract/1.x", message)

    def test_adapter_contract_match_is_accepted(self):
        report = check_compatibility(
            adapter="flux", adapter_contract_version=LATEST_CONTRACT_VERSION
        )
        self.assertEqual(report.adapter, "flux")
        self.assertEqual(report.adapter_contract_version, LATEST_CONTRACT_VERSION)

    def test_genome_document_schema_is_cross_checked(self):
        report = check_compatibility(
            genome_document={"schema_version": SCHEMA_VERSION}
        )
        self.assertEqual(report.notes, ())

        with self.assertRaises(UnsupportedVersionError):
            check_compatibility(
                genome_document={"schema_version": "sid-character-genome/2.0"}
            )

    def test_supported_versions_is_what_the_engine_says(self):
        info = supported_versions()
        self.assertEqual(info["latest_sid_format"], "sid/0.2")
        self.assertEqual(info["latest_genome_schema"], SCHEMA_VERSION)
        self.assertEqual(info["sid_formats"], ["sid/0.1", "sid/0.2"])
        self.assertTrue(info["genome_schemas"].endswith("/1.x"))

    def test_pins_match_the_real_render_adapter_contract(self):
        """The contract version pinned here must be the adapters' own."""
        package = (
            pathlib.Path(__file__).resolve().parents[2]
            / "sid-render-adapters"
            / "sid_render_adapters"
        )
        if not package.exists():
            self.skipTest("sid-render-adapters checkout not present")
        # The constant is defined in genome.py of the adapters' package.
        candidates = [package / "genome.py", package / "__init__.py"]
        found = None
        for path in candidates:
            match = re.search(
                r'^CONTRACT_VERSION = "([^"]+)"', path.read_text(encoding="utf-8"), re.M
            )
            if match:
                found = match.group(1)
                break
        self.assertIsNotNone(found, "render adapters define no CONTRACT_VERSION")
        self.assertEqual(found, LATEST_CONTRACT_VERSION)

    def test_error_messages_always_state_what_is_supported(self):
        for kwargs in (
            {"sid_format": "sid/9.0"},
            {"genome_schema": "sid-character-genome/3.0"},
            {"contract_version": "sid-render-adapters/genome-contract/2.0"},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(UnsupportedVersionError) as ctx:
                    check_compatibility(**kwargs)
                self.assertIn("unsupported", str(ctx.exception))
                self.assertIn("supported", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
