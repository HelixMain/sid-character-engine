# sid-character-engine — authorisation map (§13)

**No auth boundary exists in this repo**: it has no HTTP surface, no token, no
tenant id and no credential — it is a pure parameter/DNA library, so there is
nothing to authenticate and no boundary is invented here.

No audit log is added either: with no authorisation decision to record, a log
here would be an empty file pretending to be evidence.

What it does enforce is *shape*: a prohibited trait is refused, an unmapped trait
is reported as unsupported rather than silently dropped, and genome v1 hashes
stay stable across DNA v2. Those are validation gates, not authorisation checks;
they are covered by `tests/` and are not counted as an authz row.

Two gates stay closed on purpose and are not simulated:
- the licence decision (embeddable vs service-only) is Bino's open gate;
- the G1–G9 template merge gate blocks minting until approved.
