"""Export/import format registry — and an honest boundary around it.

The master checklist (§4) asks for an export/import round trip in *every
format the code supports*. This module is the single place that says which
formats those are, so "supported" is a fact in code rather than a claim in
prose.

- ``IMPLEMENTED`` — round-trip implemented here, with the lossless test that
  pins it (``tests/test_export_import.py``).
- ``DECLARED_NOT_IMPLEMENTED`` — formats the SID standard names (``.char``,
  COF, Character Card V3, VRM/glTF, SOUL.md) but which this repo does not
  emit or parse. Their wire schemas are external and are *not* specified in
  the SID repos, so nothing here invents them. Requesting one raises a clear
  error naming what is available instead of returning a half-document.

Exporting never mints and never publishes (§51 stays with the gatekeeper).
"""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_EXPORT_FORMAT = "sid-genome-json/1"


@dataclass(frozen=True)
class ExportFormat:
    name: str
    status: str  # "implemented" | "declared-not-implemented"
    direction: str  # "import/export" | "export"
    lossless: bool
    note: str

    def to_dict(self) -> dict[str, object]:
        return {
            "format": self.name,
            "status": self.status,
            "direction": self.direction,
            "lossless": self.lossless,
            "note": self.note,
        }


IMPLEMENTED: tuple[ExportFormat, ...] = (
    ExportFormat(
        name="sid-genome-json/1",
        status="implemented",
        direction="import/export",
        lossless=True,
        note="canonical JSON (sorted keys, compact separators, UTF-8) of the "
        "stamped genome; manifest_hash verified on import",
    ),
)

DECLARED_NOT_IMPLEMENTED: tuple[ExportFormat, ...] = (
    ExportFormat(
        name="char",
        status="declared-not-implemented",
        direction="export",
        lossless=False,
        note="external .char container schema is not specified in the SID repos; "
        "not invented here",
    ),
    ExportFormat(
        name="cof",
        status="declared-not-implemented",
        direction="export",
        lossless=False,
        note="COF character package schema is external and unspecified in the SID repos",
    ),
    ExportFormat(
        name="character-card-v3",
        status="declared-not-implemented",
        direction="import/export",
        lossless=False,
        note="Character Card V3 discards DNA fields (motion, voice, geometry); "
        "no schema present in the SID repos",
    ),
    ExportFormat(
        name="vrm",
        status="declared-not-implemented",
        direction="export",
        lossless=False,
        note="VRM/glTF is an interchange format for 3D bodies, never the DNA "
        "definition; no exporter in code",
    ),
    ExportFormat(
        name="soul-md",
        status="declared-not-implemented",
        direction="export",
        lossless=False,
        note="SOUL.md prose export has no template or parser in the SID repos",
    ),
)

IMPLEMENTED_NAMES = tuple(f.name for f in IMPLEMENTED)


def export_formats() -> tuple[ExportFormat, ...]:
    """Every format this repo knows about, implemented first."""
    return IMPLEMENTED + DECLARED_NOT_IMPLEMENTED


def formats_for(format_name: str) -> ExportFormat:
    # Lazy import: genome.py imports this module, so a top-level import of
    # GenomeError here would be circular.
    from .genome import GenomeError

    for fmt in IMPLEMENTED + DECLARED_NOT_IMPLEMENTED:
        if fmt.name == format_name:
            return fmt
    raise GenomeError(
        f"unknown export format {format_name!r}; implemented: "
        f"{list(IMPLEMENTED_NAMES)}; declared but not implemented: "
        f"{[f.name for f in DECLARED_NOT_IMPLEMENTED]}"
    )


def require_implemented(format_name: str) -> None:
    """Fail closed, with the supported list, for unimplemented formats."""
    from .genome import GenomeError

    fmt = formats_for(format_name)
    if fmt.status != "implemented":
        raise GenomeError(
            f"export format {format_name!r} is declared but not implemented in "
            f"this repo ({fmt.note}); implemented formats: {list(IMPLEMENTED_NAMES)}"
        )
