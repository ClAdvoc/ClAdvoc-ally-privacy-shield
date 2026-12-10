# Release gates and installation contract

**Disposition: engineering-only preview; real policyholder data and company deployment are prohibited.**

Owner direction: deliver the complete working application before asking employees to install anything. Zero new spending. Do not weaken existing security gates or introduce paid API consumption, new cloud infrastructure, new subscriptions or signing purchases. Preserve Ally ownership and existing approved AI accounts. A locally functional preview is not a production DLP product.

## Production Definition of Done

| Gate | Required evidence | Current state |
|---|---|---|
| Offline functional core | Synthetic deterministic regression suite; scoped mapping, blocked content, local restoration, no provider egress | Implemented, tested in Linux |
| Restricted local file ingestion | Supported text derivatives verified against original fixtures; unsupported input blocked | Implemented narrow subset, Linux only; not a general file sanitizer |
| Contextual detector | Pinned upstream source, model, license and dependencies audited; offline inference, fail-closed errors; measured recall, precision and claim-fact fidelity against representative adversarial synthetic corpus | Not integrated; deterministic baseline only |
| Browser coverage | Raw content cannot reach page code, network or connectors before approved inspection; typed/paste/drop/upload, keyboard/button sends, edits, streaming, service outage, site changes, disabled/removed extension, alternative browsers and private sessions tested with independent network capture; no send-anyway | Not implemented or verified |
| Native/API/agent coverage | Actual authorized ChatGPT, Claude, Cowork, Code, connectors and existing gateway routes inventoried; unsupported paths restricted, approved paths tested end to end; no assumption that a subscription includes API allowance | Not implemented or verified |
| Documents and media | Independently checked derivative and sanitized-file fidelity for actual supported PDF/DOCX/XLSX/photos, scans/OCR, metadata, hidden layers, embeds, formulas, names; block unsupported paths | Narrow text-only derivative; major gaps |
| Device and identity | Inventory Windows/macOS versions and architectures, managed enrollment, user/admin boundaries, OS keychain lifecycle, local encrypted data/backup/offboarding, signed policies and authenticated updates | Not verified |
| Native packaging | Clean-machine tests of signed macOS package and Windows installer, silent deployment where approved, upgrade/rollback/uninstall, health checks, no weakening Gatekeeper/SmartScreen or root trust, no network downloads of unapproved artifacts | Native builds not produced; Linux preview installer only |
| Administration | Confirm Google Workspace Chrome Enterprise Core/managed browser enrollment; signed extension distribution/update, approved device policy, privacy-preserving status reporting and fail-closed removal/offline handling; distinguish browser policy from endpoint-wide enforcement | Not configured |
| Independent assurance | Separate code/security review, dependency license/CVE/SBOM and provenance checks, threat modeling, network traces, adversarial and cross-user tests, remediation and re-test | Not performed |
| Pilot and approval | Owner-approved isolated Mac and Windows tests with synthetic data, measured resource load/usability, staged workforce pilot, owner approval and audit evidence | Not performed |

## Installation deliverables required at release

Personal Mac: a validated one-click `.pkg` or signed/notarized `.app`/`.dmg`, compatible with the actual Apple Silicon and macOS version. Verify existing authorized signing access before selecting distribution. No new purchases; no Gatekeeper overrides, unsigned system extensions or CA trust modifications as shortcuts. Native app must run after installation, initialize the appropriate protected local state, show verified health and provide approved update/uninstall mechanisms.

Employees: verified `.msi` or approved equivalent Windows package plus macOS package for applicable devices. Use existing device management if available; do not assume employee device types or administrative rights. Central Chrome installation can be investigated through the existing Google Admin environment; self-hosted extension distribution has platform/policy prerequisites. If automatic management is not feasible without new cost, document the exact gap; never represent an unmanaged installation as enforced.

Provide a short personal installation guide, separate employee one-click instructions, administrator deployment runbook, troubleshooting and rollback instructions, hashes/signatures, supported-platform matrix and live installation evidence. Do not issue operational instructions or authorize distribution until the above gates pass. Do not require ordinary employees to run Terminal, PowerShell commands, Git or Python.

## Existing software reuse and evidence

Kiji's published Chrome extension documentation describes a mask/cancel/send-anyway workflow and a local backend `/api/pii/check`. Its public release list documents macOS and Linux packages, not verified Windows deployment. The previously researched project remains a candidate, not part of this build. Review and pin exact source before using it. Existing signed upstream packages may help meet no-cost installation constraints, but do not install a root CA, switch system proxy settings or permit raw-input bypasses without explicit security authorization and verified controls.

Sources: https://github.com/dataiku/kiji-proxy/blob/main/docs/06-chrome-extension.md ; https://github.com/dataiku/kiji-proxy/blob/main/docs/01-getting-started.md ; https://github.com/dataiku/kiji-proxy ; https://support.google.com/chrome/a/answer/6306504

## Environment boundary

This development container is Linux x86-64, not an Ally-managed workstation. There is no direct access to the live Mac, employee Windows devices, Google Admin, paid-provider entitlements, current signing identities, local orchestration services or installed employee browsers. The project is not deployed. All actual native installation and network enforcement must be tested on authorized endpoints. Development can continue inside Ally's existing local AI engineering stack; involve authorized IT or Prime Automations only for necessary access or independent verification within existing authorized arrangements. No additional spend is authorized.
