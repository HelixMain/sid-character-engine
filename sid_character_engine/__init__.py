"""sid-character-engine — canonical character genome producer for SID.

Implements the producer side of the settled v1 genome contract
(sid-render-adapters/docs/genome-contract.md): genome model +
validation, and manifest/genome hashing byte-identical to the render
adapters' consumption side.
"""

from .avatar import (
    AvatarFrame,
    AvatarFrameSource,
    RAW_RGB_CONTENT_TYPE,
    make_avatar_frame_source,
    avatar_capabilities,
    iter_avatar_frames,
    placeholder_svg,
    render_avatar_frame,
)
from .compat import (
    LATEST_CONTRACT_VERSION,
    LATEST_CORE_FORMAT,
    LATEST_GENOME_SCHEMA,
    SUPPORTED_CORE_FORMATS,
    CompatibilityReport,
    UnsupportedVersionError,
    check_compatibility,
    check_contract_version,
    check_genome_schema,
    check_sid_format,
    supported_versions,
)
from .formats import (
    DEFAULT_EXPORT_FORMAT,
    DECLARED_NOT_IMPLEMENTED,
    IMPLEMENTED,
    IMPLEMENTED_NAMES,
    ExportFormat,
    export_formats,
    formats_for,
    require_implemented,
)
from .genome import (
    AGE_FLOOR,
    CONTRACT_VERSION,
    SCHEMA_VERSION,
    CanonicalGenome,
    GenomeError,
    build_genome,
    canonical_json_bytes,
    compute_genome_hash,
    compute_manifest_hash,
    export_genome,
    finalize_genome,
    import_genome,
    load_genome,
    validate_genome,
    verify_manifest_hash,
)

__version__ = "0.1.0"

__all__ = [
    "AGE_FLOOR",
    "CONTRACT_VERSION",
    "CompatibilityReport",
    "LATEST_CONTRACT_VERSION",
    "LATEST_CORE_FORMAT",
    "LATEST_GENOME_SCHEMA",
    "SUPPORTED_CORE_FORMATS",
    "UnsupportedVersionError",
    "check_compatibility",
    "check_contract_version",
    "check_genome_schema",
    "check_sid_format",
    "supported_versions",
    "DECLARED_NOT_IMPLEMENTED",
    "DEFAULT_EXPORT_FORMAT",
    "IMPLEMENTED",
    "IMPLEMENTED_NAMES",
    "SCHEMA_VERSION",
    "CanonicalGenome",
    "ExportFormat",
    "export_formats",
    "formats_for",
    "require_implemented",
    "GenomeError",
    "AvatarFrame",
    "AvatarFrameSource",
    "RAW_RGB_CONTENT_TYPE",
    "make_avatar_frame_source",
    "avatar_capabilities",
    "iter_avatar_frames",
    "placeholder_svg",
    "render_avatar_frame",
    "build_genome",
    "canonical_json_bytes",
    "compute_genome_hash",
    "compute_manifest_hash",
    "export_genome",
    "finalize_genome",
    "import_genome",
    "load_genome",
    "validate_genome",
    "verify_manifest_hash",
]
