# Ally Privacy Shield — browser extension (Workforce in-page capture)

**SYNTHETIC-ONLY preview. Unsigned. Manifest V3.** In-page capture component for the Workforce
edition: on supported AI provider pages it intercepts the composer send, masks the text through your
**local** Ally Privacy Shield boundary, shows the masked candidate for review, and sends only the
server's masked payload after you approve.

## Fail-closed contract (the point of this extension)

- The native send is blocked first; the original text is **never** forwarded.
- If the local boundary is unreachable, not configured, or blocks the content (prohibited data),
  the send is cancelled and you are told. There is **no send-as-is and no disable toggle** (ADR-001).
- Only the server's outbound payload (masked, single-use, review-acked) is re-sent.
- The gate logic is in core.js and is unit-tested (run: node extension/core.test.mjs — 6 failure
  modes). The access token lives in the background worker's chrome.storage, never in the page.

## Install (unpacked, for the synthetic preview)

1. Run the local app (python3 -m shield serve) and create a token (python3 -m shield add-user).
2. Chrome, Extensions, enable Developer mode, then Load unpacked and select this extension/ folder.
3. Open the extension's Options; set the boundary URL (default http://127.0.0.1:8765) and paste the
   local token.
4. On a supported page (chatgpt.com, claude.ai, gemini.google.com), type synthetic text and press
   Enter; review the masked candidate, approve, and the masked text is sent.

Workforce force-install via Chrome Enterprise policy is in ../deploy/workforce/ (owner gate: needs a
signed extension ID plus Google Admin push).

## Honest limitations

- Per-provider DOM differs; send interception is capture-phase Enter today (the send-button path and
  each provider's re-dispatch are best-effort and may need per-site tuning). The no-raw-send guarantee
  does NOT depend on re-dispatch: if masking or re-send fails, nothing is sent.
- Unsigned (owner gate). Not yet verified against live provider DOM end-to-end (needs a browser-driven
  test pass). Synthetic data only until the production gate.
