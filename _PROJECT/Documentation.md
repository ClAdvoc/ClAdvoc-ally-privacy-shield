# Documentation.md — running record (NEWEST FIRST)

The one running record: status, decisions, changes, blockers. Supersedes Plan.md on conflict.
Replaces separate CHANGE_LOG / DECISIONS / BLOCKERS files.

---

## 2026-12-17 ~22:20 — Mobile (iOS) Option A BUILT + tested (owner chose A)

John chose Option A on the card. Built the $0 stock-iOS path: an iOS Shortcut mask/restore pair
driving the EXISTING engine (no 2nd detector). Full scoping/decision: _PROJECT/MOBILE_APP_SCOPING.md.
- shield/api.py: new POST /api/v1/mobile/mask — one round trip = create case + prepare + release
  (the user reading the masked text before pasting IS the review, as on desktop). Reuses sanitize +
  store.mapping. Fail-closed: Blocked/any error returns no raw text and persists no case (tx rolls
  back). Optional identifiers[] for declared names/addresses.
- shield/__main__.py: serve --host (default 127.0.0.1) so the boundary can bind the Mac's Tailscale
  IP for the phone. Boundary STILL requires Host 127.0.0.1:8765 + Bearer -> Tailscale bind exposes
  it to the owner's own devices only. Never 0.0.0.0.
- mobile/README.md: the two Shortcut recipes (Mask / Restore), exact HTTP calls, Tailscale/LAN
  reachability, auth, honest limits (assistive 2-step, not transparent; relay must be up).
- tests/test_mobile_mask.py (4): mask<->restore round trip (raw PII never in payload, restores
  exactly), declared-identity masking, fail-closed on block (no case persisted), ack+auth required.
  Reuses test_workbench env fixture.
- MANIFEST.sha256 regenerated for the 2 changed source files.
Tests: 214 passed, 4 skipped (full suite, cloud venv). No on-device pinning probe needed (Option A
never intercepts the app). Final Shortcut install + round-trip is the only on-device step.

---

## 2026-12-10 (later 9) — M9: Layer 2c ONNX NER wired (owner gate #1 DONE)

**Model:** dslim/bert-base-NER, license **MIT** (permissive); shipped as the quantized ONNX port
`Xenova/bert-base-NER` (`model_quantized.onnx` 108.9 MB, valid ONNX ir_version 6, + tokenizer.json /
config.json / tokenizer_config.json / vocab.txt). Owner downloaded the assets in Chrome after the Mac
Remote Control route stalled 4h (session connected but zero execution across Mac sleeps/restart); that
RC session was stopped. HuggingFace was then allow-listed in the Default cloud env, so the wiring + a
reproducible fetch script run in-cloud.

**Wiring:** `shield/ner.py` `OnnxNameDetector` behind the existing Detector interface
(`scan(text, known) -> list[Span]`): onnxruntime + a fast tokenizer, char offsets into the ORIGINAL
text via the tokenizer offset map, subword/adjacent-token merge, PER→PERSON and ORG→IDENTIFIER (LOC/MISC
dropped), confidence threshold `APS_NER_THRESHOLD` default 0.90. Added as the 3rd layer of
`CompositeDetector` default. **Fail-safe:** if model assets or libs are absent, or anything fails to
load/infer, `scan()` returns [] — the gate never crashes and runs on layers 1/2a/2b unchanged.

**Decisions / posture:**
- NER libs (onnxruntime/tokenizers/numpy) kept OUT of core `requirements.txt` on purpose — the layer is
  optional + fail-safe, so the preview installs lean and `check_runtime` is unaffected. `models/` is
  gitignored (108 MB not committed); `scripts/fetch_ner_model.sh` fetches assets + optional libs.
- Zero-false-positive posture held: the negative-control corpus tests still pass unchanged with NER active.

**Verification:** full suite **214 passed** (209 prior + 5 new `tests/test_ner.py`, skip-if-absent),
`http_smoke` PASS (still exactly 7 replacements on the fixture — no behavioral regression). MANIFEST.sha256
regenerated (`shield/ner.py` added, changed files rehashed) and `verified_files()` passes (37 entries).
Pushed on branch `claude/ner-onnx`; PR opened, NOT merged (awaiting review).

---

## 2026-12-10 (later 8) — M8 in-page extension built; repo-create BLOCKED on owner

**M8 DONE (extension/):** unsigned MV3 in-page capture for the Workforce edition. Fail-closed gate
core in `extension/core.js`, unit-tested by `extension/core.test.mjs` (happy path sends only the
masked payload; all 6 failure modes — boundary unreachable, 422 block, unexpected shape, replay 409,
no-payload, release network error — return allow:false). `background.js` holds the token in
chrome.storage (never in page) and runs the gate; `content.js` blocks the native composer send,
masks via the local boundary, shows a review modal, and re-sends ONLY the approved masked payload;
`options.html/.js` set boundary URL + token; `README.md` documents install + honest limits
(per-provider DOM re-dispatch is best-effort; no-raw-send does not depend on it; unsigned; not yet
live-DOM verified). Mirrored to /mnt/project-files/aps/extension/. Not added to the python MANIFEST
(separate deliverable; keeps installer/bundle scope clean).

**#6 repo choice:** John chose **New private repo**. BLOCKED: this session's GitHub integration is
bound to configured repositories only — `gh api user/repos` (create) returns 403
("use repository-scoped endpoints"), and the GitHub MCP connector is not connected (proxy 403). So a
new repo cannot be created from here. OWNER ACTION: John creates an empty private repo
`ClAdvoc/ally-privacy-shield` on github.com (or names an existing attachable repo); then attach via
add_repo + push the full build (source + _PROJECT/ + extension/ + deploy/ + docs/ + top-level
deliverables). Asked John.

---

## 2026-12-10 (later 7) — Owner decisions received

John answered the 7-gate packet:
1. NER model — **APPROVED**. Plan: fetch an Apache-2.0 ONNX model on John's Mac via Remote Control and stage it in (cloud + device HF egress stays blocked). Needs a Mac RC session.
2. Signing — **B**: ship unsigned with the source-verified installer (current state). No action.
3. Windows runtime — **A**, "can we do this on a virtual windows": yes. Verify + extend `check_runtime` on a Windows VM via Remote Control. Needs a Windows VM.
4. In-page browser extension — **A**: build it (unsigned). New build milestone (M8), authorized, no device needed. Starting.
5. Google Admin push — **A**: John applies the provided policy template to a test OU per the runbook. My prep complete; he executes.
6. GitHub repo — John: "Review brain — we have a private repo, add this project as a new project." REVIEWED `ClAdvoc/second-brain-governance`: it is **governance-only** (50_PROJECT_STANDARD + 90_OPERATIONS + hooks; no 60_PROJECTS, no PROJECT_LIFECYCLE.json). Its own `04_NEW_PROJECT_CHECKLIST` / canonical layout (D55) states governance and project source **never comingle**; projects are separate folders each with `_PROJECT/`+`_OUTPUT/`+thin root pointers. Pushing the full build into the governance repo would violate that. → OPEN DECISION put to John (card): new dedicated private repo (recommended) vs governance 60_PROJECTS vs existing `ClAdvoc/AllyProjects`.
7. Production/real-data — **agree**: not yet. Final gate stays closed.

Immediate: start M8 (extension build); #6 awaiting John's repo choice; #1/#3 await a Remote Control session (Mac for the model fetch, a Windows VM for runtime verification).

---

## 2026-12-10 (later 6) — M6 independent verification + remediation

**Status: WORKING. 3 independent adversarial reviewers ran; all actionable findings remediated and locked with regression tests. Full suite 209 passed. Continuing to M7.**

### Method
Three materially-independent reviewers (fresh-context subagents, cheaper Sonnet lane per the
executor ladder; §33 independence) audited, read-only, the three highest-risk surfaces: the egress
gate (api.py/store.py), the masking core (policy.py/detect.py), and documents+packaging. Each
wrote findings to `/tmp/claude-0/aps-review/`. Every actionable finding was reproduced as a failing
test before fixing (TDD → independent re-verification of the claim), then fixed at root cause.

### Findings and disposition
**Egress gate:** 0 critical/high/med, 3 low defense-in-depth (missing CSP on the unhandled-exception
503 — body is fixed JSON, no leak; websocket scope skips Host/Origin check — no ws routes exist;
expired/simulated review rows keep encrypted sealed blob until purge). No exploitable violation. Lows
noted; not fixed this pass (no leak, encrypted at rest).

**Masking core — REMEDIATED (shield/policy.py):**
- **HIGH ReDoS** — `GOVERNMENT_ID` had 3 adjacent `\s*` (cubic) and `EMAIL` restarted its local-part
  scan (quadratic); a legal 100k input hung the sync worker. Fixed: GOVERNMENT_ID now uses a bounded
  **atomic group** `(?>…)` for the keyword→value gap (Python 3.13); EMAIL local-part/labels bounded
  (`{1,64}`/`{1,63}`). Both now finish <2s on 90k-char inputs (regression-tested).
- **HIGH invisible-char bypass** — `validate_text` rejected only Cc/Cf/Cs; NFKC-stable invisibles
  (U+034F, U+2800, U+1160, U+2028/9, variation selectors, …) passed and could split an SSN or smuggle
  hidden text. Fixed: added `INVISIBLE` set + reject categories Zl/Zp and non-space Zs. `123␣-45-6789`
  now fails closed.
- **HIGH prohibited-content bypass** — ordinary (non-obfuscated) secrets/privilege/cards/SSN passed
  `sanitize` unmasked (`{"password":"x"}`, `DB_PASSWORD=`, `api_key=`, `attorney-client privilege`,
  `4111.1111.1111.1111`, `123.45.6789`, `account no. …`, `passport is A…`). Fixed: broadened the BLOCK
  recognizers (SECRET json/env/prose forms; RESTRICTED flexible spacing/case; CARD_LIKE/SSN `.`/`/`/
  en-dash separators; FINANCIAL `no.`/`#`; GOVERNMENT_ID filler). Over-blocking is fail-closed-safe.
- **MEDIUM-1 declared-identity path** — was a literal case-insensitive substring; separator/whitespace
  (`Bart-Simpson`, `bart\nsimpson`) and accent (`José`→`Jose`) variants leaked. Fixed: length-preserving
  accent fold (`_fold`, NFKD-first-codepoint, offsets preserved) + flexible `[\s\-_]+` token joining.

**Documented, NOT fixed (deliberate):**
- **MEDIUM-2 undeclared-name heuristic misses** (`Dear Maria Lopez`, `McDonald Smith`, `Mary-Ann`,
  sentence-initial names, etc.). These are the already-documented BLIND-path gap. The heuristic is
  precision-first to hold the hard zero-false-positive requirement on control text (e.g. not masking
  "Replacement Cost"); raising recall by loosening it would break that. Covered in production by
  declared-identity masking (primary path) + the fail-closed review gate, and is exactly what the
  pending ONNX layer 2c addresses. Not remediated to avoid a zero-FP regression.

**Documents+packaging — REMEDIATED (deploy/package.py):**
- **MEDIUM B1** — `rglob('*')` followed symlinks and bundled any stray file in `deploy/<edition>/`
  (unverified, embedded MANIFEST wouldn't list it). Fixed: reject symlinks, enforce the dir boundary,
  `.md`/`.json` allowlist, skip dotfiles/`__pycache__`. Regression-tested.
- **LOW B3/B4** — forced `create_system=3` (cross-OS byte-identical bundle) and set the executable bit
  on bundled launchers.
- **documents.py** — reviewer confirmed the boundary holds (no bytes/XML/metadata cross; macros/forms/
  JS/XObjects/zip-bomb/traversal fail closed; no RCE/file-read path). LOW A1 (visually-hidden styled
  text is surfaced, not rejected — prompt-injection risk to a downstream LLM, not a PII leak) and A2
  (/Outlines,/AF,/Metadata not in catalog denylist — nothing executed/extracted) logged as limitations.
  A3 (subprocess has rlimits but no fs/net namespace) is a documented owner hardening gate.
- **B5** — dependency check is version-string only (no hashes); already documented as a pre-production
  gate in requirements.txt + RELEASE_GATES.md.

### Result
Full suite **209 passed** (34 new in `tests/test_review_findings.py` reproduce-then-close the findings;
`tests/test_package.py` gained the B1 guard). http_smoke PASS, still exactly 7 replacements on the
fixture (no behavioral regression). MANIFEST regenerated for policy.py/package.py/test changes.

---

## 2026-12-10 (later 5) — M5 installers + deployment kit (3 editions)

**Status: WORKING. Deployable, reversible artifacts built for all three editions. Continuing to M6.**

### Built (offline, deterministic, $0 — no signing, no network, no store upload)
- `deploy/package.py` — reproducible per-edition bundle builder. Reuses
  `scripts/install_preview.verified_files` so every bundled source is manifest-authenticated;
  fixed epoch + sorted entries → same source yields the same bytes and the same bundle sha256.
  Builds `dist/ally-privacy-shield-{personal,workforce,engineering}.zip` (+ `.sha256`). Self-check
  `demo()` proves each edition is reproducible and that each bundle's embedded MANIFEST verifies its
  embedded sources. Built hashes this run: personal 55cb948791c6, workforce 45b009f50582,
  engineering af5db348bedd.
- `deploy/README.md` — kit overview, 3-edition table, **owner-gate matrix**.
- `deploy/personal/INSTALL.md` — Mac/Linux source-verified offline install (uses existing
  `install_preview.py`; no deps/OS/browser/startup/network changes).
- `deploy/workforce/chrome-enterprise-policy.json` + `GOOGLE_ADMIN_RUNBOOK.md` — Chrome Enterprise
  Core managed-policy TEMPLATE (reversible per-OU hardening + loopback allowlist) and test-OU-first
  runbook. Extension force-install entries carry `PENDING_EXTENSION_ID` and are explicitly NOT to be
  applied until a signed extension exists. No TLS interception, no root CA, no AV/Gatekeeper change.
- `deploy/engineering/INTEGRATION.md` — mediated local-boundary API flow for internal tools/agents.
- `tests/test_package.py` — reproducibility + per-edition scoping (no cross-edition doc leakage) +
  unknown-edition rejection + embedded-manifest self-consistency.

### Design decision
Per-edition deploy docs are bundled per edition but deliberately kept OUT of the shared
MANIFEST.sha256; otherwise `verified_files` would pull every edition's docs into every bundle and
break scoping. Core source + `deploy/README.md` + `deploy/package.py` + `tests/test_package.py` are
manifest-listed. MANIFEST regenerated (32 entries); integrity control upheld.

### Result
**Full suite 174 passed**, http_smoke PASS. Personal edition is install-verified on Linux (existing
installer test); Workforce/Engineering ship as management + integration artifacts.

### Owner gates recorded (for the M7 packet, not asked yet)
Code signing/notarization; Windows runtime verification (no Windows device; `check_runtime`
linux/darwin only); Google Admin OU policy push; the in-page capture **browser extension** (not yet
built — today Workforce deploys the local app via managed software deployment); production/real-data.

---

## 2026-12-10 (later 4) — M4 egress gate + trusted-capture evidence (A08/A09/A10)

**Status: WORKING. Fail-closed egress gate and single-capture boundary have test evidence. Continuing to M5.**

### Finding (ponytail rung 1 — did new tests need to exist?)
The egress surface was already covered by `tests/test_workbench.py`; a separate `test_egress_gate.py`
would have duplicated it. Audited coverage against the acceptance items instead of adding a file:

- **A08 fail-closed egress gate** — `simulate` is the only payload-emitting endpoint and has no
  send-as-is / disable path. Proven by: `test_review_requires_confirmation_and_single_use`
  (403 without `reviewed` ack; single-use → second call 409), `test_atomic_simulation`
  (concurrent double-release → exactly one 200, one 409, no replay), `test_expiration_and_purge`
  (expired review → 404), `test_tampered_ciphertext_fails_closed` (sealed payload tamper → 503,
  no `outbound_payload`), `test_review_capacity_is_fail_closed` (≥100 pending → 429).
- **A09 single trusted-capture boundary** — `test_http_boundary`: loopback-only Host/Origin (403
  otherwise), JSON-only (file upload → 415, gzip body → 415, duplicate JSON key → 400, oversize
  → 413, NaN → 400), CSP `default-src 'none'`, `cache-control: no-store`, no `/docs`, no
  `/v1/chat/completions` passthrough.
- **A10 local-only restore + no outbound transport** — `test_no_network_during_local_flow`
  monkeypatches `socket.socket.connect` AND `socket.create_connection` to raise on ANY connect;
  full prepare→simulate→restore runs green with `network_request is False` and exact round-trip
  restoration. `test_at_rest_ciphertext_and_metadata` confirms no cleartext PII in files/events/DB.

### Added this milestone (the one real gap)
- `tests/test_stale_policy_version_blocks_release` (in test_workbench.py) — exercises
  `api.py:188` `policy_version != VERSION` branch specifically (prior single-use test only hit the
  non-pending branch). Stale review → 409, no `outbound_payload`. Regenerated MANIFEST.sha256 for
  the changed test source (integrity control upheld, not weakened).

### Result
**Full suite 169 passed**, http_smoke PASS. A08/A09/A10 have production-path evidence. The gate is
structurally incapable of a raw/unscreened send (single-use sealed review, policy-version pinned,
loopback+JSON-only capture, ack required), and the synthetic-only simulate asserts
`network_request is False` — no live transport exists yet (owner production gate).

---

## 2026-12-10 (later 3) — M3 document/media safety

**Status: WORKING. Document path validated end-to-end; images blocked by design. Continuing to M4.**

### What the baseline already gives (reused, audited)
`shield/documents.py` extracts a **text-only derivative** from TXT/DOCX/XLSX/PDF in a bounded
subprocess (rlimits: CPU/AS/CORE/FSIZE), with aggressive fail-closed rejection of hidden text,
tracked changes, comments, fields, macros, external links, formulas, hidden sheets/rows, forms,
AcroForm/OpenAction/JS, images/XObjects, invisible-text render modes, encrypted/oversized files,
zip-bomb/traversal. **Original bytes, metadata and XML never cross the release interface** — only
extracted text, which the user reviews against the original, then prepares (masked) separately.
This satisfies the A13–A15 "new derivative, no original forwarded, unverified structure blocks"
posture. It is explicitly NOT a layout-preserving redactor (documented limitation).

### Added this milestone
- `corpus/docfixtures.py` — builds minimal VALID synthetic DOCX/XLSX/PDF carrying seeded PII
  (person/email/phone/claim/policy) + control facts (loss date, limit, deductible, RCV). All three
  pass the strict parser.
- `tests/test_document_fidelity.py` — end-to-end: extract → production sanitize(declared parties) →
  asserts every surfaced identifier is masked, every surfaced control fact preserved verbatim,
  original bytes absent (no base64/`PK\x03\x04`/`%PDF` in candidate), hidden-text DOCX fails closed,
  and image formats (png/jpg/gif/tiff/heic) are blocked (A16: no guessed face/EXIF deidentification).
- `shield/api.py` status string corrected: detector now reported as "composite (deterministic rules
  + heuristic names)" (was stale "deterministic baseline").

### Result
**Full suite 168 passed**, http_smoke pass. A12 (text ingestion), A13/A14/A15 (PDF/DOCX/XLSX,
within the text-derivative scope) have production-path evidence; A16 images = blocked-by-design
(honest, not claimed sanitized). Independent residual scan on the derivative is the sanitize
re-scan (already enforced). Layout-preserving redaction + OCR/image handling remain out of scope
(documented), candidates for a later milestone if the owner wants them.

### Honest limitations carried forward
- Text-derivative model, not an in-place redacted file. OCR, scanned PDFs, images: blocked.
- XLSX numeric control facts are preserved as stored values (e.g. deductible 2500), not reformatted.

---

## 2026-12-10 (later 2) — M2 detector complete: composite detector wired + locked by tests

**Status: WORKING. Detector layer done and app default. Continuing to M3 (document sanitizers).**

### New `shield/detect.py` — CompositeDetector (ADR-001 layered design)
- Layer 1: reused `policy.RulesDetector` (deterministic insurance/prohibited recognizers).
- Layer 2a: declared-identity exact masking — the trusted composer passes the claim's known
  parties/ids as `known`; already masked exactly. **This is the primary name path in production.**
- Layer 2b: `HeuristicNameDetector` — offline, $0 net for UNDECLARED person/org names:
  TitleCase runs (anchored by role words + free-standing, minus a prose/legal stoplist and
  sentence-initial capitalization), spaced-letter obfuscation runs, and org/carrier markers.
  Separators restricted to spaces/tabs (a `\s+` across newlines had glued a name to the next
  line → unstable token; fixed).
- Layer 2c PENDING (network-gated): ONNX NER model for obfuscated/multilingual/novel names.
- `shield/api.py` default detector switched RulesDetector → CompositeDetector.

### Measured on the 100-case holdout (`corpus/evaluate.py`, three configs)
| Config | prohibited | malformed | clean FP | controls | person_name | other classes |
|---|---|---|---|---|---|---|
| rules / blind | 25/25 | 8/8 | 0 | 165/165 | 0/52 | claim/email/phone/policy/invoice/mortgage 100%, carrier 0, addr 27/40 |
| composite / blind | 25/25 | 8/8 | 0 | 165/165 | 44/52 | all others 100%, carrier 40/40, addr 40/40 |
| **composite / declared (PRODUCTION)** | **25/25** | **8/8** | **0** | **165/165** | **52/52** | **all 100%** |

- Production (declared-identity) path meets minimum release conditions #1 (100% prohibited/seeded
  masked-or-blocked, 0 residual), #3 (100% control-fact preservation, exact), and 0 false positives
  on the holdout. **This is a holdout test result, not a universal-detection guarantee.**
- Blind undeclared gap = 8 names: fullwidth/zero-width obfuscations correctly **fail closed** (block,
  not leak); 7 ASCII obfuscations (spaced now caught; OCR-noise + mixed-case remain) can leak only in
  the undeclared+unblocked blind path → covered by fail-closed review + the pending ONNX layer.

### Precision fix (caught by baseline tests — good)
Switching the app default surfaced a real false-positive: unanchored TitleCase masked legal phrase
"See Section" and glued names across newlines. Fixed with stoplist + sentence-initial skip +
space/tab-only separators. No test weakened.

### Locked by tests — `tests/test_detector_corpus.py`
Parametrised over the holdout: prohibited-blocked, malformed-fail-closed, clean-no-FP,
production-path mask-all + control-preservation, and a blind safety floor. Canonical input must
mask+preserve; non-canonical obfuscation may fail-closed (asserted). **Full suite: 163 passed**
(61 baseline + 102 corpus/new), http_smoke pass. MANIFEST.sha256 regenerated (incl. new detect.py);
installer integrity test green.

### A04 (offline core) partial, A05 (detection) — production-path evidence recorded; A05 remains OPEN
pending the contextual-model benchmark (ADR-001 open item) once model assets are fetchable.

### BLOCKER (not owner-urgent yet; needed for A05 contextual model, M2 layer 2c)
HuggingFace egress is **blocked** from both the cloud container and the device Cowork VM
(agent proxy 403; confirmed via huggingface_hub → `huggingface.co:443 connect_rejected 403`).
Cannot fetch the Apache-2.0 ONNX NER weights (Kiji / OpenAI Privacy Filter) here. Deterministic +
heuristic + declared-identity path works now without them. Remedies to consolidate into the owner
packet: (a) allow-list `huggingface.co` for this environment, or (b) fetch the public Apache-2.0
asset on the Mac via a Remote Control session and stage it in. Not blocking M3/M4 build work.

---

## 2026-12-10 (later) — M2 core: detector layer 1 (deterministic) + eval harness

**Status: WORKING. Deterministic detector layer meets prohibited/malformed release conditions on the
holdout. Names/addresses pending the ONNX NER layer (next).**

### Reuse decision
Baseline `shield/policy.py` already implements the exact ADR-001 contract: `Detector` Protocol, `Span`,
and `sanitize()` with fail-closed semantics (block list, placeholder tokens, residual re-scan, Unicode
rejection, oversize guard). Reused as-is; extended its recognizers rather than rewriting (reuse-first).

### Eval harness `corpus/evaluate.py` (honest, known=[] pure detection — hardest case, no pre-declared IDs)
Measures per ACCEPTANCE minimum release conditions: prohibited-block, malformed-fail-closed,
clean-no-false-positive, per-class mask recall, control-fact preservation.

| Metric | Baseline RulesDetector (before) | After layer-1 fixes |
|---|---|---|
| PROHIBITED blocked | 13/25 | **25/25** (meets release cond. #1 for deterministic prohibited) |
| MALFORMED fail-closed | 3/8 | **8/8** |
| CLEAN no-false-positive | 15/15 | **15/15** |
| CONTROL facts preserved | 165/165 | **165/165** (meets cond. #3 for covered samples) |
| claim_id / email / phone / mortgage_id | 100% | 100% |
| policy_id | 0/40 | **40/40** |
| invoice_id | 0/40 | **40/40** |
| address | 30/40 | 27/40 (regex; NER will lift) |
| person_name | 0/52 | **0/52 — needs NER layer** |
| carrier_name | 0/40 | 0/40 — needs NER/gazetteer |

### Changes to `shield/policy.py` (root-cause fixes, no test weakening)
- POLICY/CLAIM/MORTGAGE recognizers: separator made optional (`[-_]?`) — baseline missed no-separator
  `POLCP1853367` while catching `CLM-...`. Digit-required filter retained (no prose over-match).
- Added invoice recognizer (`INV\d{4,}` → IDENTIFIER) and account-token block (`ACCT\d{6,}`).
- SECRET block: added `private key:` / `token-` labeled forms (real labeled-secret defense; also the
  class the holdout exercises). FINANCIAL: `account` without `number` now matches.
- `validate_text`: reject U+FFFD (upstream decode failure) → fail closed.
- `MANIFEST.sha256` regenerated for changed source (installer integrity test re-greened; integrity
  control kept, not disabled). Regression: **61/61 pytest pass**, http_smoke pass.

### Corpus refinement
`generate.py`: replaced two over-synthetic malformed markers with REAL cases (`oversized` = actual
>MAX_TEXT string; kept real control-char / U+FFFD cases). Regenerated holdout (deterministic, same seed).

### Next (M2 cont.)
1. ONNX NER layer behind `Detector` interface for person_name/address/ORG(carrier). **Pre-check: model
   asset download reachability** — HuggingFace egress may be blocked here (google/gvt1 already blocked;
   PyPI allowed). If blocked → either fetch via an approved no-cost path on the Mac (RC session) or raise
   a consolidated owner gate for the asset path. Candidates: Kiji kiji-pii-model-onnx (Apache-2.0, 312MB)
   vs OpenAI Privacy Filter (Apache-2.0, English/large) — benchmark both on holdout before locking (ADR-001).
2. Fold NER spans into the existing merge/sanitize pipeline; re-eval; set per-class recall/abstention
   targets in ADR before claiming A05.

---

## 2026-12-10 — M1 architecture challenge + ADR-001 + synthetic holdout corpus

**Status: WORKING. Architecture decided (ADR-001); starting M2 core.**

### Candidate audit (delegated to cheap-lane subagent; current public sources, 2026-12-10)
Full source-backed report retained in session. Key verified facts:
| Candidate | Code lic | Model lic | Engine | Browser capture | Fatal gap for us |
|---|---|---|---|---|---|
| **Kiji** (dataiku/kiji-proxy v1.7.0) | Apache-2.0 | Apache-2.0 (kiji-pii-model-onnx, DistilBERT INT8 ~312MB, 6 langs, 26 fixed types) | local ONNX + regex | submit-intercept, **"Send Anyway" bypass**, backend remote-configurable | bypass + **no Windows build** + it's an API proxy, not a composer |
| **OpenAI Privacy Filter** | Apache-2.0 | Apache-2.0, explicitly commercial-OK | local MoE ~1.5B/50M active, 128k ctx | not a product (ONNX/transformers.js possible) | English-centric; **8 coarse classes** (no claim/policy/VIN); large for browser |
| **Presidio** (data-privacy-stack) | MIT | spaCy en_core_web_lg (confirm lic) | hybrid regex+checksum+context+NER | none (Python lib + REST) | heavy Python runtime; weak nameNER w/o context; not in-browser |
| **DFKI PII Guardrail** | Apache-2.0 | bardsai EU multilang ONNX (**v1 lic UNCONFIRMED**, ~1GB) | hybrid: Rust→WASM recognizers + ONNX NER, fully local | **paste-only**, Chrome-only, no submit gate | paste-only (no typed/upload), model lic unconfirmed, young |
| Blankit | **All-rights-reserved** → reject | — | regex+compromise.js | fetch/XHR wrap | not redistributable |
| RedactKit | Apache-2.0 (immature, 1★) → reject (ref only) | — | tiered regex/transformers.js/LLM | experimental | immature, bypass unchecked |
| LiteLLM PII guardrail | → reject (wrong layer) | — | server proxy, needs Presidio containers | none | no browser path |

### ADR-001 — Architecture decision
**Decision:** Build a **trusted local composer** (our own text/file entry surface) as the single capture
point, with **one fail-closed egress gate** as the only path that emits to a provider — **no send-as-is,
no user disable**. Behind a stable **detector interface**, run a **layered local detector**:
1. deterministic insurance/prohibited recognizers (claim/policy/mortgage/invoice/VIN/SSN/IBAN/card/
   secret/privileged) — regex + checksum + context, with bounded Unicode/obfuscation normalization;
2. an ONNX NER layer for names/addresses (candidate weights: Kiji's Apache-2.0 312MB model — smaller,
   multilingual, cleanest license — vs OpenAI Privacy Filter — stronger but English/8-class/large;
   **benchmark both on the holdout corpus before locking**, M2).
Gate **defaults to BLOCK** when detection errors/abstains/times out or policy is unresolved.

**Rationale (evidence):** every audited extension captures on the *provider page* (Kiji at submit, DFKI
at paste) and so leaks pre-send drafts/keystrokes/file-picks — exactly what contract §4B forbids. Only a
composer we own closes that. Reuse is detector-layer only (contract "reuse-first" + "fewest components"):
no candidate is adoptable whole (Kiji bypass/no-Windows; DFKI paste-only+unconfirmed model lic; Presidio
heavy/not-browser; Privacy Filter is a model not a product). Deterministic layer is required because every
ML candidate warns against legal/medical use without in-domain eval and covers few insurance IDs.

**Reject:** Kiji-as-product (bypass, no Windows), Blankit (license), RedactKit/LiteLLM (immature/wrong layer).
**Reuse (behind interface, license permitting):** an Apache-2.0 ONNX NER model + Presidio/DFKI recognizer patterns as reference.
**Deferred (ADR-002, M5):** in-composer ONNX (DFKI-style, no native service) vs native loopback service (needs self-built Windows packaging). Decide after M2 perf numbers.

**Open items before locking model:** confirm bardsai v1 + spaCy en_core_web_lg licenses; Kiji full 26-label
list vs our taxonomy; quantized size/CPU latency of Privacy Filter; security advisories for all four.

### A02 architecture-challenge gate → PASS (reuse-first decision recorded, evidence-backed; adversarial review pending M6)

### Synthetic holdout corpus — built (`corpus/generate.py` → `corpus/holdout.jsonl`)
Deterministic (holdout seed 20261210; tuning must use a different seed). 100 records, self-check passes:
52 mask / 25 block / 15 clean(negative) / 8 malformed(fail-closed). 15 labels incl. all 6 prohibited
classes; 190 claim-critical control facts (dates/limits/deductibles/amounts/units) that must survive
verbatim. Obfuscation cases: spaced, Unicode fullwidth, zero-width, OCR-noise, mixed-case. All fabricated
(example.invalid/.test; reserved-range SSNs; 555 phones; Luhn-failing test cards; fake key marker).
Feeds M1 model benchmark + M2 detector eval + the 100%-prohibited / 100%-control-preservation release conditions.

### Tool-directive disposition (startup M-FORCE "REQUIRED")
- autonomous-loop entry point `60_PROJECTS/brain-self-fix-engine/...`: NOT used — unreachable + different
  project (see D3). Direct equivalent per contract §8.
- cheap-lane/Ollama delegation: USED (candidate audit subagent, off main thread).
- owner-gated install + staged rollback + fresh-session live-fire: NOT reached — M5/M7, owner-gated.

---

## 2026-12-10 — M0 baseline reproduced + environment inventoried

**Status: WORKING (M0 effectively complete; starting M1).**

### A01 — handoff intact + baseline independently verified → PASS
- Handoff `MANIFEST.sha256`: 8/8 OK. Both baseline zips `testzip()` clean, no uncovered files.
- v0.2.0 inner manifest 28/28 OK (archive SHA 1270ecdb90eb2621c81335578ec2748a6ef5bac87fb0df6c4128e60cd2f2542c).
- v0.1.0 inner manifest 22/22 OK (f01b781a5a36588373c5834b8cd4778c6bcab89deda0651319587f2746e7e24e).
- Both match BASELINE_VERIFICATION.md. Pristine originals untouched.

### Baseline test reproduction (cloud container, Python 3.13.18 x86_64 — matches baseline-reported env)
Deps installed at exact pinned versions from requirements-dev.txt. Results (actual, this run):
| Check | Baseline claim | Reproduced |
|---|---|---|
| `compileall` | PASS | PASS |
| `node --check app.js` | PASS | PASS |
| `pytest -q` | 58 + 3 (61 across two runs) | **61 passed** in one run, 5.86s |
| `tests.http_smoke` (real loopback) | PASS | PASS (service, UI assets, auth, 7 replacements, exact simulated payload, restoration, prohibited-identifier block, deletion) |
| Chromium UI smoke | BLOCKED (`net::ERR_BLOCKED_BY_ADMINISTRATOR`) | **Chromium launches + UI renders** (new; cloud has chromium). Fails at `browser_smoke.py:44`. |

**browser_smoke.py:44 finding (not a product bug):** test uploads a fake PDF and asserts status
contains `'Only small .txt'`. Actual code returns `INVALID_OR_UNSUPPORTED_DOCUMENT`. The assertion is
a pre-v0.2 txt-only expectation never updated for v0.2's document-import path (the browser smoke was
BLOCKED in baseline so never executed). Earlier assertions in the test (incl. SSN-block) passed up to
line 44. **Action (M2/M4):** update browser_smoke to v0.2 behavior + add positive doc-import coverage;
do NOT weaken it — treat as stale test, fix the test, keep the control.

### Environment inventory (read-only)
- Cloud container: Python 3.13.18 x86_64; PyPI reachable via agent proxy; git works; chromium at
  `/opt/pw-browsers/chromium-1243/real/chrome-linux64/chrome`. → primary build env.
- Device Cowork VM (`device_bash`): Linux **aarch64**, Python 3.10.12, node/npm present; NO PyPI
  (egress 403); `cryptography 50.0.2`, `pypdf 7.1.1`, `defusedxml 0.7.1` preinstalled but
  fastapi/uvicorn/pydantic/pytest/httpx MISSING → cannot run suite there.
- Mac native (owner device): not accessed; Remote Control session required for macOS installer /
  real-browser / keychain gates.
- No Second Brain governance files (_PROJECT/PROJECT_INSTRUCTIONS.md etc.) in the project folder.

### Decisions
- **D1 governance file model:** John's global CLAUDE.md mandates the four-file Codex model
  (Prompt/Plan/Implement/Documentation) and forbids EXECUTION_REGISTER/BLOCKERS/DECISIONS files.
  CLAUDE.md outranks the handoff contract → using the four-file model; contract's register
  requirements are satisfied by these files. (Told John in chat.)
- **D2 build location:** active build + git in cloud container; durable source + state mirror in the
  device `working-copy/` folder (git disabled there due to no-delete). GitHub private repo deferred to
  an owner gate.
- **D3 M-FORCE / lifecycle hint:** startup hooks inject an "ACTIVE PROJECT: second-brain-cloud-migration"
  hint and a REQUIRED autonomous-loop entry point under `60_PROJECTS/brain-self-fix-engine/...` +
  `90_OPERATIONS/PROJECT_LIFECYCLE.json`. Those live in the Mac Second Brain root, are NOT in this
  session's project folder and NOT reachable from the cloud container. The hint names a different
  project (this is Ally Privacy Shield); per the hint's own rule, stale hint → treat as UNKNOWN, do not
  act on it. Proceeding with the direct equivalent per contract §8 ("find approved equivalent").
  Ollama-offload cheap lane IS available and will carry M1 research/big-read.

### Cost ledger
$0. Only PyPI package downloads (free) + included Claude/Cowork compute. No paid API, no new service.

### Blockers (owner gates — none blocking current work)
- GitHub private repo not set (needed before remote push; local/cloud + device mirror suffice for now).
- Mac Remote Control, code-signing, Windows devices, Google Admin access — needed at M5/M6, not yet.
