# Canonical parameters (genome v1)

The genome's DNA is enumerated as **28 canonical parameters** in four groups.
Every renderer must account for each parameter present in a genome: honour it or
report it unsupported. The registry lives in `sid_character_engine/parameters.py`;
the render side mirrors the ids in `sid_render_adapters/parameters.py`, and a
parity test compares the two through the generated support matrix.

| Group | Count | Parameters |
|---|---|---|
| appearance | 14 | age, height_cm, build, face_shape, eye_color, eye_spacing, nose, skin_tone, skin_markings, hair_color, hair_style, hair_length, clothing, accessories |
| personality | 4 | temperament, energy (low/medium/high), humour, formality (casual/neutral/formal) |
| voice | 4 | profile_ref, pitch (low/medium/high), rate (60–300 wpm), accent |
| animation | 6 | posture, gait, gesture_set, idle_motion, expression_range, blink_rate (1–60/min) |

Rules:

- **Present or absent, never simulated.** An absent parameter stays absent; the
  registry reports presence, it never fills a value in.
- **Voice is separate from physical appearance.** Voice parameters live under
  `voice.*` and are never folded into appearance.
- **Shape, not taste.** `validate_parameters()` checks kinds, enum values and
  numeric bounds (age floor 20, rate 60–300, blink 1–60, height 50–260). It does
  not judge whether a look is "right" — that is the QC gate's job.
- **Nothing escapes unseen.** `unmapped_parameter_paths()` lists leaf keys inside
  managed roots (`age`, `body`, `face`, `hair`, `skin`, `clothing`,
  `accessories`, `personality`, `voice`, `motion`, `expressions`) that the
  registry does not name. Extra detail is allowed; being invisible is not.
- Values are carried through export/import verbatim; no licensing or geometry
  claim is made here.

## Render coverage today (generated, not prose)

Both current adapters honour all 12 prompt-lane appearance parameters. Of the
personality group, FLUX maps `energy` (presence wording) and `formality`
(attire/bearing wording); Z-Image, which renders a neutral expression only,
maps `formality` alone. `temperament` and `humour` are refused by name by every
still lane, and so is every `voice.*` parameter: voice is audio DNA, bound as a
reference with provenance by `voice_dna` (see `docs/voice-dna.md`), never
rendered as pixels.

Of the animation group, both still lanes map `posture` (a frame can show a
stance). `gait`, `gesture_set`, `idle_motion`, `expression_range` and
`blink_rate` need time: no current adapter declares a field for them, so they
are refused by name and listed in the render matrix under
`parameters.unsupported_by_all` until a video lane maps them.

Declared totals: FLUX 15 of 28 (appearance 12/14, personality 2/4, voice 0/4,
animation 1/6), Z-Image 14 of 28 (appearance 12/14, personality 1/4, voice 0/4,
animation 1/6).

The numbers come from `docs/support-matrix.json` in `sid-render-adapters`, which
is generated from adapter code and checked byte-for-byte in tests:

```sh
cd ../sid-render-adapters
python3 -m sid_render_adapters.capabilities --check docs/support-matrix.json
```

Widening coverage (for example an animation-capable video adapter) changes the
adapter's declared `supported_parameters`; the matrix changes with it, and the
parity test fails until this document's counts agree. A parameter added to this
registry appears in every adapter's matrix row as refused with a reason, so a
new trait can never be silently omitted.
