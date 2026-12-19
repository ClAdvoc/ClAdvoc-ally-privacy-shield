# Workforce edition — Google Admin / Chrome Enterprise runbook (self-contained extension)

**SYNTHETIC DATA ONLY. Every step here changes company-wide browser config and is an OWNER GATE.**
Do not apply any of this to a live Organizational Unit (OU) until the owner approves. Prepare in a
test OU with synthetic accounts first.

## What this is (Option A)

One force-installed Chrome extension that masks PII/PPI **locally, in the browser**, before text
reaches an external AI (ChatGPT, Claude, Gemini). There is **no local engine, no port, no token, and
no per-employee setup** — the employee only has to use their browser. The extension makes no network
requests of its own; the token->real mapping stays in the browser profile for inbound un-scrub.

- Extension ID (fixed by the committed public key): **`idhbaemgbapcapebnmemoaabcnhbooif`**
- Version: 0.3.0 (synthetic-only preview)
- Signing key: `deploy/workforce/extension-signing/ally-shield.pem` — **owner-held, NOT committed.**
  Losing it changes the extension ID. Re-derive both with `extension-signing/keygen.mjs`.

## Prerequisites (owner to confirm)

- Google Workspace with Chrome Enterprise Core (free tier is sufficient — no paid add-on; holds $0).
- Admin access to admin.google.com for the target OU.
- A **public** GitHub repo to serve the two distribution files anonymously (Chrome's force-install
  fetches them with no login, so they cannot sit in a private repo). $0. Source repo stays private;
  the extension is client-side code, so nothing secret is exposed. Recommended: a dedicated public
  repo `ClAdvoc/ally-shield-dist`, served via a GitHub **Release** (asset URLs are anonymous for a
  public repo). The policy + update XML are already wired to
  `https://github.com/ClAdvoc/ally-shield-dist/releases/latest/download/...`.

## Build + host the extension (owner / engineer, one time)

1. `node deploy/workforce/extension-signing/keygen.mjs` — once, if the key does not exist yet.
   (Already run; `extension-id.txt` + `manifest-key.b64` are committed, the private key is not.)
2. `deploy/workforce/pack-extension.sh` — produces `dist/ally-privacy-shield-0.3.0.crx`.
3. Create a **public** repo `ClAdvoc/ally-shield-dist`. Publish a Release tagged `v0.3.0` and upload
   both files as assets: `ally-privacy-shield-0.3.0.crx` and `ally-privacy-shield-updates.xml`. No
   URL edits needed — the policy already points at `.../releases/latest/download/...`. (To update
   later, bump the version and publish a new release with the new assets.)

## Deploy (test OU first)

1. **Create a test OU** (e.g. `/APS-Pilot`) and move 1-2 synthetic test accounts into it.
2. **Enroll a test browser/device** into Chrome Enterprise Core under that OU.
3. **Apply the policy:** Admin console -> Devices -> Chrome -> Settings -> Users & browsers ->
   (select `/APS-Pilot`). Set the keys from `chrome-enterprise-policy.json`
   (`ExtensionInstallForcelist`, `ExtensionSettings`, and the reversible hardening keys).
4. **Verify** on the enrolled browser: `chrome://policy` shows the keys; `chrome://extensions`
   shows Ally Privacy Shield force-installed and pinned, not removable or disable-able; open ChatGPT
   and confirm a composed message with synthetic PII is masked to `[[ALLY_...]]` before send, and the
   reply un-scrubs locally. No TLS interception, no root CA, no AV/Gatekeeper change.
5. **Roll out** to the production OU only after the owner approves and the pilot passes.

## Updating the extension later

Bump `version` in `extension/manifest.json` and in `ally-privacy-shield-updates.xml`, re-run
`pack-extension.sh`, upload the new `.crx` + XML. Managed browsers pick it up on their next update
check — no employee action.

## Rollback

Remove the keys from the OU's Users & browsers settings (or move accounts/devices back to the parent
OU). All changes are reversible; none delete user data.
