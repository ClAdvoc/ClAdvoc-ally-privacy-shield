# Ally AI Privacy Shield — architecture v0.2.0

Status: executable synthetic-only engineering preview; NOT cleared for production or live claims.
Constraint: zero new spend, no provider API calls, no deployment or system changes. This is a local engineering deliverable, not a claim of universal DLP.

## Product boundary

A local workbench receives text before it is placed in an AI provider's input box. It recognizes deterministic identifiers plus explicitly declared claim identities, applies a mandatory block/replace policy, stores reversible placeholders in an encrypted claim-scoped vault, shows a review, and simulates release to a named provider without making a network request. The user can restore placeholders in a pasted synthetic response locally. Plain UTF-8 .txt import is supported in the UI; original files, PDFs, DOCX, XLSX, pictures, archives, arbitrary tool calls and uploads are not approved. Copy/paste outside the workbench is NOT controlled. No API subscription is needed. This build does not attempt transparent proxying, TLS interception or remote deployment.

## Target architecture and delivered slice

```mermaid
flowchart TD
  U[Employee or local agent] --> W[Local trusted workbench / authenticated API]
  W --> P[Policy gate]
  P --> D[Detector interface: rules + known values]
  D --> V[(Encrypted scoped identity vault)]
  P --> R[Review exact candidate]
  R --> G[One-time simulated release]
  G --> S[Local synthetic sink: no external request]
  S --> L[Local restoration]
  P --> A[(Metadata-only audit)]
  K[Future pinned Kiji detector / browser and API adapters] -. after independent approval .-> P
  F[Restricted local document-to-text worker] --> P
  G -. future restricted egress gateway, disabled today .-> X[Approved AI providers]
```

Design is a modular monolith: FastAPI + Pydantic, vanilla HTML/CSS/JS, SQLite with transactions and foreign keys, cryptography AES-256-GCM, separate HMAC key. One process per workstation, loopback only, no CDN, no analytics. Separating policy, detector, storage, and API lets us retain the user experience while changing detector and transport. The user account is a scoped random bearer credential provisioned locally by an administrator, not a cloud identity. No admin role exists in the UI; local OS owner controls provisioning and key files. For actual workforce rollout use separate OS accounts/installation and keys per device; do not expose this API to the LAN. Local OS admin or malicious same-user process is outside the security boundary.

## Reuse decisions and evidence

- [Dataiku Kiji](https://github.com/dataiku/kiji-proxy) is the first upstream candidate. [Extension documentation](https://github.com/dataiku/kiji-proxy/blob/main/docs/06-chrome-extension.md) documents `/api/pii/check` and a bypass option; [privacy policy](https://github.com/dataiku/kiji-proxy/blob/main/chrome-extension/PRIVACY_POLICY.md) confirms the configurable backend and send-as-is. Exact response contract and pinned source were not available for verification here. Do not connect to a mutable or remote Kiji backend; prefer a pinned local detector adapter with structured spans, independent policy and no fallback. Existing source was not vendored, installed or executed; this MVP is an original, deliberately narrow policy layer and not a Kiji fork.
- [Presidio](https://github.com/data-privacy-stack/presidio) and [OpenAI Privacy Filter](https://github.com/openai/privacy-filter) are candidates for local NER after evaluation; neither is bundled, configured or claimed working. Names/addresses not explicitly declared or matched by the narrow rules may escape detection. Do not authorize real PII on this basis.
- [Chrome Enterprise Core](https://chromeenterprise.google/products/chrome-enterprise-core/) can manage extensions but cannot create an end-to-end DLP boundary by itself. Kiji docs note a store developer registration fee. No new registration or purchase; verify existing permitted private distribution or keep prototype local. Browser/endpoint/connector integrations are planned, not implemented.

## Security model

- Server binds 127.0.0.1 only. Explicit host/origin checks, bearer auth, no CORS, no public OpenAPI UI; JSON only and bounded request size. Browser credentials exist in JS memory, not localStorage; refresh requires sign-in. CSP, no-store, frame denial, no external resources; text rendered via textContent/value, never HTML insertion.
- Random 256-bit credentials stored as SHA-256 digests; high entropy makes password hashing unnecessary for these generated credentials. All claim and review queries are scoped to the authenticated principal. Claims have opaque IDs and no user-supplied labels. Restore rejects unknown or other-claim tokens. No generic proxy or arbitrary destination endpoint.
- Vault ciphertext uses AES-GCM with fresh nonces and AAD including user, case, record and purpose. Equality uses scoped keyed HMAC of exact values. Key file is local and private; no built-in OS keychain integration or centralized key rotation yet. SQLite does not provide whole-database encryption; IDs, timing and category metadata are visible. Encrypt host disk for eventual rollout. Deletion is logical, not guaranteed physical eradication from SSD, journal, backups or memory. No backup/restore or crash artifact assurance yet.
- Raw input is held in process memory; only encrypted mappings and encrypted review candidates are persisted. Logs must not include request bodies, PII or secrets; error messages are static. Rules and policy are compiled and versioned in code, not editable at runtime. If any detector/persistence operation errors, no release response is generated. Disallowed identifiers are blocked, not retained in the vault. Review holds exact candidate; no user-supplied replacement at release. Unknown/foreign placeholders in input are blocked. Human review is mandatory, but not proof of de-identification.
- Pseudonymization is not anonymization. No model or statistical detection in this build; deterministic regex, registered identity strings, and review only. Encoded, obfuscated, contextual, multilingual and indirect identities may be missed. No provider calls exist, even if a user confirms release. The workbench cannot prevent external manual submission or unrelated network access. Synthetic acknowledgement is not an ability to verify that a real record is fictional.

## Growth path and gates

1. Run this code on an isolated existing machine with synthetic fixtures; review runtime/dependency provenance, baseline rules and workflow. Preserve no-spend requirement.
2. Pin and audit Kiji source, model weights and dependencies; implement detector adapter without trusting its masking result or external transport; test detector availability, spans, false positives/negatives, identity collisions, logging and network isolation. Add Presidio only for measured gaps. No real records until passed.
3. Reuse the Kiji browser extension only after removing bypass and closing typed/paste/send/attachment failure paths. A safer interim workflow is the local workbench; force deployment is only one control. Restrict direct unsupported access using existing authorized management, not by silently installing certificates or new agents. Maintain supported site-version tests.
4. Add isolated file workers producing new clean artifacts from allowlisted structures; verify every output by independent parsing and OCR where necessary. Preserve policy language, chronology, page references, estimate values; reject all unsupported/unknown content. No original file forwarding. Image and OCR support must be independently approved.
5. Add explicit approved API routes (not a generic open proxy), separate transport process with credentials and no access to raw vault, egress allowlist and independent verification. Prefer existing OmniRoute/Kiji routing only where authorized. Existing chat subscriptions are not API entitlements. Maintain $0; if no authorized API capacity, do not enable. MCP and connectors must be mediated at the actual source, otherwise restricted. Never restore into cloud-side tools or contexts.
6. For team-wide scaling, keep raw data and vault on endpoint; optional signed policy distribution and aggregate health events only, no PII. Separate control plane, device identities, OS keychain, RBAC, signed builds, revocation and offboarding. If a central metadata service is justified, use existing approved capacity, PostgreSQL with tenant isolation and migrations; not necessary for endpoint MVP. Validate availability/failure behavior and recovery. No infrastructure changes authorized here.
7. Production gates: independent security review, dependency CVE/license/SBOM review, realistic synthetic claim fixtures, seeded detection 100% for deterministic classes, measured NER thresholds, exact numeric/legal control fidelity, bypass/packet capture tests, key management and backup/retention policy, endpoint and connector restriction validation, owner approval. Zero tested misses on fixtures is not a universal guarantee.

## Database

See `shield/schema.sql` (actual schema). Principal -> cases -> mappings and reviews; audit events scoped to principal and optional case. Compound foreign keys prevent cross-owner child records. Uniqueness on (case, kind, fingerprint) keeps stable tokens. Expiry and case deletion remove review and mapping records via cascade. Review state transitions pending -> simulated; expired reviews cannot be used. Schema v1 is created at setup, not automatically upgraded across future versions.

## API and UI

See `docs/API.md` for routes and payloads. UI is three steps: choose/create anonymous case, prepare/review candidate, simulate release and optionally restore synthetic AI reply. Health and case audit counts are visible. Blocked and unknown state yield no candidate for release. Use source text and a separate declared-identifiers input; no raw text is inserted on third-party pages by this app. All provider names are informational labels only.

## v0.2.0 extension

The authenticated local document import API accepts bounded TXT, simple PDF, DOCX and XLSX bytes and returns only an extracted text derivative from an isolated child process. It is not a layout-preserving sanitizer, a complete sandbox, or an interception layer. No original file forwarding, live AI requests, or unsupported document processing is implemented. The offline source-copy installer checks the manifest and the existing direct dependency versions, creates a private separate preview installation, and is verified on Linux only. See `RELEASE_GATES.md` for the production installation contract.
