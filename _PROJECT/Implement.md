# Implement.md — runbook (exact resume/test commands)

## Environments
- **Cloud container** (active build): Python 3.13.18 x86_64. PyPI via agent proxy. git works.
- **Device Cowork VM** (`device_bash`): Linux aarch64, Python 3.10.12, node/npm, NO PyPI. For
  device-folder file ops + durable mirror only. Cannot run the Python suite (deps unavailable).
- **Mac native** (owner device): reachable only via a Remote Control session — needed for macOS
  installer + real-browser + keychain gates (M5/M6). Not yet started.

## Reproduce baseline (cloud container) — VERIFIED 2026-12-10
```
cd /home/user/aps/ally-privacy-shield
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt          # fastapi0.128.2 uvicorn0.48.0 cryptography46.0.4
                                             # pydantic2.13.5 pypdf5.9.0 defusedxml0.7.1 pytest9.0.2 httpx0.28.1
python3 -m compileall -q shield tests scripts   # PASS
node --check shield/ui/app.js                    # PASS
python3 -m pytest -q                             # 61 passed
python3 -m tests.http_smoke                      # PASS
# Browser smoke (cloud has chromium; baseline had this BLOCKED):
pip install playwright==1.56.0
CHROMIUM_PATH=/opt/pw-browsers/chromium-1243/real/chrome-linux64/chrome python3 -m tests.browser_smoke
#   launches chromium + renders UI; FAILS at browser_smoke.py:44 (stale assertion, see Documentation.md)
```

## Staging source device <-> cloud
- Device→cloud: copy to break hardlink first (`cp src _stage/x`), then `device_stage_files`
  → lands at `/mnt/user-data/uploads/...`.
- Cloud→device durable mirror: write under `/mnt/user-data/outputs/...`, then `device_commit_files`
  to `working-copy/...` on the device folder.

## Baseline app CLI (from README)
```
python -m shield [--data-dir DIR] init | add-user | serve [--port N] | purge-expired | revoke <id>
```

## Hashes
- Handoff MANIFEST.sha256: 8/8 OK. v0.2.0 zip 1270ecdb… (28/28 inner OK). v0.1.0 f01b781a… (22/22 OK).
