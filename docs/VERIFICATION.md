# Verification record — 2026-12-08

## Release disposition: SYNTHETIC-ONLY ENGINEERING PREVIEW; NOT PRODUCTION APPROVED

This record describes observed tests, not a certificate or independently conducted penetration test. No real claims, client data, paid services, third-party AI calls, external telemetry, company systems or production configuration were used or modified. Only newly written source and packages already present in the isolated development environment were executed. No upstream Kiji, Presidio, or OpenAI Privacy Filter code/model was downloaded or run.

| Check | Observed result |
|---|---|
| Python compileall | PASS |
| JavaScript syntax (`node --check`) | PASS |
| Original regression suite and v0.2 document suite | 58 passed in combined run |
| Offline preview installer tests | 3 passed in separate run; total 61 tests across the two runs |
| Live loopback HTTP workflow | PASS: service startup, HTML/CSS/JS assets, auth, seven replacements, exact simulation, restoration, prohibited identifier blocking, deletion |
| Chromium UI smoke | BLOCKED: `net::ERR_BLOCKED_BY_ADMINISTRATOR` on loopback navigation; no interactive browser validation or screenshot completed |
| App-level external requests | No outbound provider transport exists; in-process test disables socket connects and completes local flow; not an independent network packet capture or proof of OS/browser isolation |
| Seeded synthetic identities | 7/7 replaced in golden fixture; restored text equals original; designated loss date, monetary values and coverage statement retained |
| Deterministic block cases | Seeded SSN, contiguous labeled SSN, financial/account, test credential, private-key marker, privileged marker, invalid text/control character, reserved token cases blocked |
| Authorization and mapping tests | Cross-principal and cross-claim access rejected; stable exact-kind/value token within case; unknown/malformed token rejected; expired/deleted/revoked scope inaccessible |
| Review failure tests | Review acknowledgment, strict body, single-use/concurrent simulation, capacity, corruption, detector exception, residual findings and invalid spans tested |
| Stored plaintext checks | Seeded identifiers absent from inspected local vault files and metadata event response for golden fixture; AES-GCM records present; not a forensic examination of memory, SSD, operating system logs or backups |
| Supply-chain review | Direct package versions captured; no full hash lock, SBOM, dependency license audit or current CVE scan; shared environment pip check reports an unrelated moviepy/Pillow mismatch |
| Production deployment | NOT PERFORMED |

## Required before actual use with protected information

1. Run and pass the browser smoke test on an authorized test endpoint. Validate UI race conditions, access-token handling, clipboard and input-service risk, browser policies, accessibility, and OS-specific behavior. Complete independent code/security review and remediation.
2. Pin and review the recommended Kiji source/model/license/dependencies and determine whether its actual detector contract can safely satisfy the policy interface. Add a local detector through the interface; do not rely on unaudited or cloud detection. Measure detection on broad fictional insurance scenarios with separately defined recall/precision and fidelity gates. This baseline is NOT a validated PII model.
3. Build and test separate egress enforcement. Prove every supported typed/paste/upload/agent/connector/API path is mediated and fails closed when service is absent or site changes. Disable unsupported paths through approved controls. Remove all browser override paths. No arbitrary destination/paid API traffic. Verify routing and policy via independent network capture; avoid new infrastructure or subscriptions.
4. Build format-specific sanitizers that reconstruct new files and independently scan for hidden PII. Validate PDF, DOCX, XLSX, OCR, images, archives and metadata separately. Block originals and any unsupported format. No claim of coverage until fixtures pass.
5. Validate OS keychain and key lifecycle, local admin isolation, device management, offboarding, signed policy and release distribution, encryption at rest, data retention, backup/recovery, monitoring and privacy-preserving audit integrity. No central raw-PII collection. Complete release approval with Ally owner and relevant reviewers.
6. Verify existing hardware, browser enrollment, subscription/API entitlements and administration. Any capacity shortfall is a blocker, not spending authorization.

## Decisions made for the MVP

- Local single-process modular monolith instead of microservices or a hosted SaaS. Local SQLite, not a cloud database. Existing FastAPI, Pydantic, Uvicorn and cryptography runtime; no JavaScript package build or CDN.
- Original narrow deterministic baseline to exercise the policy/review/vault contract without executing an unpinned upstream repository. Kiji reuse is the target integration, not an implemented dependency or verified fork.
- Synthetic-only workflow with no automatic or live external transmission. Mandatory review is required for simulation, not a claim that users cannot manually copy elsewhere.
- Seven-day case expiry, 15-minute review expiry, limited cases/mappings/reviews/events, local opaque tokens and generated bearer credentials are provisional engineering defaults. They are not approved company retention policies.
- v0.2 adds a narrow document-to-text path; unverified formats and live provider routes remain blocked. No general browser DLP or production-ready representation is warranted.

## v0.2.0 observed additions

- Four synthetic file formats: TXT, narrowly structured DOCX and XLSX, and text-only PDF. Each fixture passed authenticated import, candidate preparation, simulation, and exact local restoration of the extracted text. Seeded metadata and original identifiers were absent from the inspected vault records.
- Twenty-one malformed or unsupported document fixtures rejected, including tracked changes, annotations, embedded image parts, hidden sheets/rows, formulas, external links, non-text PDF operators and encrypted PDFs. Additional tests covered authorization, encoded body limits and worker failure. This is not evidence that every possible hidden structure is detected.
- Installer tests: copied the exact manifest-verified source into a new Linux directory, rejected an existing destination, launched the installed service on loopback, authenticated, verified synthetic-only/egress-disabled status and checked vault directory permissions; altered source and unsafe manifest paths rejected. No new dependency packages were installed. The manifest is unsigned and does not authenticate the publisher.
- v0.2 adds pypdf 5.9.0 and defusedxml 0.7.1 already present in the development environment; these versions have not received a separate current CVE and license review. Parsing in a bounded subprocess is not OS network isolation. PDF/Office workers and preview installation on Windows are intentionally blocked. macOS installer, OS security controls and browser integration are not verified.
- Native Windows MSI, native signed macOS installer, managed Chrome extension, contextual detector, full document/media sanitization, gateway, administration, independent security review and real-device pilot remain outstanding. No real PII, live provider requests or production configuration used. See `RELEASE_GATES.md`.
