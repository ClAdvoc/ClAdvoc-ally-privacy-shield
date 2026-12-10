# Ally AI Privacy Shield

**Version 0.2.0 | Local engineering preview | SYNTHETIC DATA ONLY**

A runnable foundation for pre-transmission privacy handling. Prepares a pseudonymized text candidate, requires human review, simulates release without contacting an external AI, and restores authorized placeholders locally. No new subscription, API calls, hardware purchase, provider account, cloud database, or paid service is required by this build. Production approval has NOT been granted. Do not enter genuine policyholder, employee, claim, or confidential company information.

## 1. What is delivered

- Authenticated local FastAPI backend with versioned API, strict input validation and loopback-only service.
- Local HTML/CSS/JS workbench: sign-in, anonymous case creation, synthetic text input and restricted local file-to-text import, declared identities, candidate review, simulated destination selection, local restoration, event history, and case deletion.
- SQLite schema with owner-scoped cases/reviews/mappings; encrypted mapping and review values using AES-256-GCM, independent HMAC fingerprint key, opaque placeholders, short-lived reviews.
- Deterministic synthetic insurance recognizers and replace/block policy. No external detector, no local model download, no network egress implementation.
- Restricted local file-to-text worker for simple TXT, PDF, DOCX and XLSX. Unsupported structures fail closed; not a file sanitizer or broad format support.
- Offline source-copy preview installer with runtime and manifest checks; Linux verified, native macOS/Windows production installers remain pending.
- Synthetic claim fixture, unit/API/integration tests, live HTTP smoke test and optional browser smoke test.
- Full architecture, API specification, adoption plan and verification record under `docs/`.

## 2. Start on an isolated, approved Mac or Linux machine

Do not install on production devices or connect to real records until release gates pass. Python 3.13 is the tested version. Existing local Python and reviewed/free package artifacts are prerequisites. This build was tested against versions already present in the development container; no packages were installed. If Python or dependencies are unavailable on the chosen machine, stop and obtain approval for a no-cost, pinned installation. Direct dependencies are pinned in `requirements.txt`; transitive versions/hashes and vulnerabilities must be reviewed before a production release. The following is a developer setup, not an automated company rollout.

From the extracted repository root:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m shield init
python -m shield add-user
python -m shield serve
```

The `add-user` command displays a generated token once. Keep it private; never send it to an AI service or store in chat history. Open `http://127.0.0.1:8765/` in a local browser, sign in, check the synthetic-data acknowledgement, create a test case, and select Load example. Prepare the candidate, review it, check the review confirmation, simulate release, then use the simulated payload for a restoration test. No provider connection occurs. The UI does not install a browser extension, intercept third-party pages, or upload anything to AI services.

The default private data directory is `~/.ally-privacy-shield`. To use a separate directory, supply the same global option before each command:

```bash
python -m shield --data-dir /path/to/private-test-vault init
python -m shield --data-dir /path/to/private-test-vault add-user
python -m shield --data-dir /path/to/private-test-vault serve --port 8765
```

The service binds `127.0.0.1` only; do not proxy or expose it publicly. On POSIX systems the application refuses nonprivate vault permissions. Key and data files are created locally; protect the OS account and host disk. Windows ACL behavior is not validated. Stop with Ctrl+C. Rotate a local token by provisioning a new user and revoking the old one; revocation deletes that user's case records, so this is destructive. There is no identity migration feature.

```bash
python -m shield purge-expired
python -m shield revoke <user-id>
```

Case deletion/expiry is logical deletion, not a guarantee of physical erasure. Purge on startup and at authorized maintenance intervals. No central identity service or automatic backup integration is included.

## 3. Offline engineering preview installation (NOT employee instructions)

On an isolated authorized Linux development machine, with Python 3.13 and exactly the already-reviewed runtime packages available locally, extract the archive and run:

```bash
python scripts/install_preview.py --synthetic-preview --destination /absolute/private/new-preview-directory
```

The destination must not exist. No pip downloads, paid calls, privileges, certificates, browser policies, startup registrations, or provider connections are performed. Run the emitted `start-preview.sh` to start the loopback application. It creates a separate synthetic preview vault and displays a generated access token on first launch. No existing vault is used. The generated launcher on macOS would be a `.command` file, but that path is unverified and is not authorized for production. Windows preview installation is blocked. The manifest detects file changes, not publisher identity; signed native packages and clean-device testing are still required. Do not distribute this archive to employees or use real claim records. See `docs/RELEASE_GATES.md`.

## 4. Test

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m tests.http_smoke
node --check shield/ui/app.js
```

Optional browser test (requires an already available Playwright package and Chromium):

```bash
CHROMIUM_PATH=/path/to/approved/chromium python -m tests.browser_smoke
```

Browser test source is included but actual browser execution was blocked by the development container's administrator policy. Do not circumvent that policy. Run the test on an approved test endpoint. The live loopback HTTP smoke verifies actual server behavior and static UI assets, not the browser interaction. See `docs/VERIFICATION.md` for exact evidence and limitations.

## 5. File structure

```text
ally-privacy-shield/
  README.md                    # setup and operational boundaries
  requirements.txt             # tested direct runtime pins
  requirements-dev.txt         # tested direct test pins
  .gitignore                   # exclude local vault, secrets and caches
  scripts/
    install_preview.py        # offline Linux-tested source-copy preview installer
    launch_preview.py         # loopback preview launcher
  shield/
    documents.py              # bounded local document extraction
    __init__.py
    __main__.py                 # CLI and loopback server
    api.py                      # authenticated endpoints and input boundary
    policy.py                   # detector interface, baseline and policy
    store.py                    # transaction and encrypted mapping vault
    schema.sql                  # executable database schema
    ui/
      index.html                # local responsive interface
      style.css
      app.js
  fixtures/
    synthetic_claim.txt
  tests/
    __init__.py
    test_documents.py         # file-ingress and failure-path tests
    test_installer.py         # offline install and integrity tests
    test_workbench.py           # API, policy, storage, failure tests
    http_smoke.py               # real loopback service test
    browser_smoke.py            # optional browser test
  docs/
    ARCHITECTURE.md             # architecture and staged adoption
    API.md                      # exact API specification
    RELEASE_GATES.md          # production acceptance and installation contract
    VERIFICATION.md             # actual results, gaps and gates
    RUNTIME_INVENTORY.txt       # observed runtime dependency versions
```

## 6. Scope and next release

This is the extended executable vertical slice, not a production-ready universal privacy layer. The prior audit recommends Kiji as the first integrated upstream candidate. Kiji has not been vendored, pinned, forked or installed here. Its current browser bypass and integration contracts require independent review before adoption. Keep the local workbench and claim-specific security policy as the controlled surface, reuse Kiji/Presidio/model code only after a pinned, reviewed and measured integration. The baseline may miss unregistered names, addresses, confidential context, obfuscated and indirect identifiers. Manual review is mandatory but not equivalent to verified de-identification. The UI accepts typed/pasted text and a restricted local text derivative from basic TXT, PDF, DOCX and XLSX. It does not generate sanitized files, support scanned images or all document structures, or protect any third-party upload path. All agent/connector paths remain out of scope. Text may be copied elsewhere by the user; direct browser/device submission cannot be technically prevented by this application. Native ChatGPT/Claude subscription use remains outside the workbench. No API gateway routing, provider authentication, transparent proxy or endpoint DLP is active. See `docs/ARCHITECTURE.md` for full system target, scale path, and release gates.
