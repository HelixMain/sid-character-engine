# sid-character-engine

The canonical character genome producer for SID: a renderer-independent
genome model, validation, and the settled v1 hashing
(`manifest_hash` / `genome_hash`) that render adapters bind to
(handoff §11/§13; contract: `sid-render-adapters/docs/genome-contract.md`).

**Status:** new local library. No service, no persistence, no rendering —
model + validation + hashes + tests only. GitHub creation is Bino's to
attempt; nothing here pushes anywhere.

## Contract (settled v1)

Contract version: `sid-render-adapters/genome-contract/1.0`.
Schema emitted: `sid-character-genome/1.0`.

Both hashes are SHA-256 over canonical JSON — sorted keys, compact
separators `(",", ":")`, `ensure_ascii=False`, UTF-8 — byte-identical to
the definitions in `sid-render-adapters/sid_render_adapters/genome.py`:

- **`manifest_hash`** (producer stamps it): SHA-256 of the genome manifest
  *excluding* the `manifest_hash` field itself.
- **`genome_hash`** (anyone computes it): SHA-256 of the *full* stamped
  document, `manifest_hash` included.

Rules enforced by `validate_genome`:

- `schema_version` required, non-empty string;
- `age` top-level, integer ≥ 20 when present (age floor, §11);
- `face`/`hair`/`skin`/`body` objects when present;
- `manifest_hash` 64 lowercase hex when present;
- unknown sections pass through untouched (never interpreted, never dropped).

## Use

```python
from sid_character_engine import build_genome, load_genome

genome = build_genome({
    "schema_version": "sid-character-genome/1.0",
    "sid": "did:sid:example-character-1",
    "age": 34,
    "face": {"eyes": {"color": "green", "spacing": "wide"}, "jaw": "square"},
    "hair": {"color": "auburn", "style": "shoulder-length"},
})
genome.manifest_hash  # stamped producer-side
genome.genome_hash    # what adapters embed/bind
```

A stamped minimal example lives at `examples/example-genome.json`.

## Export / import (Phase 6 groundwork, handoff §25/§48)

```python
from sid_character_engine import export_genome, import_genome

text = export_genome(genome)   # deterministic canonical JSON, stamped
back = import_genome(text)     # validates + verifies manifest_hash, fail-closed
```

Import refuses unstamped or hash-mismatched documents, and preserves every
section verbatim — asset references (reference-sheet hashes, renderer
bindings, unknown passthrough sections) included. This moves the genome
*document* only: it mints nothing and publishes nothing, both of which
remain gatekeeper-authorized (spec §51).

## Run the tests

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

Standard library only — no third-party dependencies, no network access.
`tests/test_hash_parity.py` recomputes expected hashes independently of
the library (hand-written canonical strings + hashlib) so any drift from
the render-adapters definition fails loudly.


## Avatar presentation (Access layers — Presentation)

For calls where the avatar is the remote video track (WebRTC today,
reusable on mesh/SIP video): frames + capability flag from the genome.

```python
from sid_character_engine import avatar_capabilities, iter_avatar_frames

caps = avatar_capabilities(genome)   # check before putting video on the wire
for frame in iter_avatar_frames(genome, 30):   # static placeholder stream
    track.push(frame.data, frame.content_type)
```

- **No renderer bound:** `caps["available"] is False`, `mode="placeholder-static"`.
  Frames are deterministic SVG placeholders (genome-hash colours + sid
  label, marked "PLACEHOLDER (not a reconstruction)"). The consumer may
  show them as the track or fall back to audio-only — it must not
  present them as a reconstructed likeness.
- **Renderer bound:** pass `renderer=...` (any callable
  `(genome_dict, width, height, frame_index) -> AvatarFrame`, optionally
  exposing `content_type`); capability flips to `available=True`,
  `mode="renderer"`. Supplying a reconstruction renderer is the future
  character-engine license decision — this package supplies none.
- Presentation only: rendering mints nothing, publishes nothing, and
  never alters the genome or identity.


### RGB video-track source (Agent-Voice `next_frame` contract)

```python
from sid_character_engine import make_avatar_frame_source

source = make_avatar_frame_source(genome)   # or renderer=<callable>
frame = source.next_frame(width, height, pts, fps)  # ndarray (h, w, 3) uint8 RGB
```

Register via Agent-Voice's `register_avatar_source(source)` or
`AGENT_VOICE_AVATAR_SOURCE="sid_character_engine:make_avatar_frame_source"`
bound to a genome by the caller. Placeholder mode returns a static,
deterministic raster (hash-derived colours; identical for every pts) —
presence, not likeness. Renderer mode accepts only raw RGB24 frames
(`RAW_RGB_CONTENT_TYPE`); other encodings fail closed. numpy is the
optional `video` extra — the core package remains stdlib-only.
