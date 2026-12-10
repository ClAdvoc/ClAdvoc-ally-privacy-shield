# Personal edition — install

**SYNTHETIC DATA ONLY.** Isolated, approved Mac or Linux machine. Python 3.13. No real records.

## Install (offline, source-verified)

1. Unzip `ally-privacy-shield-personal.zip`. Verify the download against its `.sha256`:
   `sha256sum -c ally-privacy-shield-personal.zip.sha256`.
2. From inside the unzipped `ally-privacy-shield/` folder:
   ```
   python3 scripts/install_preview.py --destination ~/ally-privacy-shield --synthetic-preview
   ```
   This copies only manifest-verified files into a new private `0700` directory, re-checks every
   checksum and the local runtime, and refuses to overwrite anything. It installs no dependencies,
   changes no OS/browser trust, registers no startup item, and contacts no network or AI provider.
3. Launch:
   - macOS: open **Start Ally Privacy Shield.command**
   - Linux: run **./start-preview.sh**

   The launcher prints a one-time local access token (store it in an approved local password
   manager) and opens `http://127.0.0.1:8765/`.

## Use

Type or import synthetic text → review the masked candidate against the original → select a
simulated destination → the gate requires your review acknowledgement, then returns the exact
masked payload **without contacting any AI** (`network_request: false`) → restore placeholders
locally when a reply comes back. Delete a case to purge its mappings.

## Limits (honest)

- Not a file redactor: import extracts a **text derivative**; unverified structures fail closed.
- No live external transmission exists (owner production gate). "Release" is simulated locally.
- Windows and signed double-click install are owner gates (see `../README.md`).
