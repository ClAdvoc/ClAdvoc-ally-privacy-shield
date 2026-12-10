# Prompt.md — frozen spec (Ally Privacy Shield)

> Frozen. Edit only on an explicit owner-approved scope change. Distilled from the handoff
> `BUILD_CONTRACT.md` / `ACCEPTANCE_MATRIX.md`; those originals remain authoritative on conflict.

## Outcome
Deliver a complete, installable, tested local-first privacy layer that masks PII/PPI, confidential
claims and restricted company data BEFORE it reaches any external AI app, page script, connector,
model or provider. Three editions off one core:
- **Personal** — install-and-use for John; local vault; protected ChatGPT/Claude/Gemini browser use;
  protected document + response workflow; no manual terminal/Python for routine use.
- **Workforce** — centrally managed Chrome protection via Ally Google Workspace / Chrome Enterprise
  Core (+ native helper if needed); per-device protected/blocked/open reconciliation; no "send anyway".
- **Engineering** — mediated approved API/agent/connector surfaces; raw vault never visible to any
  cloud-side agent; sanitized-only staging.
Preserve clean commercialization path (product-neutral core, Ally as one policy pack).

## Binding constraints
- **$0 incremental spend.** No new subscription/API charge/paid tier/hosting/cert/store fee/seat/
  consultant. Existing allowances only when verified+authorized. Cost blocker = blocker, not spend permission.
- **Synthetic data only** until an owner production gate. No real claim/client/employee records, no live
  raw PII, no real credentials in tests/logs.
- No security weakening (no TLS interception, root CA install, Gatekeeper/AV disable, credential capture,
  subscription-UI scraping, send-as-is, user disable toggle).
- No production change, company-wide policy enforcement, enrollment, publication, store registration or
  real-record pilot without an explicit owner approval packet.
- Preserve pristine handoff package + both baseline archives unchanged.

## Hard acceptance (from ACCEPTANCE_MATRIX A01–A28, minimum release conditions)
- 100% of seeded deterministic prohibited/known-direct identifiers masked-or-blocked at inspected
  egress boundary; zero residual seeded canaries; zero uninspected release paths in claimed scope.
- Contextual detector: per-class precision/recall + abstention targets set in ADR *before* measuring;
  a high-risk class that misses threshold is restricted/blocked, never averaged away.
- 100% exact preservation of labeled claim-critical control facts where policy allows; 100% hash
  integrity of untouched originals; 100% scoped restore of valid synthetic tokens + rejection of foreign.
- Fail-closed egress gate bound to exact payload+destination+policy version+scope+freshness+auth.
- Trusted capture before provider page can read draft/paste/file; restored text never re-enters external DOM.
- Every claimed channel/format backed by independent packet/egress + document-inspection evidence;
  inability to test = BLOCKED, not PASS. No test deletion / threshold relaxation / mocked gate to fake a pass.

## Owner-only gates (consolidate; never decide unilaterally)
Unavailable credentials/admin, code-signing (Apple Developer ID / notarization, Windows signing),
real Windows/Mac device access, Google Admin / Chrome Enterprise access + OU enrollment, production
data/retention/legal policy, employee rollout, invasive controls, any unavoidable cost, scope change,
final production/real-record approval.
