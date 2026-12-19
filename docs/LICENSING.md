# Licensing & SBOM — Ally Privacy Shield 0.2.0

Generated offline from installed package metadata (`scripts/gen_sbom.py`). Machine-readable: `docs/SBOM.json` (CycloneDX 1.5).
Scope is the dependency closure of `requirements.txt` (runtime) and the extra direct packages in `requirements-dev.txt` (dev/test only).
Experimental venv packages not in either file (playwright, onnxruntime, huggingface_hub, numpy, …) are NOT product runtime dependencies and are excluded.

## Runtime dependencies

| Package | Version | License |
|---|---|---|
| annotated-doc | 0.0.7 | MIT |
| annotated-types | 0.8.0 | MIT |
| anyio | 4.16.0 | MIT |
| cffi | 2.1.1 | MIT-0 |
| click | 8.5.1 | BSD-3-Clause |
| cryptography | 46.0.4 | Apache-2.0 OR BSD-3-Clause |
| defusedxml | 0.7.1 | Python Software Foundation License |
| fastapi | 0.128.2 | MIT |
| h11 | 0.16.0 | MIT License |
| idna | 3.21 | BSD-3-Clause |
| pycparser | 3.12 | BSD-3-Clause |
| pydantic | 2.13.5 | MIT |
| pydantic-core | 2.46.5 | MIT |
| pypdf | 5.9.0 | BSD-3-Clause |
| starlette | 0.50.0 | BSD-3-Clause |
| typing-extensions | 4.16.0 | PSF-2.0 |
| typing-inspection | 0.4.5 | MIT |
| uvicorn | 0.48.0 | BSD-3-Clause |

## Browser extension — bundled vendor libraries (shipped in the CRX)

These are bundled under `extension/vendor/` and run entirely in the browser (no network fetch). All permissive.

| Package | Version | License |
|---|---|---|
| pdfjs-dist (pdf.js) | 3.32.2 | Apache-2.0 |
| tesseract.js | 5.1.1 | Apache-2.0 |
| tesseract.js-core | 5.1.1 | Apache-2.0 |
| tessdata_fast eng.traineddata | 4.1.0 | Apache-2.0 |
| fflate | 0.8.2 | MIT |

## Dev / test only (not shipped at runtime)

| Package | Version | License |
|---|---|---|
| certifi | 2026.11.20 | Mozilla Public License 2.0 (MPL 2.0) |
| httpcore | 1.0.9 | BSD-3-Clause |
| httpx | 0.28.1 | BSD License |
| iniconfig | 2.3.1 | MIT |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |
| pluggy | 1.7.0 | MIT License |
| pygments | 2.21.0 | BSD-2-Clause |
| pytest | 9.0.2 | MIT |

## Owner review flags
All resolved licenses are permissive (MIT / BSD / Apache-2.0 / PSF / MPL-2.0 family). Confirm before commercial release.

_Not legal advice. Transitive hashes and CVE clearance are a separate pre-production gate (see docs/RELEASE_GATES.md)._
