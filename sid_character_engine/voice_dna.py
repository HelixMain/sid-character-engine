"""Voice DNA: audio references bound to a character profile, with provenance.

Why this module exists (master checklist §4/§8, wave-2 item 3): a voice is
identity, not a render setting. Before a voice can be used the character's
``voice.profile_hash`` must resolve to *registered audio references* that carry
their own provenance (source, licence, consent) and a content address. If it
does not resolve, binding **fails closed**: no reference is used, no default
voice is substituted, no synthetic voice is invented. A company that cannot show
a reference and its provenance gets no voice at all — which is the safe outcome.

Design rules:

- **References, not audio bytes.** A reference names an asset (``asset_ref``)
  and its content address (``sha256:...``); audio itself lives in the asset
  gateway, never in a genome, a SID, or this module.
- **Provenance is mandatory.** Source, licence and creation time are required.
  A recording of a real person's voice requires a consent id; the absence of a
  consent record is an error, never a warning.
- **Bindings are outside the genome.** Binding does not add a field to the
  genome document, so genome v1 hashes are untouched. The binding's own
  ``content_hash`` is computed here and is stable for the same references.
- **Absent stays absent.** A genome with no voice section yields ``None`` from
  :func:`bind_voice_dna` — no voice was declared, so none is manufactured.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

VOICE_DNA_SCHEMA = "sid-character-engine/voice-dna/1"

# Where a reference came from. "recorded" is a real person's voice and needs
# consent; "licensed_library" and "synthesized" are covered by their licence.
VOICE_SOURCES = ("recorded", "licensed_library", "synthesized")
CONSENT_SOURCES = ("recorded",)

CONTENT_ADDRESS_PREFIX = "sha256:"
MIN_SAMPLE_RATE_HZ = 8000
MAX_SAMPLE_RATE_HZ = 96000


class VoiceDNAError(ValueError):
    """A voice reference, its provenance, or a binding is invalid."""


class MissingVoiceReference(VoiceDNAError):
    """A declared voice profile has no registered reference — fail closed.

    Raised instead of falling back to any other voice. The message names the
    profile so the operator can register the missing reference.
    """

    def __init__(self, profile_ref: str, registered_for: Iterable[str] = ()):
        known = ", ".join(sorted(set(registered_for))) or "none"
        super().__init__(
            f"voice profile {profile_ref!r} has no registered reference. "
            "Refusing to substitute another voice: register the audio reference "
            f"with its provenance first. Profiles with references: {known}."
        )
        self.profile_ref = profile_ref


class VoiceProvenanceError(VoiceDNAError):
    """Provenance is incomplete: the reference may not be used."""


def _canonical_json_bytes(document: Mapping[str, Any]) -> bytes:
    return json.dumps(
        document, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


@dataclass(frozen=True)
class VoiceProvenance:
    """Where one audio reference came from, and on what terms it may be used."""

    source: str
    license: str
    created_at: str
    consent_id: str | None = None

    def validate(self) -> None:
        if self.source not in VOICE_SOURCES:
            raise VoiceProvenanceError(
                f"voice provenance source must be one of {list(VOICE_SOURCES)}; "
                f"got {self.source!r}"
            )
        if not self.license or not str(self.license).strip():
            raise VoiceProvenanceError(
                "voice provenance requires a non-empty licence reference"
            )
        if not self.created_at or not str(self.created_at).strip():
            raise VoiceProvenanceError(
                "voice provenance requires a non-empty created_at"
            )
        if self.source in CONSENT_SOURCES and not (
            self.consent_id and str(self.consent_id).strip()
        ):
            raise VoiceProvenanceError(
                f"voice provenance source {self.source!r} is a person's voice: "
                "a consent_id is required, not optional"
            )

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "source": self.source,
            "license": self.license,
            "created_at": self.created_at,
        }
        if self.consent_id is not None:
            out["consent_id"] = self.consent_id
        return out


@dataclass(frozen=True)
class VoiceReference:
    """One registered audio reference for a voice profile."""

    profile_ref: str
    reference_id: str  # content address of the audio: "sha256:<hex>"
    asset_ref: str  # gateway asset reference (never inline audio)
    duration_ms: int
    sample_rate_hz: int
    provenance: VoiceProvenance

    def validate(self) -> None:
        if not self.profile_ref or not str(self.profile_ref).strip():
            raise VoiceDNAError("voice reference requires a profile_ref")
        if not isinstance(self.reference_id, str) or not self.reference_id.startswith(
            CONTENT_ADDRESS_PREFIX
        ):
            raise VoiceDNAError(
                "voice reference_id must be a content address "
                f"('{CONTENT_ADDRESS_PREFIX}<hex>'); got {self.reference_id!r}"
            )
        digest = self.reference_id[len(CONTENT_ADDRESS_PREFIX) :]
        if len(digest) < 32 or any(c not in "0123456789abcdef" for c in digest):
            raise VoiceDNAError(
                f"voice reference_id has an invalid digest: {self.reference_id!r}"
            )
        if not self.asset_ref or not str(self.asset_ref).strip():
            raise VoiceDNAError(
                "voice reference requires an asset_ref (audio lives in the asset "
                "gateway; a reference never carries audio bytes)"
            )
        if not isinstance(self.duration_ms, int) or self.duration_ms <= 0:
            raise VoiceDNAError("voice reference duration_ms must be a positive integer")
        if not isinstance(self.sample_rate_hz, int) or not (
            MIN_SAMPLE_RATE_HZ <= self.sample_rate_hz <= MAX_SAMPLE_RATE_HZ
        ):
            raise VoiceDNAError(
                f"voice reference sample_rate_hz must be between "
                f"{MIN_SAMPLE_RATE_HZ} and {MAX_SAMPLE_RATE_HZ}"
            )
        if not isinstance(self.provenance, VoiceProvenance):
            raise VoiceDNAError("voice reference requires a VoiceProvenance record")
        self.provenance.validate()

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile_ref": self.profile_ref,
            "reference_id": self.reference_id,
            "asset_ref": self.asset_ref,
            "duration_ms": self.duration_ms,
            "sample_rate_hz": self.sample_rate_hz,
            "provenance": self.provenance.to_dict(),
        }

    def as_render_input(self) -> dict[str, Any]:
        """Reference-input descriptor for a voice-capable renderer.

        Shape mirrors an image reference input (kind, content address, asset
        reference, provenance) so an audio/video lane can consume it the same
        way it consumes reference images — with no secret and no audio inline.
        """
        return {
            "kind": "voice_reference",
            "content_address": self.reference_id,
            "asset_ref": self.asset_ref,
            "duration_ms": self.duration_ms,
            "sample_rate_hz": self.sample_rate_hz,
            "provenance": self.provenance.to_dict(),
        }


@dataclass(frozen=True)
class VoiceDNA:
    """The bound voice identity for one character profile."""

    profile_ref: str
    references: tuple[VoiceReference, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not self.profile_ref or not str(self.profile_ref).strip():
            raise VoiceDNAError("voice DNA requires a profile_ref")
        if not self.references:
            raise MissingVoiceReference(self.profile_ref)
        seen: dict[str, VoiceReference] = {}
        for reference in self.references:
            if not isinstance(reference, VoiceReference):
                raise VoiceDNAError("voice DNA references must be VoiceReference records")
            reference.validate()
            if reference.profile_ref != self.profile_ref:
                raise VoiceDNAError(
                    f"reference {reference.reference_id} belongs to profile "
                    f"{reference.profile_ref!r}, not {self.profile_ref!r}"
                )
            previous = seen.get(reference.reference_id)
            if previous is not None and previous != reference:
                raise VoiceDNAError(
                    f"conflicting payloads for reference {reference.reference_id}"
                )
            seen[reference.reference_id] = reference

    @property
    def content_hash(self) -> str:
        """Stable sha256 over the binding (sorted references, sorted keys)."""
        body = {
            "schema": VOICE_DNA_SCHEMA,
            "profile_ref": self.profile_ref,
            "references": [
                reference.to_dict()
                for reference in sorted(self.references, key=lambda r: r.reference_id)
            ],
        }
        return hashlib.sha256(_canonical_json_bytes(body)).hexdigest()

    def reference_ids(self) -> tuple[str, ...]:
        return tuple(sorted(r.reference_id for r in self.references))

    def render_inputs(self) -> tuple[dict[str, Any], ...]:
        """Reference inputs for a renderer, in stable content-address order."""
        return tuple(
            r.as_render_input()
            for r in sorted(self.references, key=lambda r: r.reference_id)
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": VOICE_DNA_SCHEMA,
            "profile_ref": self.profile_ref,
            "content_hash": self.content_hash,
            "references": [
                r.to_dict()
                for r in sorted(self.references, key=lambda r: r.reference_id)
            ],
        }


class VoiceReferenceRegistry:
    """Registered audio references, keyed by voice profile.

    Deliberately in-memory and explicit: a caller must register a reference
    before a profile can be bound. Nothing is seeded, defaulted or borrowed
    from another character.
    """

    def __init__(self) -> None:
        self._by_profile: dict[str, dict[str, VoiceReference]] = {}

    def register(self, reference: VoiceReference) -> VoiceReference:
        """Register one reference (idempotent for identical payloads)."""
        reference.validate()
        bucket = self._by_profile.setdefault(reference.profile_ref, {})
        previous = bucket.get(reference.reference_id)
        if previous is not None and previous != reference:
            raise VoiceDNAError(
                f"reference {reference.reference_id} is already registered for "
                f"profile {reference.profile_ref!r} with a different payload"
            )
        bucket[reference.reference_id] = reference
        return reference

    def register_many(self, references: Iterable[VoiceReference]) -> int:
        return sum(1 for reference in references if self.register(reference))

    def profiles(self) -> tuple[str, ...]:
        return tuple(sorted(self._by_profile))

    def references_for(self, profile_ref: str) -> tuple[VoiceReference, ...]:
        bucket = self._by_profile.get(profile_ref, {})
        return tuple(bucket[key] for key in sorted(bucket))

    def resolve(self, profile_ref: str) -> tuple[VoiceReference, ...]:
        """References for a profile; raises when none exist (no substitute)."""
        references = self.references_for(profile_ref)
        if not references:
            raise MissingVoiceReference(profile_ref, self.profiles())
        return references

    def bind(self, genome: Mapping[str, Any]) -> VoiceDNA | None:
        """Bind a genome's declared voice profile, or fail closed.

        Returns ``None`` when the genome declares no voice at all (absent stays
        absent). Raises :class:`MissingVoiceReference` when a profile is
        declared but not registered.
        """
        profile_ref = declared_voice_profile(genome)
        if profile_ref is None:
            return None
        return VoiceDNA(profile_ref=profile_ref, references=self.resolve(profile_ref))


def declared_voice_profile(genome: Mapping[str, Any]) -> str | None:
    """The ``voice.profile_hash`` a genome declares, or ``None``."""
    voice = genome.get("voice")
    if not isinstance(voice, Mapping):
        return None
    value = voice.get("profile_hash")
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise VoiceDNAError(
            "voice.profile_hash must be a non-empty reference string when present"
        )
    return value


def bind_voice_dna(
    genome: Mapping[str, Any], registry: VoiceReferenceRegistry
) -> VoiceDNA | None:
    """Module-level entry point mirroring :meth:`VoiceReferenceRegistry.bind`."""
    return registry.bind(genome)
