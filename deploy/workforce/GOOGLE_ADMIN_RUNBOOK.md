# Workforce edition — Google Admin / Chrome Enterprise runbook

**SYNTHETIC DATA ONLY. Every step here changes company-wide browser config and is an OWNER GATE.**
Do not apply any of this to a live Organizational Unit (OU) until the owner approves. Prepare in a
test OU with synthetic accounts first.

## Prerequisites (owner to confirm)

- Google Workspace with Chrome Enterprise Core (free tier is sufficient — no paid add-on, holds the $0 constraint).
- Admin access to admin.google.com for the target OU.
- A signed, reviewed capture extension ID. **Not yet built** — until then, the
  `ExtensionInstallForcelist` / `ExtensionSettings` entries in `chrome-enterprise-policy.json`
  (placeholder `PENDING_EXTENSION_ID`) MUST NOT be applied. The hardening keys and `URLAllowlist`
  are safe to pilot without it.

## What deploys today vs. pending

- **Today (no extension):** managed software deployment of the Personal local app to firm devices +
  the reversible browser-hardening policy (dev-tools, incognito, guest, sync). This gives a managed,
  loopback-only local boundary on each device. Masking is done in the local workbench.
- **Pending extension (owner gate):** in-page capture that routes composed text through the local
  boundary *before* submission to a provider, with no send-as-is and no user disable.

## Steps (test OU first)

1. **Create a test OU** (e.g. `/APS-Pilot`) and move 1–2 synthetic test accounts into it.
2. **Enroll a test browser/device** into Chrome Enterprise Core under that OU.
3. **Apply hardening + allowlist:** Admin console → Devices → Chrome → Settings → Users & browsers →
   (select `/APS-Pilot`). Set the keys from `chrome-enterprise-policy.json` (`URLAllowlist`,
   `DeveloperToolsAvailability`, `IncognitoModeAvailability`, guest/sync). These are reversible.
4. **Verify** on the enrolled browser: `chrome://policy` shows the keys applied; the local boundary
   at `http://127.0.0.1:8765` is reachable; no TLS interception, no root CA, no AV/Gatekeeper change.
5. **When the signed extension exists (owner gate):** replace `PENDING_EXTENSION_ID` with its real
   ID, apply `ExtensionInstallForcelist` + `ExtensionSettings`, re-verify at `chrome://policy`.
6. **Roll out** to the production OU only after the owner approves and the pilot passes.

## Rollback

Remove the keys from the OU's Users & browsers settings (or move accounts/devices back to the parent
OU). Managed app removal follows your normal software-deployment tool. All changes are reversible;
none delete user data.
