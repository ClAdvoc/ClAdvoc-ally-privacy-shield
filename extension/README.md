# Ally Privacy Shield — browser extension (self-contained, Manifest V3)

**SYNTHETIC-ONLY preview. Manifest V3.** Self-contained in-page shield for supported AI provider
pages. On a composer send it masks the text **locally, in the browser** (no local engine, no port,
no token), then sends only the masked payload; the provider only ever sees opaque `[[ALLY_...]]`
tokens, and a debounced observer un-scrubs those tokens back to real values locally in the reply.

## Fail-closed contract (the point of this extension)

- The native send is blocked first; the original text is **never** forwarded.
- If the detector blocks the content (prohibited data: SSN, secrets, privileged, etc.) or anything
  errors, the send is cancelled and you are told. There is **no send-as-is and no disable toggle**
  (ADR-001).
- Only the masked candidate is re-sent, after a residual re-scan confirms no real PII survives.
- The masking logic is in `detector.js` — a faithful JS port of the Python engine
  (`shield/policy.py` rules + `shield/detect.py` heuristic name net), unit-tested:
  `node extension/detector.test.mjs` (56 checks: blind corpus, declared-identity, block-class,
  round-trip, dedup). The token->original mapping lives in the background worker's
  `chrome.storage.local`, keyed by case, never in the page.

## Install (unpacked, for the synthetic preview)

1. Chrome -> Extensions -> enable Developer mode -> Load unpacked -> select this `extension/` folder.
2. On a supported page (chatgpt.com, claude.ai, gemini.google.com), type synthetic text and press
   Enter. In auto mode it masks and sends silently with a brief "masked N items" toast; in review
   mode it shows the masked candidate to approve first (set in Options).

No setup, no token, nothing to run. Workforce force-install via Chrome Enterprise policy is in
`../deploy/workforce/` (owner gate: Google Admin push). The extension ID is pinned by the committed
public key in `manifest.json`.

## Parity note (NER)

This ships detector layers 1 + 2b — the exact detector the Mac engine actually runs, because the
ONNX NER model (layer 2c) is gitignored and was never shipped to a device. Bundling NER as a WASM
model inside the extension is a separate, stated follow-up; declared-identity + rules + the heuristic
name net cover masking today, fail-closed.

## Honest limitations

- Per-provider DOM differs; send interception is capture-phase Enter today (the send-button path and
  each provider's re-dispatch are best-effort and may need per-site tuning). The no-raw-send guarantee
  does NOT depend on re-dispatch: if masking or re-send fails, nothing is sent.
- Synthetic data only until the production gate.
