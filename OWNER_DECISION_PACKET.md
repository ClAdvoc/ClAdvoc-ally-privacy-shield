# Ally Privacy Shield — Owner Decision Packet

**Status: FINAL. Build M0–M6 complete; independent review done and all actionable findings remediated (209 tests pass). SYNTHETIC-ONLY — no production authorization requested here. This is the single place where the decisions only you can make are collected; nothing below has been executed.**

Each item is a gate the autonomous build cannot clear on its own. For each: what it unblocks, the options, cost against the binding **$0 new-spend** rule, and my recommendation. Nothing below has been done; approving an item authorizes exactly that item.

---

## 1. Contextual NER model (detector layer 2c)
- **Unblocks:** stronger blind/undeclared name+org detection (today the *declared-identity* path masks exactly at 100%; the *blind* path has known gaps on adversarial ASCII obfuscation, covered meanwhile by the fail-closed review gate).
- **Why blocked:** `huggingface.co` egress is blocked (agent proxy 403) on both the cloud build and the device VM, so an Apache-2.0 ONNX model cannot be fetched.
- **Options:** (a) allow-list `huggingface.co` for one fetch; (b) I fetch an approved Apache-2.0 model on your Mac via Remote Control and stage it in; (c) ship with declared-path masking + deterministic rules only (current state) and defer.
- **Cost:** $0 (model is free, local inference). **Recommend (b)** — keeps egress closed, one-time, auditable.

## 2. Code signing / notarization
- **Unblocks:** double-click install on macOS/Windows without OS security warnings.
- **Why blocked:** Apple Developer ID ($99/yr) and Windows Authenticode certs are paid and identity-bound — violates $0 and requires your identity.
- **Options:** (a) approve the paid certs (one-time cost decision, outside $0); (b) ship unsigned with the documented source-verified installer (current state — users run the offline installer that checksum-verifies every file).
- **Recommend (b)** for now; revisit only for a commercial release.

## 3. Windows runtime
- **Unblocks:** a verified Windows launcher (the distribution .zip is already portable).
- **Why blocked:** no Windows device available to verify, and `check_runtime` approves linux/darwin only.
- **Options:** (a) give me a Windows device via Remote Control to verify + extend `check_runtime`; (b) keep Windows as portable-source-only, unverified.
- **Cost:** $0. **Recommend (a)** when you have a Windows test machine; low priority until then.

## 4. In-page capture browser extension (Workforce edition)
- **Unblocks:** masking *inside the browser* before text reaches a provider, for centrally-managed Chrome. Today Workforce deploys the local app via managed software deployment (masking in the local workbench); the extension is the missing piece for seamless in-page capture.
- **Why not done:** net-new component, not in the baseline; a roadmap build, not a config gate.
- **Options:** (a) authorize me to build the unsigned extension next (then signing = item 2); (b) defer — Workforce ships app-based for now.
- **Cost:** $0 to build. **Recommend (a)** as the next build milestone if Workforce is a near-term priority.

## 5. Google Admin / Chrome Enterprise policy push (Workforce)
- **Unblocks:** actually applying the managed policy to a real OU.
- **Why blocked:** company-wide browser config change — owner-only. Chrome Enterprise Core is free (holds $0).
- **Options:** (a) you apply the provided policy template to a test OU per the runbook, then production; (b) grant me scoped Google Admin access to stage the test OU.
- **Cost:** $0. **Recommend (a)** — you keep admin control; I prepared the exact template + runbook.

## 6. GitHub repository
- **Unblocks:** version control, PR-based review, CI.
- **Why blocked:** no repo attached to this session; creating/attaching is your call.
- **Options:** (a) you create/connect a private repo and I push the build; (b) stays in the project-files canonical tree only.
- **Cost:** $0. **Recommend (a)**.

## 7. Production / real-data authorization
- **Unblocks:** using the product on real claims/clients/employees, and enabling a live transport in place of the simulated release.
- **Why blocked:** binding synthetic-only constraint until you approve; requires the pre-production gates in `docs/RELEASE_GATES.md` (transitive dependency hashes, CVE clearance, independent review sign-off) to pass first.
- **Recommend:** not yet — clear items above + release gates first. This is the final gate.

---

_Build status, evidence, and per-milestone detail: `_PROJECT/Documentation.md` (newest first). Licensing/SBOM: `docs/LICENSING.md`, `docs/SBOM.json`._
