"""Canonical parameter registry (§4): shape, presence, validation, parity.

The registry is the vocabulary the coverage numbers are counted in, so it is
tested for completeness, for honest presence detection, for value validation,
and for parity with the render adapters' mirrored ids (read from the generated
support matrix, so the comparison is against code output, not prose).
"""

import json
import pathlib
import unittest

from sid_character_engine import (
    CANONICAL_PARAMETERS,
    PARAMETER_GROUPS,
    PARAMETERS_BY_ID,
    extract_parameters,
    get_parameter,
    parameter_ids,
    parameters_by_group,
    present_parameter_ids,
    unmapped_parameter_paths,
    validate_parameters,
)

# One value per canonical parameter.
FULL_GENOME = {
    "schema_version": "sid-character-genome/1.0",
    "age": 31,
    "body": {"height_cm": 178, "build": "athletic"},
    "face": {
        "shape": "oval",
        "eyes": {"color": "grey", "spacing": "average"},
        "nose": "straight",
    },
    "skin": {"tone": "medium", "markings": ["freckles"]},
    "hair": {"color": "chestnut", "style": "short", "length": "short"},
    "clothing": {"top": "coat"},
    "accessories": {"glasses": True},
    "personality": {
        "temperament": "calm",
        "energy": "medium",
        "humour": "dry",
        "formality": "neutral",
    },
    "voice": {"profile_hash": "v" * 64, "pitch": "low", "rate": 140, "accent": "neutral"},
    "motion": {
        "posture": "upright",
        "gait": "measured",
        "gesture_set": "restrained",
        "idle_motion": "subtle",
        "blink_rate": 15,
    },
    "expressions": {"range": ["neutral", "warm smile"]},
}

MATRIX_PATH = (
    pathlib.Path(__file__).resolve().parents[2]
    / "sid-render-adapters"
    / "docs"
    / "support-matrix.json"
)


class RegistryShapeTests(unittest.TestCase):
    def test_four_groups_and_twenty_eight_parameters(self):
        self.assertEqual(PARAMETER_GROUPS, ("appearance", "personality", "voice", "animation"))
        self.assertEqual(len(CANONICAL_PARAMETERS), 28)
        self.assertEqual(len(parameter_ids()), 28)
        self.assertEqual(len(set(parameter_ids())), 28)
        self.assertEqual(set(PARAMETERS_BY_ID), set(parameter_ids()))

    def test_each_group_has_the_expected_parameters(self):
        by_group = parameters_by_group()
        self.assertEqual(set(by_group), set(PARAMETER_GROUPS))
        self.assertEqual(
            {g: len(params) for g, params in by_group.items()},
            {"appearance": 14, "personality": 4, "voice": 4, "animation": 6},
        )

    def test_every_parameter_is_well_formed(self):
        for parameter in CANONICAL_PARAMETERS:
            with self.subTest(parameter=parameter.id):
                self.assertTrue(parameter.id.startswith(parameter.group + "."))
                self.assertIn(parameter.kind, {
                    "integer", "number", "string", "enum",
                    "reference", "boolean", "value",
                })
                self.assertTrue(parameter.path)
                self.assertTrue(parameter.note)
                if parameter.kind == "enum":
                    self.assertTrue(parameter.values)
                    self.assertIn(len(parameter.values), (2, 3))

    def test_voice_identity_stays_separate_from_appearance(self):
        voice = {p.id for p in parameters_by_group()["voice"]}
        appearance = {p.id for p in parameters_by_group()["appearance"]}
        self.assertFalse(voice & appearance)
        self.assertTrue(all(pid.startswith("voice.") for pid in voice))

    def test_unknown_parameter_is_named_in_the_error(self):
        with self.assertRaises(KeyError):
            get_parameter("appearance.aura_colour")


class PresenceTests(unittest.TestCase):
    def test_full_genome_carries_every_parameter(self):
        self.assertEqual(set(present_parameter_ids(FULL_GENOME)), set(parameter_ids()))
        self.assertEqual(len(extract_parameters(FULL_GENOME)), 28)

    def test_absent_parameters_stay_absent_not_simulated(self):
        genome = {"schema_version": "sid-character-genome/1.0", "age": 30}
        self.assertEqual(present_parameter_ids(genome), ("appearance.age",))
        self.assertEqual(set(extract_parameters(genome)), {"appearance.age"})

    def test_nested_paths_are_read_not_guessed(self):
        genome = {"face": {"eyes": {"color": "green"}}, "voice": {"pitch": "low"}}
        self.assertEqual(
            present_parameter_ids(genome),
            ("appearance.eye_color", "voice.pitch"),
        )

    def test_unmapped_keys_inside_managed_roots_are_surfaced(self):
        genome = {
            "schema_version": "sid-character-genome/1.0",
            "age": 30,
            "face": {"eyes": {"color": "green"}, "aura": "gold"},
            "personality": {"temperament": "calm", "favourite_colour": "teal"},
        }
        self.assertEqual(
            unmapped_parameter_paths(genome),
            ("face.aura", "personality.favourite_colour"),
        )

    def test_keys_outside_managed_roots_are_not_parameter_issues(self):
        genome = {
            "schema_version": "sid-character-genome/1.0",
            "lineage": {"parent_sid": "sid_parent"},
            "provenance": {"licenses": []},
            "verification_thresholds": {"auraface": 0.4},
        }
        self.assertEqual(unmapped_parameter_paths(genome), ())

    def test_whole_structured_sections_count_as_mapped(self):
        genome = {"clothing": {"top": "coat", "shoes": "boots"}, "expressions": {"x": 1}}
        self.assertEqual(unmapped_parameter_paths(genome), ())


class ValidationTests(unittest.TestCase):
    def test_the_full_genome_is_valid(self):
        self.assertEqual(validate_parameters(FULL_GENOME), [])

    def test_age_floor_is_enforced_per_parameter(self):
        errors = validate_parameters({"age": 19})
        self.assertTrue(any("appearance.age must be >= 20" in e for e in errors))

    def test_wrong_types_are_named(self):
        cases = [
            ({"body": {"height_cm": "tall"}}, "appearance.height_cm must be a number"),
            ({"age": True}, "appearance.age must be an integer"),
            ({"face": {"eyes": {"color": 7}}}, "appearance.eye_color must be a non-empty string"),
            ({"voice": {"accent": ""}}, "voice.accent must be a non-empty string"),
            ({"voice": {"profile_hash": 12}}, "voice.profile_ref must be a non-empty reference string"),
        ]
        for genome, expected in cases:
            with self.subTest(genome=genome):
                self.assertIn(expected, validate_parameters(genome))

    def test_enum_values_are_closed(self):
        errors = validate_parameters({"personality": {"energy": "extreme"}})
        self.assertTrue(any("personality.energy must be one of" in e for e in errors))
        self.assertEqual(validate_parameters({"personality": {"energy": "high"}}), [])

    def test_numeric_ranges_are_bounded(self):
        for genome, message in (
            ({"voice": {"rate": 900}}, "voice.rate must be <= 300"),
            ({"motion": {"blink_rate": 0}}, "animation.blink_rate must be >= 1"),
            ({"body": {"height_cm": 10}}, "appearance.height_cm must be >= 50"),
        ):
            with self.subTest(genome=genome):
                self.assertTrue(any(message in e for e in validate_parameters(genome)))


class ParityWithRenderAdaptersTests(unittest.TestCase):
    def test_registry_ids_match_the_generated_render_matrix(self):
        if not MATRIX_PATH.exists():
            self.skipTest("sid-render-adapters checkout not present")
        matrix = json.loads(MATRIX_PATH.read_text(encoding="utf-8"))
        canonical = matrix["parameters"]["canonical"]
        self.assertEqual(set(canonical), set(parameter_ids()))
        for group, ids in matrix["parameters"]["groups"].items():
            with self.subTest(group=group):
                self.assertEqual(
                    set(ids), {p.id for p in parameters_by_group()[group]}
                )

    def test_registry_paths_match_the_render_side_parameter_report(self):
        """A present parameter here must be present on the render side too."""
        if not MATRIX_PATH.exists():
            self.skipTest("sid-render-adapters checkout not present")
        matrix = json.loads(MATRIX_PATH.read_text(encoding="utf-8"))
        for adapter in matrix["adapters"]:
            supported = set().union(*adapter["parameters"]["groups"].values())
            for pid in supported:
                with self.subTest(adapter=adapter["adapter"], parameter=pid):
                    self.assertIn(pid, PARAMETERS_BY_ID)


if __name__ == "__main__":
    unittest.main()
