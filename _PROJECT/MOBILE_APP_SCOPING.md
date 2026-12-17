# Ally Privacy Shield → Claude mobile app (iOS) — scoping

**Date:** 2026-12-17 · **Thread:** Protect PII on the mobile app · **Status:** SCOPING (no build yet)

## Goal
Give the Claude **mobile** app (John uses iOS) the same local mask/restore the Chrome extension
gives web and the macOS proxy gives desktop: real PII (names, address, claim/policy/mortgage #,
city/state/ZIP, DOB, email, phone) masked locally, only placeholders leave the device, real text
restored locally. **Reuse the SAME shield engine + detector — no second detector.** Binding: $0 new
spend, no real client data, local-first, fail-closed.

## Why mobile is the hardest surface — every leg of the desktop win breaks on stock iOS
Desktop worked because macOS gives three things: the app follows the OS proxy, you can install a
root CA with full trust in the system keychain, and the app trusts the system store. iOS removes
or undermines all three.

1. **No on-device proxy daemon.** A stock-iOS app can't run a persistent background localhost
   service, so the masking proxy (`127.0.0.1:8765/:8080` on desktop) cannot live on the phone. It
   must run off-device (the owner's Mac / a relay), so interception at the network layer means PII
   must first leave the phone to reach it.
2. **Proxy is Wi-Fi-only and manual.** iOS has a per-Wi-Fi-network manual HTTP proxy, but **no**
   proxy setting on cellular without a VPN profile or MDM. So a network-proxy approach can't cover
   cellular at $0.
3. **Root CA trust is possible but fragile + a broad exposure.** You can install a custom root CA
   via a config profile and manually enable it (Settings → General → About → Certificate Trust
   Settings). iOS 18 has reported bugs where that toggle doesn't appear
   ([Apple forum 764673](https://developer.apple.com/forums/thread/764673),
   [MacObserver Charles-on-iOS-18](https://macobserver.com/tips/how-to/set-up-charles-proxy-ios-18)).
   A standing all-traffic MITM root is a serious security exposure for the whole phone.
4. **Certificate pinning is the killer — and here it's also undocumented.** Even with proxy + a
   trusted root, if the Claude iOS app pins or does non-default TLS validation, the MITM cert is
   rejected and the connection fails. Unlike the **desktop** app (where Anthropic's docs explicitly
   document corporate-CA TLS inspection, implying no hard pin), there is **no documented iOS proxy
   support** for the Claude app. So this is both unknown AND unsupported, and an app update can add
   pinning at any time, silently breaking a shield that fails closed → the app stops working.
5. **Network Extension can't rescue it at $0.**
   - **NEFilterDataProvider (content filter):** CONFIRMED it only ever sees TLS-**encrypted** bytes
     plus SNI/IP/URL — it cannot decrypt a third-party app's HTTPS payload. Apple DTS
     ([forum 698505](https://developer.apple.com/forums/thread/698505)): the inbound/outbound
     `readBytes` "will be encrypted … a safety mechanism so that all traffic on a device cannot just
     be consumed by someone that should not be doing so"; only "standard HTTP, FTP, or other TCP
     port 80 traffic" is in the clear. So a content filter can allow/block a flow but can **never
     mask text inside it.** Useless for masking.
   - **NEPacketTunnelProvider (VPN):** still only sees TLS bytes unless combined with a MITM CA
     (same pinning problem), AND the Network Extension entitlement requires the **paid** Apple
     Developer Program ($99/yr → violates $0). Free provisioning tops out at a 7-day app expiry,
     3 apps/device, own devices only
     ([Expo free-vs-paid](https://expo.dev/blog/apple-developer-program-explained-free-vs-paid)) —
     unusable for a daily driver, and restricted entitlements aren't available free.

**Bottom line on the official app:** you cannot make the **official** Claude iOS app transparently
mask PII the way the extension and the macOS proxy do. Stock iOS blocks every in-app interception
point at $0, and the one thin path (Wi-Fi proxy + user-trusted MITM root + app happens not to pin)
is unsupported, Wi-Fi-only, a broad security exposure, and defeated the moment the app pins. Do not
lead with it.

## What CAN work at $0 on stock iOS — move masking BEFORE text enters the app
The Chrome extension never touched the network either — it hooks the **composer** (mask the text
before send, restore in the reply). The iOS-faithful equivalent is the same idea by hand: mask
before the text enters Claude, restore after it comes out. All of these reuse the EXISTING engine.

### Option A — iOS Shortcut "Mask / Restore" pair driving the existing boundary  ⟵ RECOMMENDED ($0)
Two Shortcuts (installable from a file, no dev account, stock iOS, Share-Sheet + home-screen):
- **Mask:** takes selected/typed text → `Get Contents of URL` POST to the **existing** FastAPI
  boundary (`/prepare` → `/simulate`) running on the owner's Mac, reachable over LAN or Tailscale →
  puts the masked placeholder text on the clipboard for the user to paste into Claude.
- **Restore:** takes Claude's reply text → boundary `/restore` → swaps `[[ALLY_…]]` placeholders
  back to real text.
- **Engine reuse:** the shortcut is a thin client of the SAME boundary — no second detector. (Plain
  Shortcuts regex could cover the deterministic patterns, but NOT the HeuristicNameDetector; calling
  the boundary keeps one engine and the human review step.)
- **Pros:** $0, stock iOS, no dev account, works on **Wi-Fi AND cellular** (just an HTTPS call to
  the owner's own relay), reuses the exact engine, natural fail-closed (boundary unreachable or 422
  → nothing to paste → can't send raw by accident), keeps a human "see the masked text first" step.
  Real PII only ever goes phone → owner's own Mac; only placeholders go on to Anthropic.
- **Cons:** assistive, not transparent — two manual steps (mask before, restore after) per turn;
  depends on the owner's Mac/relay being reachable; reply restore is a copy-paste round trip.
- **Effort:** low–medium. Boundary + engine already exist. Work = the two Shortcut recipes, a small
  mobile-friendly `/prepare|/simulate|/restore` entry, and the LAN/Tailscale reachability + auth
  (token already supported). Buildable now in the cloud against the engine; only final install/test
  needs the phone.

### Option B — self-built "mask-first" companion client — transparent, but a DIFFERENT app
A small chat front-end (PWA or native) where the user types; it masks locally via the boundary and
either (i) shows masked text to paste into the official app, or (ii) talks to the Anthropic API
directly with masked payloads and restores replies in its own UI (fully transparent).
- **Pros:** can be fully transparent (ii); cross-platform if PWA; $0 as a PWA.
- **Cons:** it is **not the official Claude app** — it's a separate client; a native build needs the
  paid program for real daily use (free provisioning expires in 7 days); a PWA has iOS storage /
  background limits. This is a **productization fork**, not a stock-iOS capability for the official
  app.
- **Effort:** medium–high (PWA) / high (native + account).

### Option C — custom keyboard extension (mask as you type inside Claude) — REJECTED at $0
Closest mirror of the extension (masks in-composer, in-app) but: needs a dev account for persistent
install (free provisioning 7-day expiry kills daily use), "Full Access" keyboards are a
security/UX concern and Apple restricts them, and reliable rewrite + restore round-trip is clumsy.

### Option D — on-device VPN / NEPacketTunnelProvider + MITM — REJECTED (note as future)
NE entitlement = paid program (violates $0); free provisioning can't hold the entitlement and
expires in 7 days; and still defeated by any cert pinning. Future productization path only.

### Option E — content filter (NEFilterDataProvider) — REJECTED (can't decrypt)
Confirmed above: sees only TLS-encrypted bytes + SNI/IP. Can allow/block a flow, can never mask.

### Option F — Wi-Fi proxy + user-trusted MITM root against the official app — REJECTED as primary
The closest thing to the desktop approach, but unsupported/undocumented for the Claude iOS app,
Wi-Fi-only, requires a standing all-traffic MITM root (broad exposure), and breaks the instant the
app pins (which we can't rule out, and an update can add). Note only as a fragile power-user add-on
IF an on-device capture ever shows the app un-pinned — even then, not the path to lead with.

## Recommendation
Ship **Option A** (Shortcut mask/restore pair → existing boundary on the owner's Mac via
LAN/Tailscale) as the $0 stock-iOS mobile deliverable. It is honest about being **assistive**
(mask-before-paste / restore-after), because a transparent in-app gate is simply not achievable on
stock iOS at $0 without defeating cert pinning. Keep **Option B(ii)** (self-built companion client
talking to the Anthropic API with masked payloads) as the documented route to a fully transparent
mobile experience — a productization decision, because it means using a different app than the
official Claude one.

## Owner decision (genuine gate — changes the shape of the mobile deliverable)
1. **Option A only** — Shortcut mask/restore pair, official app, $0, assistive. (Recommended.)
2. **Option A + Option B(ii)** — also build a self-built transparent companion client (different
   app, more effort, still $0 as a PWA).
3. **Defer mobile** — park it; the extension (web) + desktop proxy already cover John's other
   surfaces.

## Note — no cert-pinning probe needed for the recommended path
Unlike desktop, Option A needs **no** on-device TLS/pinning probe: it never intercepts the app's
traffic. (A pinning probe would only matter for the rejected Option F.) So Option A has no on-device
owner-gate dependency — it's buildable and unit-testable in the cloud against the existing engine;
only the final Shortcut install + round-trip test needs the phone.
