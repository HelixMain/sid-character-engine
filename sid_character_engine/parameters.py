"""Canonical parameter registry — the vocabulary a genome is measured in.

Why a registry instead of free-form sections: §4 asks that *every* canonical
parameter be either honoured by a renderer or explicitly reported unsupported.
You cannot report on unnamed things. So the DNA is enumerated here, once, by
group:

- **appearance** — age, proportions, face, eyes, nose, skin, hair, clothing,
  accessories;
- **personality** — temperament, energy, humour, formality;
- **voice** — voice reference, pitch, rate, accent (voice identity stays
  separate from physical DNA);
- **animation** — posture, gait, gestures, idle motion, expression range,
  blink rate.

Each parameter declares where it lives in the genome document (a path), the
kind of value it accepts, and a short note. Values are carried as-is: this
module validates *shape*, never invents a value, a look, or a licence.

A parameter absent from a genome is declared absent — never simulated. Keys in
a managed section that are not in the registry are surfaced by
:func:`unmapped_parameter_paths`, so nothing silently escapes the vocabulary.

The render side mirrors these ids (``sid_render_adapters.parameters``); a
parity test keeps the two lists identical via the generated support matrix.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

PARAMETER_GROUPS = ("appearance", "personality", "voice", "animation")

# Value kinds. "value" means structured passthrough (object/list/scalar) that
# this registry bounds only by presence.
KINDS = ("integer", "number", "string", "enum", "reference", "boolean", "value")


@dataclass(frozen=True)
class CanonicalParameter:
    id: str
    group: str
    path: tuple[str, ...]
    kind: str
    note: str
    minimum: float | None = None
    maximum: float | None = None
    values: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.group not in PARAMETER_GROUPS:
            raise ValueError(f"{self.id}: unknown group {self.group!r}")
        if self.kind not in KINDS:
            raise ValueError(f"{self.id}: unknown kind {self.kind!r}")
        if not self.id.startswith(self.group + "."):
            raise ValueError(f"{self.id}: id must start with its group")
        if not self.path:
            raise ValueError(f"{self.id}: path must not be empty")
        if self.kind == "enum" and not self.values:
            raise ValueError(f"{self.id}: enum parameters declare their values")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "group": self.group,
            "path": ".".join(self.path),
            "kind": self.kind,
            "note": self.note,
            **({"minimum": self.minimum} if self.minimum is not None else {}),
            **({"maximum": self.maximum} if self.maximum is not None else {}),
            **({"values": list(self.values)} if self.values else {}),
        }


_A = "appearance"
_P = "personality"
_V = "voice"
_M = "animation"

CANONICAL_PARAMETERS: tuple[CanonicalParameter, ...] = (
    # ---- appearance -------------------------------------------------
    CanonicalParameter(f"{_A}.age", _A, ("age",), "integer",
                       "presented age; floor 20 (handoff §11)", minimum=20),
    CanonicalParameter(f"{_A}.height_cm", _A, ("body", "height_cm"), "number",
                       "standing height in centimetres", minimum=50, maximum=260),
    CanonicalParameter(f"{_A}.build", _A, ("body", "build"), "string",
                       "body build description (slim/average/athletic/...)"),
    CanonicalParameter(f"{_A}.face_shape", _A, ("face", "shape"), "string",
                       "face shape and proportions"),
    CanonicalParameter(f"{_A}.eye_color", _A, ("face", "eyes", "color"), "string",
                       "iris colour"),
    CanonicalParameter(f"{_A}.eye_spacing", _A, ("face", "eyes", "spacing"), "string",
                       "eye spacing relative to the face"),
    CanonicalParameter(f"{_A}.nose", _A, ("face", "nose"), "string",
                       "nose shape"),
    CanonicalParameter(f"{_A}.skin_tone", _A, ("skin", "tone"), "string",
                       "skin tone"),
    CanonicalParameter(f"{_A}.skin_markings", _A, ("skin", "markings"), "value",
                       "freckles, scars, tattoos and similar markings"),
    CanonicalParameter(f"{_A}.hair_color", _A, ("hair", "color"), "string",
                       "hair colour"),
    CanonicalParameter(f"{_A}.hair_style", _A, ("hair", "style"), "string",
                       "hair style"),
    CanonicalParameter(f"{_A}.hair_length", _A, ("hair", "length"), "string",
                       "hair length"),
    CanonicalParameter(f"{_A}.clothing", _A, ("clothing",), "value",
                       "worn clothing and layers"),
    CanonicalParameter(f"{_A}.accessories", _A, ("accessories",), "value",
                       "worn accessories (glasses, jewellery, ...)"),
    # ---- personality ------------------------------------------------
    CanonicalParameter(f"{_P}.temperament", _P, ("personality", "temperament"), "string",
                       "temperament description"),
    CanonicalParameter(f"{_P}.energy", _P, ("personality", "energy"), "enum",
                       "energy level", values=("low", "medium", "high")),
    CanonicalParameter(f"{_P}.humour", _P, ("personality", "humour"), "string",
                       "sense of humour"),
    CanonicalParameter(f"{_P}.formality", _P, ("personality", "formality"), "enum",
                       "register", values=("casual", "neutral", "formal")),
    # ---- voice (identity, separate from physical DNA) ----------------
    CanonicalParameter(f"{_V}.profile_ref", _V, ("voice", "profile_hash"), "reference",
                       "reference to the voice profile (hash/asset id, never a secret)"),
    CanonicalParameter(f"{_V}.pitch", _V, ("voice", "pitch"), "enum",
                       "speaking pitch", values=("low", "medium", "high")),
    CanonicalParameter(f"{_V}.rate", _V, ("voice", "rate"), "number",
                       "words per minute", minimum=60, maximum=300),
    CanonicalParameter(f"{_V}.accent", _V, ("voice", "accent"), "string",
                       "accent or dialect reference"),
    # ---- animation ---------------------------------------------------
    CanonicalParameter(f"{_M}.posture", _M, ("motion", "posture"), "string",
                       "standing/sitting posture"),
    CanonicalParameter(f"{_M}.gait", _M, ("motion", "gait"), "string",
                       "walking gait"),
    CanonicalParameter(f"{_M}.gesture_set", _M, ("motion", "gesture_set"), "string",
                       "gesture vocabulary"),
    CanonicalParameter(f"{_M}.idle_motion", _M, ("motion", "idle_motion"), "string",
                       "idle movement while listening"),
    CanonicalParameter(f"{_M}.expression_range", _M, ("expressions",), "value",
                       "facial expression range"),
    CanonicalParameter(f"{_M}.blink_rate", _M, ("motion", "blink_rate"), "number",
                       "blinks per minute", minimum=1, maximum=60),
)

PARAMETERS_BY_ID: dict[str, CanonicalParameter] = {p.id: p for p in CANONICAL_PARAMETERS}

# Genome roots this registry manages. Keys outside these roots are other
# sections (lineage, provenance, verification_thresholds, ...) and are not
# parameter-reportable.
MANAGED_ROOTS = (
    "age",
    "body",
    "face",
    "hair",
    "skin",
    "clothing",
    "accessories",
    "personality",
    "voice",
    "motion",
    "expressions",
)


def parameter_ids() -> tuple[str, ...]:
    return tuple(p.id for p in CANONICAL_PARAMETERS)


def parameters_by_group() -> dict[str, tuple[CanonicalParameter, ...]]:
    return {
        group: tuple(p for p in CANONICAL_PARAMETERS if p.group == group)
        for group in PARAMETER_GROUPS
    }


def get_parameter(parameter_id: str) -> CanonicalParameter:
    try:
        return PARAMETERS_BY_ID[parameter_id]
    except KeyError:
        raise KeyError(
            f"unknown canonical parameter {parameter_id!r}; known: {list(PARAMETERS_BY_ID)}"
        ) from None


def _get_path(document: Mapping[str, Any], path: Iterable[str]) -> Any:
    node: Any = document
    for key in path:
        if not isinstance(node, Mapping) or key not in node:
            return None
        node = node[key]
    return node


def extract_parameters(genome: Mapping[str, Any]) -> dict[str, Any]:
    """Present parameters as ``{id: value}``; absent ones are simply omitted."""
    found: dict[str, Any] = {}
    for parameter in CANONICAL_PARAMETERS:
        value = _get_path(genome, parameter.path)
        if value is not None:
            found[parameter.id] = value
    return found


def present_parameter_ids(genome: Mapping[str, Any]) -> tuple[str, ...]:
    return tuple(extract_parameters(genome))


def unmapped_parameter_paths(genome: Mapping[str, Any]) -> tuple[str, ...]:
    """Leaf paths inside managed roots that the registry does not name.

    These are not errors — a genome may carry extra detail — but they must be
    visible, otherwise a renderer can drop them without anyone noticing.
    """
    mapped = [p.path for p in CANONICAL_PARAMETERS]
    unmapped: list[str] = []

    def walk(node: Any, path: tuple[str, ...]) -> None:
        if isinstance(node, Mapping):
            for key, child in node.items():
                walk(child, path + (str(key),))
            return
        if any(path[: len(prefix)] == prefix for prefix in mapped):
            return
        unmapped.append(".".join(path))

    for root in MANAGED_ROOTS:
        if root in genome:
            walk(genome[root], (root,))
    return tuple(sorted(set(unmapped)))


def _check_value(parameter: CanonicalParameter, value: Any) -> list[str]:
    kind = parameter.kind
    if kind == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            return [f"{parameter.id} must be an integer"]
        if parameter.minimum is not None and value < parameter.minimum:
            return [f"{parameter.id} must be >= {parameter.minimum:g}"]
        if parameter.maximum is not None and value > parameter.maximum:
            return [f"{parameter.id} must be <= {parameter.maximum:g}"]
        return []
    if kind == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return [f"{parameter.id} must be a number"]
        if parameter.minimum is not None and value < parameter.minimum:
            return [f"{parameter.id} must be >= {parameter.minimum:g}"]
        if parameter.maximum is not None and value > parameter.maximum:
            return [f"{parameter.id} must be <= {parameter.maximum:g}"]
        return []
    if kind == "string":
        if not isinstance(value, str) or not value.strip():
            return [f"{parameter.id} must be a non-empty string"]
        return []
    if kind == "enum":
        if value not in parameter.values:
            return [
                f"{parameter.id} must be one of {list(parameter.values)}; got {value!r}"
            ]
        return []
    if kind == "reference":
        if not isinstance(value, str) or not value.strip():
            return [f"{parameter.id} must be a non-empty reference string"]
        return []
    if kind == "boolean":
        if not isinstance(value, bool):
            return [f"{parameter.id} must be a boolean"]
        return []
    return []  # "value": structured passthrough, presence is enough


def validate_parameters(genome: Mapping[str, Any]) -> list[str]:
    """Validate present parameter values. Absent parameters are not errors."""
    errors: list[str] = []
    for parameter in CANONICAL_PARAMETERS:
        value = _get_path(genome, parameter.path)
        if value is None:
            continue
        errors.extend(_check_value(parameter, value))
    return errors
