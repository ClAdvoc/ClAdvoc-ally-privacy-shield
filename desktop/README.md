# Ally Privacy Shield — Claude Desktop (macOS) masking proxy

Gives the native Claude Desktop app the same local mask/restore the Chrome extension gives web:
real PII is masked locally, only placeholders leave the machine, and the real text is restored
locally in the reply. Reuses the **existing** boundary + detector — no second detector.

## How it works
The desktop app is Electron over HTTPS, so there's no page to inject into. Instead the app routes
through a local masking proxy:

- **Outbound** (`request`): the user's message is sent to the local boundary (`/prepare` →
  `/simulate`), and the masked payload replaces it before the request leaves the machine.
- **Inbound** (`responseheaders`): `[[ALLY_…]]` placeholders in the (streamed) reply are restored to
  the real text locally. Restore runs over the raw SSE bytes and only swaps complete tokens, so it
  needs no knowledge of the response's JSON/SSE shape.
- **Fail-closed**: a boundary block (422), any boundary error, or an unparseable targeted request
  refuses the request (HTTP 403). There is no path that forwards the original text.

## Pieces
- `shield/boundary_client.py` — Python client for the local boundary (mask / restore).
- `shield/stream_restore.py` — split-safe streaming placeholder restore (handles a token split
  across SSE chunks).
- `desktop/aps_proxy.py` — mitmproxy addon wiring the two to live traffic.
- `tests/test_desktop_proxy.py` — mask↔restore round-trip, streaming restore at every split,
  fail-closed on blocked content (run against the real boundary, no network, no Mac).

## Run (once wired — see "Pending" below)
```
python -m shield serve            # local boundary on 127.0.0.1:8765
python -m shield add-user         # one-time access credential
mitmdump -s desktop/aps_proxy.py --set aps_access=<credential>   # proxy on 127.0.0.1:8080
```
Then point the app at the proxy (macOS system proxy, or the pinned `egressProxyUrl` managed key for
fail-closed routing) and trust the proxy's local root cert in the system trust store. `mitmproxy`
(MIT) is a runtime-only dep for the proxy; it is not needed for the boundary or the tests.

## Pending — needs the ~20-min on-device capture (blocked on John's sudo/Touch ID)
Only `TARGET_HOSTS` + `extract_outbound` / `inject_outbound` in `aps_proxy.py` depend on the
desktop app's real request shape. One captured request settles:
1. the inference host (`api.anthropic.com` vs a `claude.ai` endpoint),
2. the JSON path to the user's latest message,
3. that the traffic is not certificate-pinned (so the local root cert works).

Until then those constants fail **closed** on targeted hosts. Everything else is wire-format
independent and tested. Fallback if the traffic turns out pinned: Option B (macOS Accessibility
input-layer helper) in `_PROJECT/DESKTOP_APP_SCOPING.md`.
