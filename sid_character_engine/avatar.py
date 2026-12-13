"""Avatar presentation surface — genome in, frames out (Access layers).

Smallest honest surface for consuming a genome as a video-call presence
track (remote video track on WebRTC/mesh/SIP-video calls): deterministic
frames plus an explicit capability flag. Identity is unchanged — this is
presentation only; rendering an avatar mints nothing, publishes nothing,
and alters no genome.

Honesty boundary (deliberate):
- Without a bound renderer, real rendering is *unavailable*
  (``avatar_capabilities(...)["available"] is False``). What is served
  instead is a static, genome-derived placeholder frame (SVG identicon
  built from the genome hash + sid label). It is NOT a reconstruction
  and claims no likeness (no BuseyCard/geometry work happens here; that
  stays behind the character-engine license decision).
- With a renderer bound, frames come from that renderer. A renderer is
  any callable ``renderer(genome_dict, width, height, frame_index)``
  returning an :class:`AvatarFrame`; it may expose a ``content_type``
  attribute for capability reporting. Binding a renderer is the future
  reconstruction-engine decision, made by the caller — this module
  neither supplies nor licenses one.
"""
from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, replace
from typing import Any
from xml.sax.saxutils import escape

from .genome import CanonicalGenome, GenomeError, load_genome, verify_manifest_hash

__all__ = [
    "AvatarFrame",
    "Renderer",
    "avatar_capabilities",
    "iter_avatar_frames",
    "placeholder_svg",
    "render_avatar_frame",
]

#: A renderer callable: (genome_dict, width, height, frame_index) -> AvatarFrame.
Renderer = Callable[[dict[str, Any], int, int, int], "AvatarFrame"]

PLACEHOLDER_CONTENT_TYPE = "image/svg+xml"


@dataclass(frozen=True)
class AvatarFrame:
    """One rendered avatar frame, ready to hand to a video track."""

    content_type: str
    data: bytes
    width: int
    height: int
    frame_index: int
    placeholder: bool
    genome_hash: str
    manifest_hash: str | None

    @property
    def text(self) -> str:
        """UTF-8 view of the payload (e.g. SVG source); '' if not text."""
        try:
            return self.data.decode("utf-8")
        except UnicodeDecodeError:
            return ""


def _coerce(genome: CanonicalGenome | Mapping[str, Any]) -> CanonicalGenome:
    g = genome if isinstance(genome, CanonicalGenome) else load_genome(genome)
    if g.manifest_hash is not None and not verify_manifest_hash(g.raw):
        raise GenomeError("genome manifest_hash does not verify; refusing to render")
    return g


def _initials(sid: str) -> str:
    tokens = [t for t in sid.replace(":", "-").split("-") if t]
    letters = [t[0].upper() for t in tokens[-2:] if t[0].isalnum()]
    return "".join(letters) or "SID"


def placeholder_svg(genome: CanonicalGenome | Mapping[str, Any],
                    width: int = 512, height: int = 512) -> str:
    """Deterministic placeholder frame: hash-derived color + sid label.

    Presentation placeholder only — no likeness is drawn or implied.
    """
    g = _coerce(genome)
    sid = str(g.section("sid", "") or "")
    h = g.genome_hash
    bg, fg = f"#{h[:6]}", f"#{h[6:12]}"
    label = escape(sid) if sid else "unknown sid"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
        f'<rect width="100%" height="100%" fill="{bg}"/>'
        f'<circle cx="{width // 2}" cy="{height // 2 - height // 12}" '
        f'r="{min(width, height) // 4}" fill="{fg}"/>'
        f'<text x="50%" y="{height // 2 - height // 12}" dy=".35em" '
        f'text-anchor="middle" font-family="monospace" '
        f'font-size="{min(width, height) // 5}" fill="#ffffff">'
        f'{_initials(sid)}</text>'
        f'<text x="50%" y="{height * 3 // 4}" text-anchor="middle" '
        f'font-family="monospace" font-size="{max(12, min(width, height) // 28)}" '
        f'fill="#ffffff">{label}</text>'
        f'<text x="50%" y="{height * 3 // 4 + max(18, min(width, height) // 20)}" '
        f'text-anchor="middle" font-family="monospace" '
        f'font-size="{max(10, min(width, height) // 34)}" fill="#dddddd">'
        f'SID AVATAR — PLACEHOLDER (not a reconstruction)</text>'
        f'</svg>'
    )


def avatar_capabilities(genome: CanonicalGenome | Mapping[str, Any] | None = None,
                        *, renderer: Renderer | None = None) -> dict:
    """Capability flag for a video-track consumer (e.g. Agent-Voice).

    ``available`` refers to *real rendering* only. When no renderer is
    bound, ``available`` is False and ``mode`` is ``"placeholder-static"``:
    the consumer may still put :func:`render_avatar_frame` output on the
    track, clearly as a placeholder, or fall back to audio-only.
    """
    if renderer is not None:
        content_types = [getattr(renderer, "content_type", "application/octet-stream")]
        mode, placeholder = "renderer", False
    else:
        content_types = [PLACEHOLDER_CONTENT_TYPE]
        mode, placeholder = "placeholder-static", True
    return {
        "available": renderer is not None,
        "placeholder_available": True,
        "placeholder": placeholder,
        "mode": mode,
        "content_types": content_types,
        "frames": True,
        "stream": True,
        "reconstruction": False,
        "presentation_only": True,
    }


def render_avatar_frame(genome: CanonicalGenome | Mapping[str, Any],
                        width: int = 512, height: int = 512,
                        frame_index: int = 0,
                        *, renderer: Renderer | None = None) -> AvatarFrame:
    """Render one frame. Placeholder SVG unless a renderer is bound."""
    g = _coerce(genome)
    if width <= 0 or height <= 0:
        raise GenomeError("frame dimensions must be positive")
    if frame_index < 0:
        raise GenomeError("frame_index must be non-negative")
    if renderer is None:
        return AvatarFrame(
            content_type=PLACEHOLDER_CONTENT_TYPE,
            data=placeholder_svg(g, width, height).encode("utf-8"),
            width=width, height=height, frame_index=frame_index,
            placeholder=True, genome_hash=g.genome_hash,
            manifest_hash=g.manifest_hash,
        )
    frame = renderer(g.to_dict(), width, height, frame_index)
    if not isinstance(frame, AvatarFrame):
        raise GenomeError("renderer must return an AvatarFrame")
    # Provenance fields always describe THIS genome/frame request.
    return replace(frame, frame_index=frame_index,
                   genome_hash=g.genome_hash, manifest_hash=g.manifest_hash)


def iter_avatar_frames(genome: CanonicalGenome | Mapping[str, Any], count: int,
                       width: int = 512, height: int = 512,
                       *, renderer: Renderer | None = None) -> Iterator[AvatarFrame]:
    """Yield ``count`` frames — the stream shape a video track consumes."""
    if count < 0:
        raise GenomeError("frame count must be non-negative")
    for i in range(count):
        yield render_avatar_frame(genome, width, height, i, renderer=renderer)
