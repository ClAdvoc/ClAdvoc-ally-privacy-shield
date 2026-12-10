# Ally Privacy Shield 0.2.0 — Final Delivery & Commercialization Readiness

**SYNTHETIC-ONLY build. Not yet production-authorized (owner gate 7).** A complete, tested, installable
local-first privacy layer that masks PII/PPI/confidential data before it reaches any external AI, with
a clean path to three editions. This is the finished engineering deliverable, not a prototype.

## What is delivered

- **Core:** authenticated loopback FastAPI + SQLite, AES-256-GCM scoped mappings, HMAC fingerprints,
  opaque single-use reviews, local HTML workbench. One trusted local composer as the single capture
  point + ONE fail-closed egress gate (ADR-001) — no send-as-is, no disable toggle.
- **Detection:** `CompositeDetector` = deterministic insurance/prohibited recognizers +
  declared-identity exact masking (primary production path, accent/separator-tolerant) + a conservative
  offline name heuristic. ONNX NER (layer 2c) is interface-ready, pending a model fetch (gate 1).
- **Documents:** strict text-only extraction for txt/docx/xlsx/pdf in a bounded subprocess; hidden
  content/macros/forms/JS/images/zip-bomb/traversal fail closed; originals never forwarded.
- **Installers / deployment kit (`deploy/`):** reproducible offline bundles for Personal / Workforce /
  Engineering; source-verified installer (Linux-verified); Chrome Enterprise managed-policy template +
  Google Admin runbook; mediated-API integration guide; owner-gate matrix.
- **Supply chain:** `docs/SBOM.json` (CycloneDX 1.5) + `docs/LICENSING.md` — 18 runtime deps, **all
  permissive (MIT/BSD/Apache-2.0/PSF/MPL-2.0), 0 owner-review license flags**.

## Evidence (honest status)

- **209 automated tests pass** + live HTTP smoke pass (`python3 -m pytest -q`; `python3 -m tests.http_smoke`).
- **Independent adversarial review** (3 reviewers) complete; all actionable findings remediated and
  locked with regression tests (`tests/test_review_findings.py`). Detail: `_PROJECT/Documentation.md`.
- **Verified live:** fail-closed egress gate, loopback+JSON-only boundary, synthetic-only `simulate`
  with `network_request:false`, declared-path masking, document fail-closed extraction, ReDoS-safe
  recognizers, reproducible bundles.
- **Honest limitations (documented, not hidden):** blind/undeclared-name recall has known gaps (pending
  ONNX; covered by declared masking + review gate); not a layout-preserving file redactor; no live
  external transport exists yet (simulated release only); dependency hashes/CVE clearance are a
  pre-production gate.

## Commercialization readiness

- **Editions map to buyers:** Personal (individual adjuster), Workforce (firm, managed Chrome),
  Engineering (internal tools/agents). One core, three delivery paths — clean productization boundary.
- **Licensing is clean** for commercial distribution (all permissive; confirm counsel sign-off).
- **$0 build maintained** throughout — no subscription, API spend, hosting, cert, or seat incurred.
- **Open commercialization decisions are owner-level:** pricing/packaging, signing identity, store
  presence, the in-page extension build — all in `OWNER_DECISION_PACKET.md`.

## To run (synthetic, isolated Mac/Linux, Python 3.13)

```
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
python3 -m pytest -q                      # 209 pass
python3 -m shield init && python3 -m shield add-user
python3 -m shield serve                   # http://127.0.0.1:8765  (or deploy/personal/INSTALL.md)
python3 deploy/package.py --edition all   # build the three edition bundles
python3 scripts/gen_sbom.py               # refresh SBOM + licensing
```

## Next: owner decisions

Build work is complete to the limits of this environment. The remaining items need you — see
**`OWNER_DECISION_PACKET.md`** (NER model fetch, signing, Windows device, the extension build, Google
Admin push, GitHub repo, and production/real-data authorization).
