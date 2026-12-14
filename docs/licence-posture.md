# Licence posture + route decision (2026-12-14, Bino decision)

Licences do not block development, tests, or the commercial-candidate
build in this repo. Distribution licence paperwork is Bino's to file.

- Core genome path is stdlib-only and permissive-licensed (MIT, see
  `pyproject.toml`); avatar frames need numpy only via the `[video]`
  extra. No NC/GPL/InsightFace-contaminated tool is used or required.
- Pixel identity QC now lives on the free route in `sid-render-adapters`
  (DINOv2-small ONNX, Apache-2.0, caller-supplied weights; AuraFace
  fenced). This repo's genome hashes are unchanged by that decision
  (§14 old-vs-current proof).
- Voice/avatar: voice DNA binding is in-repo; lip-sync rendering is a
  premium registry-only lane in `sid-render-adapters`, declared
  unsupported there by name until an adapter lands — not faked here.
