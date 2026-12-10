# Ally Privacy Shield — Deployment Kit

**Version 0.2.0 · SYNTHETIC DATA ONLY · No production authorization granted.**

One local-first privacy core, three delivery editions. This kit prepares deployment; it
performs none. Every step that leaves the isolated preview machine, touches real records, or
changes a company-wide policy is an **owner gate** (table below) and is not executed here.

## Editions

| Edition | Who runs it | Capture point | What this kit provides |
|---|---|---|---|
| **Personal** | One adjuster, self-install on an approved Mac/Linux machine | Local workbench (type/import → mask → review → simulated release) | `personal/INSTALL.md` + verified offline bundle |
| **Workforce** | Firm, centrally managed Chrome via Google Workspace / Chrome Enterprise Core | Managed browser client routed through the local boundary | `workforce/` Chrome managed-policy template + Google Admin runbook |
| **Engineering** | Internal tools/agents | Mediated local boundary API (loopback, JSON-only, fail-closed gate) | `engineering/INTEGRATION.md` |

All three share one core: the trusted local composer as the single capture point and ONE
fail-closed egress gate (ADR-001). No edition has a send-as-is or disable control.

## Build the bundles (offline, deterministic, $0)

```
python deploy/package.py --edition all --out dist/
```

Produces `dist/ally-privacy-shield-<edition>.zip` plus a `.sha256` for each. Bundles are
reproducible (same source → same bytes → same hash) and contain only manifest-verified source,
the mac/linux launchers, and that edition's deploy docs. Verified by `tests/test_package.py`.

## Owner-gate matrix (NOT done here — each needs your explicit approval)

| Gate | Why it is owner-only | Blocks |
|---|---|---|
| **Code signing / notarization** | Apple Developer ID + Windows Authenticode certs are paid and identity-bound ($0 constraint; your identity) | Trusted double-click install without OS warnings |
| **Windows runtime** | No Windows device available to verify; `check_runtime` approves linux/darwin only | A verified Windows launcher (the .zip is portable; execution unverified) |
| **Google Admin access** | Changing Chrome Enterprise policy is a company-wide config change | Actual managed-policy push (Workforce) |
| **Browser extension** | The Workforce in-page capture component is not yet built (roadmap) | In-browser masking before paste; today Workforce deploys the local app via managed software deployment |
| **Production / real data** | Binding: synthetic-only until you approve | Any real claim, client, or employee record |

Until a gate is cleared, follow the corresponding manual rule: synthetic data only, isolated
machine, no company-wide change. See `../_PROJECT/Documentation.md` for live status and
`../docs/RELEASE_GATES.md` for the full gate list.
