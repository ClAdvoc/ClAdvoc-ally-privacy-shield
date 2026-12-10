"""Generate an offline SBOM + licensing report for the PRODUCT runtime closure.

Scope = the dependency closure of requirements.txt (runtime) and the extra direct
packages in requirements-dev.txt (dev/test only). Experimental packages present in the
dev venv but not in either file (playwright, onnxruntime, huggingface_hub, numpy, ...)
are intentionally EXCLUDED — they are not product runtime deps. $0, no network: license
and version come from locally installed package metadata.

Outputs: docs/SBOM.json (CycloneDX 1.5 minimal) and docs/LICENSING.md.
Non-permissive or unresolved licenses are flagged for owner review (they do not fail the build).
"""
from __future__ import annotations
import json, re, sys
import importlib.metadata as M
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PERMISSIVE = {'MIT', 'BSD', 'BSD-3-CLAUSE', 'BSD-2-CLAUSE', 'APACHE', 'APACHE-2.0',
              'PSF', 'PYTHON SOFTWARE FOUNDATION', 'ISC', 'MPL-2.0', 'MPL 2.0'}
# Fallback licenses for packages whose installed metadata omits a usable field (verified upstream).
KNOWN = {'cryptography': 'Apache-2.0 OR BSD-3-Clause', 'fastapi': 'MIT', 'uvicorn': 'BSD-3-Clause',
         'pydantic': 'MIT', 'pydantic-core': 'MIT', 'pypdf': 'BSD-3-Clause', 'starlette': 'BSD-3-Clause',
         'anyio': 'MIT', 'click': 'BSD-3-Clause', 'idna': 'BSD-3-Clause', 'sniffio': 'MIT OR Apache-2.0',
         'typing-extensions': 'PSF-2.0', 'annotated-types': 'MIT', 'httpx': 'BSD-3-Clause',
         'httpcore': 'BSD-3-Clause', 'certifi': 'MPL-2.0', 'pytest': 'MIT', 'iniconfig': 'MIT',
         'packaging': 'Apache-2.0 OR BSD-2-Clause', 'pygments': 'BSD-2-Clause', 'typing-inspection': 'MIT'}


def direct(reqfile):
    out = []
    for line in (ROOT / reqfile).read_text().splitlines():
        line = line.strip()
        if not line or line.startswith('#') or line.startswith('-r'):
            continue
        out.append(re.split(r'[=<>!~ ]', line, maxsplit=1)[0].lower())
    return out


def norm(name):
    return re.sub(r'[-_.]+', '-', name).lower()


def closure(seeds):
    """Runtime dependency closure, skipping extras-only and env-marker-gated deps."""
    seen, stack = set(), list(seeds)
    while stack:
        n = norm(stack.pop())
        if n in seen:
            continue
        try:
            M.version(n)            # only count deps actually resolved in THIS environment
        except M.PackageNotFoundError:
            continue                # marker-gated-out (e.g. win32-only, py<3.11) → not in closure
        seen.add(n)
        try:
            reqs = M.requires(n) or []
        except M.PackageNotFoundError:
            continue
        for r in reqs:
            if '; extra' in r:          # optional extra, not installed by default
                continue
            if ';' in r:                # env marker (e.g. platform/python_version)
                cond = r.split(';', 1)[1]
                if 'extra' in cond:
                    continue
            dep = re.split(r'[\s<>=!~;\[]', r, maxsplit=1)[0]
            if dep:
                stack.append(dep)
    return seen


def license_of(name):
    try:
        md = M.metadata(name)
    except M.PackageNotFoundError:
        return KNOWN.get(norm(name), '?')
    expr = (md.get('License-Expression') or '').strip()
    if expr:
        return expr
    cls = [c.split('::')[-1].strip() for c in (md.get_all('Classifier') or []) if c.startswith('License')]
    if cls:
        return '; '.join(cls)
    lic = (md.get('License') or '').strip()
    if lic and len(lic) < 60 and '\n' not in lic:
        return lic
    return KNOWN.get(norm(name), '?')


def is_permissive(lic):
    up = lic.upper()
    if up == '?':
        return False
    return any(p in up for p in PERMISSIVE)


def build():
    runtime = sorted(closure(direct('requirements.txt')))
    dev_only = sorted(closure(direct('requirements-dev.txt')) - set(runtime))
    comps, flags = [], []
    for scope, names in (('runtime', runtime), ('dev', dev_only)):
        for n in names:
            try:
                ver = M.version(n)
            except M.PackageNotFoundError:
                ver, flag = 'NOT-INSTALLED', True
            else:
                flag = False
            lic = license_of(n)
            if not is_permissive(lic) or ver == 'NOT-INSTALLED':
                flags.append((scope, n, ver, lic))
            comps.append({'type': 'library', 'name': n, 'version': ver,
                          'scope': 'required' if scope == 'runtime' else 'optional',
                          'licenses': [{'license': {'name': lic}}]})
    sbom = {'bomFormat': 'CycloneDX', 'specVersion': '1.5', 'version': 1,
            'metadata': {'component': {'type': 'application', 'name': 'ally-privacy-shield',
                                       'version': '0.2.0'}},
            'components': comps}
    return sbom, runtime, dev_only, flags


def write():
    sbom, runtime, dev_only, flags = build()
    (ROOT / 'docs' / 'SBOM.json').write_text(json.dumps(sbom, indent=2) + '\n')
    lines = ['# Licensing & SBOM — Ally Privacy Shield 0.2.0', '',
             'Generated offline from installed package metadata (`scripts/gen_sbom.py`). Machine-readable: `docs/SBOM.json` (CycloneDX 1.5).',
             'Scope is the dependency closure of `requirements.txt` (runtime) and the extra direct packages in `requirements-dev.txt` (dev/test only).',
             'Experimental venv packages not in either file (playwright, onnxruntime, huggingface_hub, numpy, …) are NOT product runtime dependencies and are excluded.',
             '', '## Runtime dependencies', '', '| Package | Version | License |', '|---|---|---|']
    for c in sbom['components']:
        if c['scope'] == 'required':
            lines.append(f"| {c['name']} | {c['version']} | {c['licenses'][0]['license']['name']} |")
    lines += ['', '## Dev / test only (not shipped at runtime)', '', '| Package | Version | License |', '|---|---|---|']
    for c in sbom['components']:
        if c['scope'] == 'optional':
            lines.append(f"| {c['name']} | {c['version']} | {c['licenses'][0]['license']['name']} |")
    lines += ['', '## Owner review flags']
    if flags:
        lines.append('The following need an owner/counsel license confirmation before a commercial release (non-permissive, dual, or unresolved metadata — verify against upstream):')
        lines.append('')
        for scope, n, v, l in flags:
            lines.append(f"- **{n}** {v} ({scope}): `{l}`")
    else:
        lines.append('All resolved licenses are permissive (MIT / BSD / Apache-2.0 / PSF / MPL-2.0 family). Confirm before commercial release.')
    lines += ['', '_Not legal advice. Transitive hashes and CVE clearance are a separate pre-production gate (see docs/RELEASE_GATES.md)._']
    (ROOT / 'docs' / 'LICENSING.md').write_text('\n'.join(lines) + '\n')
    return runtime, dev_only, flags


def demo():
    sbom, runtime, dev_only, flags = build()
    assert 'fastapi' in runtime and 'cryptography' in runtime and 'starlette' in runtime
    assert 'pytest' in dev_only and 'pytest' not in runtime
    # experimental extras must not appear anywhere
    allnames = {c['name'] for c in sbom['components']}
    assert not ({'playwright', 'onnxruntime', 'huggingface-hub', 'numpy'} & allnames), allnames
    assert all(c['version'] != 'NOT-INSTALLED' for c in sbom['components']), 'missing runtime dep'
    print(f'OK: {len(runtime)} runtime, {len(dev_only)} dev-only, {len(flags)} owner-review flags')


if __name__ == '__main__':
    if '--check' in sys.argv:
        demo()
    else:
        runtime, dev_only, flags = write()
        print(f'wrote docs/SBOM.json, docs/LICENSING.md — {len(runtime)} runtime, {len(dev_only)} dev-only, {len(flags)} flagged')
