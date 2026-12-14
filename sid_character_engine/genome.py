"""Canonical character genome — the producer side of the settled v1 contract.

Ownership: this package (`sid-character-engine`) owns the canonical genome.
Renderer adapters consume it through the contract settled in
sid-render-adapters (`docs/genome-contract.md`, v1) and bind to it via two
hashes, both SHA-256 over canonical JSON (sorted keys, compact separators
``(",", ":")``, ``ensure_ascii=False``, UTF-8):

- ``manifest_hash`` — produced HERE: SHA-256 of the genome manifest with
  the ``manifest_hash`` field itself excluded (a hash cannot contain
  itself). :func:`compute_manifest_hash` is byte-for-byte the function
  defined in sid-render-adapters; the parity tests pin that.
- ``genome_hash`` — computed by anyone over the full stamped document,
  ``manifest_hash`` included. :func:`compute_genome_hash`.

Design rules (mirroring the consumption contract):

- ``schema_version`` is required and non-empty; producers emit
  ``sid-character-genome/1.0`` (:data:`SCHEMA_VERSION`).
- ``age`` is top-level; when present it must be an integer >= 20
  (``AGE_FLOOR``, handoff §11). Booleans are not integers here.
- ``face``/``hair``/``skin``/``body`` are the consumed prompt sections;
  the §11 categories in :data:`SECTIONS_11` are recognised passthrough.
- Unknown sections pass through untouched: a genome this producer does
  not model must still round-trip, so render adapters never break.
- Adapters compare ``manifest_hash``; they never recompute it. Stamping
  (setting a correct ``manifest_hash``) is this producer's job —
  see :func:`finalize_genome`.
- Export/import (handoff §25/§48): :func:`export_genome` emits the stamped
  genome as deterministic canonical JSON; :func:`import_genome` parses,
  validates and *verifies* the manifest hash (fail closed), preserving
  every section — asset references included — verbatim. Export/import
  here moves the genome document only: it mints nothing and publishes
  nothing (both stay gatekeeper-authorized, spec §51).
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any, Mapping

from .formats import DEFAULT_EXPORT_FORMAT, require_implemented

CONTRACT_VERSION = "sid-render-adapters/genome-contract/1.0"
SCHEMA_VERSION = "sid-character-genome/1.0"
AGE_FLOOR = 20

# The minimal subset adapters may rely on. Everything else is passthrough.
CONSUMED_KEYS = ("schema_version", "age", "manifest_hash")

# Consumed prompt sections (must be objects when present).
CONSUMED_SECTIONS = ("face", "hair", "skin", "body")

# §11 categories, accepted as passthrough sections (not interpreted here).
SECTIONS_11 = (
    "canonical_parameters",
    "geometry",
    "textures",
    "rig",
    "expressions",
    "voice",
    "rendering_adapters",
    "verification_thresholds",
)

_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def canonical_json_bytes(document: Mapping[str, Any]) -> bytes:
    """The v1 canonical form: sorted keys, compact separators, raw UTF-8.

    Byte-identical to sid-render-adapters' ``canonical_json_bytes``.
    """
    return json.dumps(
        document, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def compute_manifest_hash(document: Mapping[str, Any]) -> str:
    """The v1 ``manifest_hash``: SHA-256 over the canonical genome manifest
    with the ``manifest_hash`` field itself excluded.

    Byte-identical to sid-render-adapters' ``compute_manifest_hash``.
    """
    body = {k: v for k, v in document.items() if k != "manifest_hash"}
    return hashlib.sha256(canonical_json_bytes(body)).hexdigest()


def compute_genome_hash(document: Mapping[str, Any]) -> str:
    """SHA-256 of the canonical JSON of the full document (hash included)."""
    return hashlib.sha256(canonical_json_bytes(document)).hexdigest()


class GenomeError(ValueError):
    """The genome document is structurally invalid."""


def validate_genome(data: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a genome document; return a plain-dict copy.

    Same structural rules the render adapters enforce on load, plus the
    producer-side rules: consumed prompt sections must be objects, and a
    present ``manifest_hash`` must be 64 lowercase hex.
    """
    if not isinstance(data, Mapping):
        raise GenomeError("genome document must be a JSON object")
    if not data.get("schema_version"):
        raise GenomeError("genome document requires a non-empty 'schema_version'")
    if not isinstance(data["schema_version"], str):
        raise GenomeError("'schema_version' must be a string")

    age = data.get("age")
    if age is not None:
        if isinstance(age, bool) or not isinstance(age, int):
            raise GenomeError("'age' must be an integer")
        if age < AGE_FLOOR:
            raise GenomeError(
                f"age floor is {AGE_FLOOR}: refusing genome with age={age}"
            )

    for section in CONSUMED_SECTIONS:
        value = data.get(section)
        if value is not None and not isinstance(value, Mapping):
            raise GenomeError(f"'{section}' must be an object when present")

    manifest_hash = data.get("manifest_hash")
    if manifest_hash is not None:
        if not isinstance(manifest_hash, str):
            raise GenomeError("'manifest_hash' must be a string when present")
        if not _HEX64.match(manifest_hash):
            raise GenomeError("'manifest_hash' must be 64 lowercase hex when present")

    return dict(data)


def finalize_genome(data: Mapping[str, Any]) -> dict[str, Any]:
    """Validate ``data`` and stamp it with a correct ``manifest_hash``.

    Returns a new dict; any existing ``manifest_hash`` is replaced with
    ``compute_manifest_hash(data)``.
    """
    genome = validate_genome(data)
    genome["manifest_hash"] = compute_manifest_hash(genome)
    return genome


def verify_manifest_hash(data: Mapping[str, Any]) -> bool:
    """True iff ``data`` carries a ``manifest_hash`` matching its body."""
    stamped = data.get("manifest_hash")
    return isinstance(stamped, str) and stamped == compute_manifest_hash(data)


@dataclass(frozen=True)
class CanonicalGenome:
    """A validated, renderer-independent genome document (producer view)."""

    raw: Mapping[str, Any]

    @property
    def schema_version(self) -> str:
        return str(self.raw["schema_version"])

    @property
    def age(self) -> int | None:
        age = self.raw.get("age")
        return int(age) if age is not None else None

    @property
    def manifest_hash(self) -> str | None:
        value = self.raw.get("manifest_hash")
        return str(value) if value is not None else None

    @property
    def genome_hash(self) -> str:
        """SHA-256 of the canonical full document (see module docstring)."""
        return compute_genome_hash(self.raw)

    def section(self, name: str, default: Any = None) -> Any:
        """Read a §11 or genome section; absent sections return ``default``."""
        return self.raw.get(name, default)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)


def load_genome(data: Mapping[str, Any]) -> CanonicalGenome:
    """Validate a genome document and return the canonical view."""
    return CanonicalGenome(raw=validate_genome(data))


def export_genome(
    genome: CanonicalGenome | Mapping[str, Any],
    fmt: str = DEFAULT_EXPORT_FORMAT,
) -> str:
    """Serialize a stamped genome to deterministic canonical JSON text.

    Accepts a :class:`CanonicalGenome` or a raw mapping (validated and
    stamped first). The output is byte-identical for equal documents
    regardless of input key order — export is a pure function of content.

    ``fmt`` must be an implemented format (see :mod:`formats`); a format
    declared but not implemented raises :class:`GenomeError` naming the
    implemented ones, so no half-document is ever produced.
    """
    require_implemented(fmt)
    doc = genome.to_dict() if isinstance(genome, CanonicalGenome) else finalize_genome(genome)
    return canonical_json_bytes(doc).decode("utf-8")


def import_genome(text: str, fmt: str = DEFAULT_EXPORT_FORMAT) -> CanonicalGenome:
    """Parse an exported genome, validate it, and verify its integrity.

    Fail closed: non-JSON, structurally invalid, unstamped, or
    hash-mismatched documents raise :class:`GenomeError`. All sections —
    including asset references (reference-sheet hashes, renderer
    bindings, unknown passthrough sections) — are preserved verbatim,
    so a verified import re-exports to the identical document.
    """
    require_implemented(fmt)
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError) as exc:
        raise GenomeError(f"exported genome is not valid JSON: {exc}") from exc
    genome = load_genome(data)
    if genome.manifest_hash is None:
        raise GenomeError("imported genome carries no manifest_hash; refusing unstamped document")
    if not verify_manifest_hash(genome.raw):
        raise GenomeError("manifest_hash does not match the genome manifest; refusing tampered import")
    return genome


def build_genome(data: Mapping[str, Any]) -> CanonicalGenome:
    """Validate, stamp ``manifest_hash``, and return the canonical view."""
    return load_genome(finalize_genome(data))
