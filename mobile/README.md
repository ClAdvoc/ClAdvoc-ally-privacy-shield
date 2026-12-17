# Ally Privacy Shield — Claude mobile app (iOS)

Gives the Claude **iOS** app the same local mask/restore the Chrome extension gives web and the
desktop proxy gives macOS — within what stock iOS allows at $0. Reuses the **existing** shield
engine + detector (no second detector): the phone calls the one boundary you already run.

## Why this is a mask/restore pair, not a transparent gate
Stock iOS blocks every in-app interception point at $0 (no on-device proxy daemon; content filters
can't decrypt HTTPS; a VPN/MITM path needs the paid Apple program and still dies on cert pinning).
Full reasoning: `_PROJECT/MOBILE_APP_SCOPING.md`. So, like the browser extension (which hooks the
**composer**, not the network), we mask the text **before** it enters Claude and restore Claude's
reply **after** — as two iOS Shortcuts. Real PII only ever goes phone → your own Mac; only
placeholders go on to Anthropic.

## One-call endpoint the Shortcuts use
The engine exposes a single mask call so each Shortcut is one HTTP request (restore is the existing
endpoint):

- `POST /api/v1/mobile/mask`
  body `{"synthetic_only": true, "text": "<your message>"}`
  → `{"case_id": "...", "outbound_payload": "<masked text>", "counts": {...}, "network_request": false}`
  Does create-case + prepare + release in one round trip. **Fails closed:** a prohibited input
  (SSN, secret, privileged, …) returns `422 {"state":"blocked"}` and persists nothing — there is no
  "send original" path. Optional `"identifiers": [{"kind":"PERSON","value":"..."}]` masks declared
  names/addresses too.
- `POST /api/v1/cases/{case_id}/restore`
  body `{"synthetic_only": true, "text": "<Claude's reply with [[ALLY_…]] placeholders>"}`
  → `{"restored": "<real text>"}`

Both require header `Authorization: Bearer <token>` and `Host: 127.0.0.1:8765` (see auth + bind
below).

## Setup (one time, $0)
1. **Run the boundary on your Mac**, reachable from the phone over Tailscale (free, WireGuard,
   your own devices only):
   ```
   python -m shield add-user                 # prints a one-time access token — copy it
   python -m shield serve --host <mac-tailscale-ip>   # e.g. 100.x.y.z  (never 0.0.0.0)
   ```
   The boundary still demands `Host: 127.0.0.1:8765` + the Bearer token, so binding the Tailscale
   interface only exposes it to your own devices. (On the same Wi-Fi you can use the Mac's LAN IP
   instead; Tailscale also covers cellular.)
2. **Install the two Shortcuts** on the iPhone (build them from the recipe below, or import a
   `.shortcut` once generated on-device). Paste the token into each Shortcut's `APS_TOKEN` text
   action and set `APS_BASE` to `http://<mac-tailscale-ip>:8765`.

## Shortcut 1 — "Mask for Claude"
Add to the Share Sheet (accepts Text) and the home screen.
1. **Text** `APS_TOKEN` = your token.  **Text** `APS_BASE` = `http://<mac-tailscale-ip>:8765`.
2. Input: **Shortcut Input** (Share Sheet text) — or **Ask for Input (Text)** if run from home.
3. **Get Contents of URL**
   - URL: `APS_BASE` + `/api/v1/mobile/mask`
   - Method: `POST`
   - Headers: `Authorization` = `Bearer ` + `APS_TOKEN`; `Content-Type` = `application/json`;
     `Host` = `127.0.0.1:8765`
   - Request Body: **JSON** → `synthetic_only` (Boolean) = `true`, `text` (Text) = the input.
4. **If** `Get Contents of URL` **does not have** key `outbound_payload`
   → **Show Alert** "Blocked — not sent. Fix flagged content." → **Stop** (fail-closed; nothing to
   paste).
   **Otherwise**: **Get Dictionary Value** `outbound_payload` → **Copy to Clipboard**; **Get
   Dictionary Value** `case_id` → save to a note / **Set variable** the Restore shortcut reads.
5. **Show Notification** "Masked text copied — paste into Claude."

Then paste into Claude and send. (Glance at the pasted text first — that glance is your review step.)

## Shortcut 2 — "Restore Claude reply"
Run from the Share Sheet on Claude's reply text.
1. Same `APS_TOKEN` / `APS_BASE`; read back the `case_id` saved by Mask.
2. **Get Contents of URL**: `POST` `APS_BASE` + `/api/v1/cases/` + `case_id` + `/restore`, same
   headers, JSON body `synthetic_only` = `true`, `text` = the reply.
3. **Get Dictionary Value** `restored` → **Copy to Clipboard** / **Quick Look**.

## Honest limits
- **Assistive, two manual steps per turn** (mask before, restore after) — not a transparent
  in-app gate. That ceiling is stock iOS at $0, not this design.
- Requires your Mac + Tailscale reachable; if it's down, Mask returns nothing → you simply can't
  send masked text (fail-closed, by design).
- `case_id` lives 7 days (case expiry); restore after that returns `422` and you re-mask.
- For a fully transparent mobile experience you'd need a separate, self-built client (Option B(ii)
  in the scoping doc) — a different app than the official Claude one.

## Tests
`tests/test_mobile_mask.py` — mask↔restore round trip (raw PII never in the payload, restores
exactly), declared-identity masking, fail-closed on a blocked input (no case persisted), ack + auth
required. Run against the real boundary via TestClient; no network, no phone.
