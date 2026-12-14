"""Voice DNA bindings: references with provenance, and fail-closed binding (§8).

A declared voice profile must resolve to registered references that carry a
content address and provenance. When it does not, binding fails closed: no
substitute voice, no default profile, no synthetic filler.
"""

import copy
import unittest

from sid_character_engine.genome import compute_manifest_hash
from sid_character_engine.voice_dna import (
    VOICE_DNA_SCHEMA,
    MissingVoiceReference,
    VoiceDNA,
    VoiceDNAError,
    VoiceProvenance,
    VoiceProvenanceError,
    VoiceReference,
    VoiceReferenceRegistry,
    bind_voice_dna,
    declared_voice_profile,
)

PROFILE = "vp_" + "a" * 32
OTHER_PROFILE = "vp_" + "b" * 32
DIGEST = "sha256:" + "c" * 64


def provenance(source="recorded", consent="consent_001", **overrides):
    fields = {
        "source": source,
        "license": "licence-A",
        "created_at": "2025-01-05T10:00:00Z",
        "consent_id": consent,
    }
    fields.update(overrides)
    return VoiceProvenance(**fields)


def reference(profile=PROFILE, reference_id=DIGEST, **overrides):
    fields = {
        "profile_ref": profile,
        "reference_id": reference_id,
        "asset_ref": "asset:voice/take-01.wav",
        "duration_ms": 4200,
        "sample_rate_hz": 48000,
        "provenance": provenance(),
    }
    fields.update(overrides)
    return VoiceReference(**fields)


def genome_with_voice(profile=PROFILE):
    document = {
        "schema_version": "sid-character-genome/1.0",
        "age": 34,
        "voice": {"profile_hash": profile, "pitch": "low", "rate": 138},
    }
    document["manifest_hash"] = compute_manifest_hash(document)
    return document


class ProvenanceTests(unittest.TestCase):
    def test_a_complete_provenance_is_accepted(self):
        provenance().validate()

    def test_a_missing_licence_is_refused(self):
        with self.assertRaises(VoiceProvenanceError):
            provenance(license="").validate()

    def test_a_recording_without_consent_is_refused(self):
        with self.assertRaises(VoiceProvenanceError) as ctx:
            provenance(consent=None).validate()
        self.assertIn("consent_id is required", str(ctx.exception))

    def test_a_licensed_library_reference_needs_no_consent(self):
        provenance(source="licensed_library", consent=None).validate()

    def test_an_unknown_source_is_refused(self):
        with self.assertRaises(VoiceProvenanceError):
            provenance(source="borrowed_from_a_friend").validate()

    def test_provenance_round_trips_without_optional_none(self):
        self.assertNotIn("consent_id", provenance(source="licensed_library", consent=None).to_dict())
        self.assertEqual(provenance().to_dict()["consent_id"], "consent_001")


class ReferenceTests(unittest.TestCase):
    def test_a_complete_reference_is_accepted(self):
        reference().validate()

    def test_a_reference_must_be_a_content_address(self):
        with self.assertRaises(VoiceDNAError):
            reference(reference_id="voice/take-01.wav").validate()

    def test_a_reference_must_not_inline_audio(self):
        with self.assertRaises(VoiceDNAError):
            reference(asset_ref="").validate()

    def test_a_reference_needs_a_plausible_duration_and_rate(self):
        with self.assertRaises(VoiceDNAError):
            reference(duration_ms=0).validate()
        with self.assertRaises(VoiceDNAError):
            reference(sample_rate_hz=100).validate()

    def test_render_input_carries_provenance_and_no_audio(self):
        descriptor = reference().as_render_input()
        self.assertEqual(descriptor["kind"], "voice_reference")
        self.assertEqual(descriptor["content_address"], DIGEST)
        self.assertEqual(descriptor["provenance"]["consent_id"], "consent_001")
        self.assertNotIn("audio", descriptor)
        self.assertNotIn("bytes", descriptor)


class BindingTests(unittest.TestCase):
    def setUp(self):
        self.registry = VoiceReferenceRegistry()
        self.registry.register(reference())
        self.genome = genome_with_voice()

    def test_binding_resolves_the_declared_profile(self):
        binding = bind_voice_dna(self.genome, self.registry)
        self.assertIsInstance(binding, VoiceDNA)
        self.assertEqual(binding.profile_ref, PROFILE)
        self.assertEqual(binding.reference_ids(), (DIGEST,))
        self.assertEqual(
            binding.render_inputs()[0]["provenance"]["source"], "recorded"
        )

    def test_binding_does_not_disturb_the_genome_hashes(self):
        before = compute_manifest_hash(self.genome)
        bind_voice_dna(self.genome, self.registry)
        self.assertEqual(compute_manifest_hash(self.genome), before)
        self.assertEqual(self.genome["manifest_hash"], before)

    def test_content_hash_is_stable_and_order_independent(self):
        second = reference(reference_id="sha256:" + "d" * 64, asset_ref="asset:voice/take-02.wav")
        self.registry.register(second)
        forward = bind_voice_dna(self.genome, self.registry)
        reverse = VoiceDNA(profile_ref=PROFILE, references=tuple(reversed(forward.references)))
        self.assertEqual(forward.content_hash, reverse.content_hash)
        self.assertEqual(len(forward.content_hash), 64)

    def test_binding_is_idempotent_for_the_same_reference(self):
        self.registry.register(reference())
        binding = bind_voice_dna(self.genome, self.registry)
        self.assertEqual(len(binding.references), 1)

    def test_a_conflicting_payload_for_one_id_is_refused(self):
        with self.assertRaises(VoiceDNAError):
            self.registry.register(reference(asset_ref="asset:voice/other.wav"))

    def test_a_genome_without_a_voice_section_binds_nothing(self):
        genome = {"schema_version": "sid-character-genome/1.0", "age": 30}
        self.assertIsNone(bind_voice_dna(genome, self.registry))
        self.assertIsNone(declared_voice_profile(genome))

    def test_an_empty_voice_dna_is_refused(self):
        with self.assertRaises(MissingVoiceReference):
            VoiceDNA(profile_ref=PROFILE, references=())


class FailClosedTests(unittest.TestCase):
    def test_a_declared_profile_with_no_reference_fails_closed(self):
        registry = VoiceReferenceRegistry()
        with self.assertRaises(MissingVoiceReference) as ctx:
            bind_voice_dna(genome_with_voice(), registry)
        message = str(ctx.exception)
        self.assertIn(PROFILE, message)
        self.assertIn("Refusing to substitute another voice", message)
        self.assertEqual(ctx.exception.profile_ref, PROFILE)

    def test_a_registered_reference_for_another_profile_is_not_borrowed(self):
        registry = VoiceReferenceRegistry()
        registry.register(reference(profile=OTHER_PROFILE))
        with self.assertRaises(MissingVoiceReference) as ctx:
            bind_voice_dna(genome_with_voice(), registry)
        # the other profile is visible, but is never used as a substitute
        self.assertIn(OTHER_PROFILE, str(ctx.exception))
        self.assertEqual(registry.resolve(OTHER_PROFILE)[0].profile_ref, OTHER_PROFILE)

    def test_a_reference_with_broken_provenance_never_binds(self):
        registry = VoiceReferenceRegistry()
        bad = reference()
        object.__setattr__(bad.provenance, "consent_id", None)
        with self.assertRaises(VoiceProvenanceError):
            registry.register(bad)
        self.assertEqual(registry.profiles(), ())

    def test_a_reference_registered_for_another_profile_cannot_join_a_binding(self):
        with self.assertRaises(VoiceDNAError):
            VoiceDNA(profile_ref=PROFILE, references=(reference(profile=OTHER_PROFILE),))

    def test_a_malformed_profile_reference_is_refused(self):
        genome = {"schema_version": "sid-character-genome/1.0", "age": 30, "voice": {"profile_hash": ""}}
        with self.assertRaises(VoiceDNAError):
            bind_voice_dna(genome, VoiceReferenceRegistry())

    def test_binding_never_mutates_the_genome(self):
        before = copy.deepcopy(genome_with_voice())
        registry = VoiceReferenceRegistry()
        registry.register(reference())
        bind_voice_dna(before, registry)
        self.assertEqual(before, genome_with_voice())

    def test_binding_payload_is_json_ready_and_names_the_schema(self):
        registry = VoiceReferenceRegistry()
        registry.register(reference())
        payload = bind_voice_dna(genome_with_voice(), registry).to_dict()
        self.assertEqual(payload["schema"], VOICE_DNA_SCHEMA)
        self.assertEqual(payload["references"][0]["reference_id"], DIGEST)
        self.assertNotIn("audio", str(payload))


if __name__ == "__main__":
    unittest.main()
