"""Version compatibility between SID core, the genome and the render adapters.

Three artifacts carry independent version strings, and a mismatch between
them is the quiet kind of bug that shows up as a wrong render months later:

===============  ===========================================================
Artifact         Version string
===============  ===========================================================
SID core         ``sid/0.1``, ``sid/0.2`` (certificate format)
Genome           ``sid-character-genome/1.0`` (``SCHEMA_VERSION``)
Render contract  ``sid-render-adapters/genome-contract/1.0``
===============  ===========================================================

:func:`check_compatibility` validates a combination explicitly and raises
:class:`UnsupportedVersionError` naming the offending component, the value it
received, and the versions that *are* supported. No silent acceptance.

Policy (deliberately conservative):

- SID core formats are an exact allow-list; a new ``sid/0.x`` needs an
  update here before anything claims to read it.
- Genome schema and render contract accept the current **major** and any
  later minor (minor bumps are additive by contract); a new major is
  refused until this engine is taught the new shape.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping

from .genome import SCHEMA_VERSION

# --- pinned, code-side expectations ---------------------------------

SUPPORTED_CORE_FORMATS = ("sid/0.1", "sid/0.2")
LATEST_CORE_FORMAT = "sid/0.2"

GENOME_SCHEMA_FAMILY = "sid-character-genome"
SUPPORTED_GENOME_MAJOR = 1
LATEST_GENOME_SCHEMA = SCHEMA_VERSION

RENDER_CONTRACT_FAMILY = "sid-render-adapters/genome-contract"
SUPPORTED_CONTRACT_MAJOR = 1
LATEST_CONTRACT_VERSION = f"{RENDER_CONTRACT_FAMILY}/1.0"

_VERSION_RE = re.compile(r"^(?P<family>[a-z0-9][a-z0-9-]*(?:/[a-z0-9][a-z0-9.-]*)*)/(?P<major>\d+)\.(?P<minor>\d+)$")


class UnsupportedVersionError(ValueError):
    """A version in the combination is not supported by this engine."""

    def __init__(self, component: str, received: Any, supported: str):
        super().__init__(
            f"unsupported {component} version {received!r}: {supported}. "
            "Refusing to interpret it rather than guessing."
        )
        self.component = component
        self.received = received
        self.supported = supported


@dataclass(frozen=True)
class CompatibilityReport:
    """A checked, accepted combination of versions."""

    sid_format: str
    genome_schema: str
    contract_version: str
    adapter: str | None = None
    adapter_contract_version: str | None = None
    notes: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": True,
            "sid_format": self.sid_format,
            "genome_schema": self.genome_schema,
            "contract_version": self.contract_version,
            "adapter": self.adapter,
            "adapter_contract_version": self.adapter_contract_version,
            "notes": list(self.notes),
        }


def supported_versions() -> dict[str, Any]:
    """What this engine speaks — for OpenBot callers and status endpoints."""
    return {
        "sid_formats": list(SUPPORTED_CORE_FORMATS),
        "latest_sid_format": LATEST_CORE_FORMAT,
        "genome_schemas": f"{GENOME_SCHEMA_FAMILY}/{SUPPORTED_GENOME_MAJOR}.x",
        "latest_genome_schema": LATEST_GENOME_SCHEMA,
        "render_contracts": f"{RENDER_CONTRACT_FAMILY}/{SUPPORTED_CONTRACT_MAJOR}.x",
        "latest_render_contract": LATEST_CONTRACT_VERSION,
    }


def _split(version: Any) -> tuple[str, int, int] | None:
    if not isinstance(version, str):
        return None
    match = _VERSION_RE.match(version)
    if not match:
        return None
    return match.group("family"), int(match.group("major")), int(match.group("minor"))


def check_sid_format(sid_format: str) -> None:
    if sid_format not in SUPPORTED_CORE_FORMATS:
        raise UnsupportedVersionError(
            "SID core",
            sid_format,
            f"supported certificate formats are {list(SUPPORTED_CORE_FORMATS)}",
        )


def check_genome_schema(genome_schema: str) -> None:
    parsed = _split(genome_schema)
    expected = f"{GENOME_SCHEMA_FAMILY}/{SUPPORTED_GENOME_MAJOR}.x"
    if parsed is None:
        raise UnsupportedVersionError(
            "genome schema",
            genome_schema,
            f"expected '{GENOME_SCHEMA_FAMILY}/<major>.<minor>', supported: {expected}",
        )
    family, major, _minor = parsed
    if family != GENOME_SCHEMA_FAMILY or major != SUPPORTED_GENOME_MAJOR:
        raise UnsupportedVersionError(
            "genome schema",
            genome_schema,
            f"this engine produces and reads {expected} "
            f"(latest {LATEST_GENOME_SCHEMA})",
        )


def check_contract_version(contract_version: str, *, adapter: str | None = None) -> None:
    parsed = _split(contract_version)
    expected = f"{RENDER_CONTRACT_FAMILY}/{SUPPORTED_CONTRACT_MAJOR}.x"
    label = f"adapter {adapter!r} render contract" if adapter else "render contract"
    if parsed is None:
        raise UnsupportedVersionError(
            label, contract_version, f"expected '{RENDER_CONTRACT_FAMILY}/<major>.<minor>', supported: {expected}"
        )
    family, major, _minor = parsed
    if family != RENDER_CONTRACT_FAMILY or major != SUPPORTED_CONTRACT_MAJOR:
        raise UnsupportedVersionError(
            label,
            contract_version,
            f"supported: {expected} (latest {LATEST_CONTRACT_VERSION})",
        )


def check_compatibility(
    *,
    sid_format: str = LATEST_CORE_FORMAT,
    genome_schema: str = LATEST_GENOME_SCHEMA,
    contract_version: str = LATEST_CONTRACT_VERSION,
    adapter: str | None = None,
    adapter_contract_version: str | None = None,
    genome_document: Mapping[str, Any] | None = None,
) -> CompatibilityReport:
    """Validate one SID core + genome + adapter combination.

    Raises:
        UnsupportedVersionError: naming the component, the received value and
            the supported versions.
    """
    check_sid_format(sid_format)
    check_genome_schema(genome_schema)
    check_contract_version(contract_version)
    if adapter_contract_version is not None:
        check_contract_version(adapter_contract_version, adapter=adapter)

    notes: list[str] = []
    if genome_document is not None:
        document_schema = genome_document.get("schema_version")
        if document_schema != genome_schema:
            notes.append(
                f"genome document declares {document_schema!r}, checked against {genome_schema!r}"
            )
            check_genome_schema(str(document_schema))

    return CompatibilityReport(
        sid_format=sid_format,
        genome_schema=genome_schema,
        contract_version=contract_version,
        adapter=adapter,
        adapter_contract_version=adapter_contract_version,
        notes=tuple(notes),
    )
