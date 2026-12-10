# Plan.md — roadmap + acceptance + next work

Documentation.md supersedes this file on any conflict (it is the running record).

## Dev layout (verified 2026-12-10)
- **Pristine (never edit):** `Ally_Privacy_Shield_Cowork_Handoff/` (6 md + MANIFEST + baseline/ 2 zips).
- **Active build + version control:** cloud container `/home/user/aps/ally-privacy-shield`
  (Python 3.13 x86_64, exact baseline env, PyPI reachable via agent proxy, git works).
- **Durable mirror + project state, visible to John:** device folder `working-copy/`
  (`ally-privacy-shield/` source + `_PROJECT/` these four files). Device VM = Linux aarch64,
  Python 3.10, no PyPI — cannot build there; Mac-native work needs a Remote Control session.
- **Why not git in device folder:** connected folder denies file deletion, so git leaves stuck
  `.lock` files. Git lives in the cloud container; source is mirrored to the device for durability.
  GitHub private repo is an owner gate (not yet set).

## Milestones (auto-progress; stop only at an owner gate)
- **M0 Baseline + environment** — reproduce v0.2.0 tests, inventory tools/access, threat model,
  isolated workspace + this acceptance matrix. → tests DONE (see Documentation.md); inventory DONE.
- **M1 Architecture challenge** — competing designs (Kiji full/fork vs Kiji detector-only vs Presidio
  vs OpenAI Privacy Filter vs DFKI vs trusted-composer+broker+explicit proxy); pinned-source audit of
  egress/storage/mapping/update/deps/license/model rights/CVEs; threat models; benchmarks; ADRs;
  independent adversarial review + remediation; pick most secure minimal set. No owner pause unless a
  choice crosses an owner boundary.
- **M2 Core** — local detector (deterministic insurance rules + evaluated contextual model via a
  detector interface), signed policy, scoped AES-GCM vault + keychain lifecycle, trusted UI, scoped
  restore, audit. Labeled synthetic holdout corpus; no real records.
- **M3 Document/media** — per-format sanitizers (PDF/DOCX/XLSX/TXT/email/transcript/image) that build
  NEW artifacts + independent residual scan; claim-fact fidelity; fail-closed on unverified formats.
- **M4 Browser + approved channels** — trusted capture before page access; fail-closed egress gate
  with network capture; approved provider/agent/connector adapters + local-only sources; restrict
  unsupported paths. End-to-end synthetic tests against a local sink, then approved included provider use.
- **M5 Packaging + admin** — native signed Windows + macOS installers (or explicit signing blockers),
  clean-device tests, managed Chrome extension + Google Admin policy bundle, control plane/health,
  offboarding/rollback, portable branding/tenant config, docs.
- **M6 Independent verification** — regression/integration/UI/security-adversarial/egress/perf/
  supply-chain/clean-machine/pilot-readiness; 3 independent model reviews if available else independent
  contexts + deterministic tests (disclose weaker independence); repair + rerun.
- **M7 Final delivery** — packages + personal install experience + admin kit + source + evidence pack +
  commercialization pack + SBOM/licensing; one consolidated owner approval packet; honest conditional
  release disposition for anything blocked.

## Acceptance tracker
Full gate list A01–A28 + minimum release conditions live in `Prompt.md` / handoff `ACCEPTANCE_MATRIX.md`.
Per-gate PASS/FAIL/BLOCKED/N-A with evidence is tracked in Documentation.md as gates close. All OPEN now
except A01 (baseline verified + reproduced — PASS).

## Next work (immediate)
1. M1 architecture challenge: pin + source-audit candidate upstreams (delegate big-read/research to the
   cheap Ollama/subagent lane, not the main thread), score against requirements + threat model, write ADRs.
2. Stand up labeled synthetic holdout corpus generator (feeds M2 detector eval + M1 benchmarks).
