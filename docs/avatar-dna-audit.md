# Avatar DNA audit — tranche 1 (universal plug-and-play, §4–5)

**Scope:** sid-character-engine genome v1 + sid-saas, classified against the
Universal Avatar DNA specification fields (handoff `f7c801d0…` §4) and the
`avatar_dna` / `avatar_render` port contracts (§5). Audit only — no spec
invented; license-gated items (character reconstruction, commercial assets)
stay blocked as already recorded. VRM/glTF are export/interchange formats,
never the SID definition.

Rule under audit: SID SaaS defines canonical avatar DNA and does NOT render;
external renderers/video models receive a translation of the same DNA and
must report unsupported traits (no silent discard, no pixel-identical
guarantee).

## Genome v1 vs DNA fields (sid-character-engine)

| DNA field | Class | Evidence |
|---|---|---|
| Canonical representation | **Present** | Canonical JSON (sorted, compact, UTF-8) + `manifest_hash`/`genome_hash` SHA-256, parity-tested vs render-adapters (`genome.py:69-92`, `CONTRACT_VERSION`) |
| Identity — SID identifier | Partial | `sid` is unvalidated passthrough (example `did:sid:example-character-1`); producer requires only `schema_version` (`validate_genome`, genome.py:98-133). Document is hash-bound; identifier itself is not enforced or format-checked |
| Identity — DNA version | Present | `schema_version` required non-empty; `SCHEMA_VERSION = sid-character-genome/1.0` |
| Identity — lineage | **Missing** | No parent/creator/lineage field defined in genome v1 (cert-side `provenance.trace_chain_head` is SID-core, not genome) |
| Physical structure | Partial | `body` consumed-as-object; height/build only by example convention. `face` nested geometry (jaw, eye spacing) passthrough, uninterpreted. `canonical_parameters` is a recognised passthrough name (`SECTIONS_11`), no measurable-field schema |
| Appearance | Partial | `face`/`hair`/`skin` consumed-as-objects only; no vocabulary validation. Markings/clothing/accessories: no defined sections (would ride unknown-section passthrough) |
| Motion (posture/gait/gesture/expression) | **Missing** (names only) | `rig`/`expressions` appear in `SECTIONS_11` passthrough list; no motion schema. `behavior` in the example is unclassified passthrough |
| Voice identity (separate) | Partial | `voice` is a separate passthrough section (example: pitch) — separation holds structurally; no description or voice-provider-reference schema |
| Consistency constraints (immutable/allowed/prohibited) | **Missing** | No trait-level constraint lists anywhere. `verification_thresholds` is a passthrough name only (example `auraceface: 0.4`). manifest_hash is document integrity, not trait constraint |
| Reference material | Partial | `textures` passthrough; export/import preserves asset references verbatim (tested). No approved-asset registry, hash-to-asset verification, or defined reference fields |
| Provenance (creator/sources/licenses/revisions/validation history) | **Missing in genome** | No creator/source/license/revision fields in genome v1. (Template-level provenance lives in sid-saas, below — genome and template provenance are not yet linked) |
| Validation | Partial | Structural only: schema_version, age floor ≥20, consumed sections are objects, manifest_hash 64-hex. No per-field vocabularies |

## sid-saas vs DNA fields

| DNA field | Class | Evidence |
|---|---|---|
| Identity + version + hash | Partial | `TemplateManifest{templateId, version, hash, classification}` (`src/domain/types.ts`); CLI validate recomputes `hash` |
| Provenance / licenses | **Present** (template level) | `ProvenanceRecord{sources[], lintVerdict, personalRecordsExcluded}` + manifest sourceLicenses/attribution/excludedSources/cleanRoomRequirements (§16/§17); publishing gate enforces lint-pass for commercial |
| Physical/appearance/motion/voice/consistency/reference | **Missing** | By design: read-only template library; records are single-JSON summaries, no genome/DNA payload (the §16 six-file record incl. `character.json` is not implemented in saas records) |

## avatar_render adapters

| Adapter | Submit DNA | Capabilities / unsupported reporting | Generate | Animate | Render frame | Retrieve |
|---|---|---|---|---|---|---|
| sid-render-adapters FLUX | Partial (`ModelInput` carries `genome_hash`) | **Missing** — no unsupported-trait reporting mechanism found; contract says unknown sections pass through untouched (spec §4 requires explicit reporting, no silent discard) | Present (still image model input) | Missing | n/a (stills pipeline) | Partial (via asset manifests, adjacent repo) |
| Placeholder RGB source (`avatar.py`, d8293fc+947f9f5) | Partial (genome bound at construction) | **Present** — `avatar_capabilities` declares `available=False` + placeholder mode honestly | Placeholder frames only | Missing (static by design, same raster every pts) | Present (`next_frame` RGB contract + SVG frames) | n/a (live frames) |
| External video models | — | — | Absent (no adapter) | Absent | Absent | Absent |

## Lock-ins found

1. **Settled v1 hash/section contract** (`manifest_hash` semantics, consumed
   `face/hair/skin/body`): any DNA field addition must preserve byte-parity
   or bump contract version — do not silently extend v1.
2. **Opaque passthrough**: unknown sections never break adapters (good for
   evolution) but also means unsupported traits currently pass silently —
   the exact failure §4 forbids at the provider boundary. The fix belongs
   in `avatar_render` capability reporting, not in breaking passthrough.
3. **Two identifier spellings**: genome `sid` is a free string
   (`did:sid:…` in the example) vs certificate `sid_id` (`^sid_…$`). A DNA
   identity field must state its relationship to the cert id explicitly.
4. **No genome registry/resolver**: `avatar_dna.resolve` has no home —
   saas is a *template* library, not a genome registry. Don't conflate the
   saas template `hash` (stable-JSON manifest) with genome hashes.

## Proposed port operations (design only, tranche 2+)

`avatar_dna` (owner: sid-character-engine):
`create(fields)->stamped genome` [exists: build/finalize] ·
`validate(genome)->{ok, errors}` [exists, structural] ·
`version(genome)` [exists] · `export(genome)->canonical JSON` [exists] ·
`resolve(sid_id)->genome` [missing: registry decision] ·
`lineage(genome)` [missing: spec needed] ·
`declare_constraints(immutable/allowed/prohibited)` [missing: spec needed]

`avatar_render` (per-provider adapters):
`submit(genome)->handle` · `capabilities(genome)->{supported, unsupported[], mode}`
[live today only in placeholder source] · `generate(genome, params)->output`
[FLUX stills only] · `animate(genome, motion)` [missing everywhere] ·
`render_frame/next_frame` [placeholder source] · `retrieve(handle)` ·
`consistency_check(genome, output)->report` [missing; thresholds passthrough only]

VRM/glTF: future export adapters under `avatar_render` (submit→export),
consuming DNA — never defining it. No exporter exists today (only a
passthrough `geometry.format` string in the example).

## Blockers (unchanged, not invented around)

- Character reconstruction engine + commercial asset licenses: pending user
  decision (AGENT-CHECKLIST Blocked-on-user) — gates any real renderer.
- Lineage, trait-constraint, reference-asset, and voice-provider fields:
  names/separation exist as passthrough, semantics need a DNA v2 spec
  decision before implementation.
- Unsupported-trait reporting contract (shape of the report) needs Bino
  routing before FLUX adapter changes.
