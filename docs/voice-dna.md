# Voice DNA: references with provenance, bound fail-closed

**Schema:** `sid-character-engine/voice-dna/1` (`VOICE_DNA_SCHEMA`).
**Module:** `sid_character_engine/voice_dna.py`.

A voice is identity. It is therefore bound the same way the face is: to the
character's profile, with explicit references and provenance, never to a
renderer's settings and never to a default voice.

## Objects

| Object | Carries |
|---|---|
| `VoiceProvenance` | `source` (`recorded` \| `licensed_library` \| `synthesized`), `license`, `created_at`, optional `consent_id` |
| `VoiceReference` | `profile_ref`, `reference_id` (`sha256:<hex>` content address), `asset_ref` (gateway reference), `duration_ms`, `sample_rate_hz`, provenance |
| `VoiceDNA` | one `profile_ref` plus its references, a stable `content_hash`, and `render_inputs()` |
| `VoiceReferenceRegistry` | registered references per profile: `register`, `resolve`, `bind` |

Audio bytes never appear in a genome, a SID, or a binding: a reference names an
asset in `sid-asset-gateway` and its content address.

## What is enforced

- **Provenance is mandatory.** No licence reference, no creation time → error.
  A `recorded` reference (a real person's voice) requires a `consent_id`; a
  missing consent record is an error, not a warning.
- **A reference must be a content address.** `voice/take-01.wav` is refused;
  `sha256:<hex>` is accepted.
- **References belong to one profile.** A reference registered for profile A
  cannot join a binding for profile B, and B never borrows A's references.
- **Binding is fail-closed.** A genome that declares `voice.profile_hash` with
  no registered reference raises `MissingVoiceReference`. The message names the
  profile and states that no other voice will be substituted. There is no
  default voice, no synthetic filler, and no fallback to a sibling character.
- **Absent stays absent.** A genome with no voice section binds to `None`.
- **Genome v1 hashes are untouched.** Binding does not write into the genome;
  `manifest_hash` stays exactly as produced.

## Use

```python
from sid_character_engine import (
    VoiceReference, VoiceProvenance, VoiceReferenceRegistry, bind_voice_dna,
)

registry = VoiceReferenceRegistry()
registry.register(VoiceReference(
    profile_ref=genome["voice"]["profile_hash"],
    reference_id="sha256:…",
    asset_ref="asset:voice/take-01.wav",
    duration_ms=4200,
    sample_rate_hz=48000,
    provenance=VoiceProvenance(
        source="recorded", license="licence-A",
        created_at="2025-01-05T10:00:00Z", consent_id="consent_001",
    ),
))

voice = bind_voice_dna(genome, registry)   # raises if the profile is unregistered
voice.render_inputs()                      # reference inputs for a voice lane
```

`render_inputs()` returns `{"kind": "voice_reference", "content_address",
"asset_ref", "duration_ms", "sample_rate_hz", "provenance": {...}}` — the same
shape as an image reference input, so a voice-capable renderer consumes it the
way it consumes reference images, with no secret and no audio inline.

## Relationship to the render lanes

Image lanes (`flux`, `zimage`) refuse `voice.*` parameters **by name** in their
parameter report, with the reason that voice is audio DNA bound as a reference,
not a pixel input. That refusal is deliberate: a still lane must never imply it
rendered a voice. A talking/video lane would declare those parameters supported
and consume `render_inputs()`.

## Proof

```sh
cd sid-character-engine
python3 -m unittest tests.test_voice_dna -v
```

Covers provenance completeness, content-address enforcement, idempotent
registration, conflicting payload refusal, order-independent content hash, and
the three fail-closed cases: unregistered profile, another profile's reference,
and malformed profile reference.
