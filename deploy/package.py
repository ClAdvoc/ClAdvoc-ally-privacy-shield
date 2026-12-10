"""Build deterministic, offline per-edition distribution bundles from the
manifest-verified source. No signing, no network, no store upload (all owner gates).

Each bundle is a reproducible .zip containing the authenticated source tree, its
MANIFEST.sha256, the verified mac/linux launchers, and the edition's deploy docs.
Reproducible: fixed mtime + sorted entries, so the same source yields the same bytes
and the same bundle sha256 (recorded alongside for integrity hand-off).

Windows execution is NOT bundled as a launcher: scripts/install_preview.check_runtime
only approves linux/darwin, and no Windows device is available to verify it here. The
.zip is portable; a Windows runtime launcher is a separate owner gate (see deploy/README.md).
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, io, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EDITIONS = ('personal', 'workforce', 'engineering')
EPOCH = (1980, 1, 1, 0, 0, 0)  # zip's minimum; deterministic, not "now"

_spec = importlib.util.spec_from_file_location('install_preview', ROOT / 'scripts/install_preview.py')
_installer = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_installer)


def _bundle_members(edition: str):
    """(arcname, bytes) pairs, sorted, for one edition. Source is manifest-verified."""
    if edition not in EDITIONS:
        raise ValueError('Unknown edition: ' + edition)
    members = {}
    for name, digest in _installer.verified_files(ROOT):  # raises on any checksum/path problem
        data = (ROOT / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise RuntimeError('Verified file changed under us: ' + name)
        members[name] = data
    members['MANIFEST.sha256'] = (ROOT / 'MANIFEST.sha256').read_bytes()
    # Verified launchers (same bodies install_preview writes on install).
    members['launchers/start-preview.sh'] = (
        b'#!/bin/sh\nset -eu\ncd -- "$(dirname -- "$0")/.."\nexec python3 scripts/launch_preview.py "$@"\n')
    members['launchers/Start Ally Privacy Shield.command'] = members['launchers/start-preview.sh']
    # Edition deploy docs (every file under deploy/<edition>/).
    edir = ROOT / 'deploy' / edition
    if not edir.is_dir():
        raise RuntimeError('Missing deploy docs for edition: ' + edition)
    base = edir.resolve()
    for f in sorted(edir.rglob('*')):
        # B1 fix: no symlinks, no escape out of the edition dir, docs allowlist only, no junk.
        if f.is_symlink() or not f.is_file():
            continue
        if not f.resolve().is_relative_to(base):
            raise RuntimeError('Doc path escapes edition dir: ' + str(f))
        rel = f.relative_to(ROOT / 'deploy')
        if any(part.startswith('.') or part == '__pycache__' for part in rel.parts):
            continue
        if f.suffix not in ('.md', '.json'):
            raise RuntimeError('Unexpected non-doc file in edition dir: ' + str(f))
        members['deploy/' + rel.as_posix()] = f.read_bytes()
    members['deploy/README.md'] = (ROOT / 'deploy' / 'README.md').read_bytes()
    return sorted(members.items())


def build(edition: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for arcname, data in _bundle_members(edition):
            info = zipfile.ZipInfo('ally-privacy-shield/' + arcname, date_time=EPOCH)
            info.create_system = 3            # B3: force POSIX so the bundle is byte-identical on any OS
            info.compress_type = zipfile.ZIP_DEFLATED
            exe = arcname.startswith('launchers/')  # B4: launchers need the executable bit
            info.external_attr = (0o755 if exe else 0o600) << 16
            z.writestr(info, data)
    return buf.getvalue()


def write(edition: str, outdir: Path) -> Path:
    outdir.mkdir(parents=True, exist_ok=True)
    blob = build(edition)
    out = outdir / f'ally-privacy-shield-{edition}.zip'
    out.write_bytes(blob)
    (outdir / (out.name + '.sha256')).write_text(
        hashlib.sha256(blob).hexdigest() + '  ' + out.name + '\n')
    return out


def demo():
    # Self-check: each edition builds, is reproducible, opens, carries the core files,
    # and the embedded MANIFEST still verifies the embedded sources.
    import tempfile
    for ed in EDITIONS:
        a, b = build(ed), build(ed)
        assert a == b, 'non-reproducible bundle: ' + ed
        with zipfile.ZipFile(io.BytesIO(a)) as z:
            names = z.namelist()
            root = 'ally-privacy-shield/'
            assert root + 'shield/api.py' in names
            assert root + 'MANIFEST.sha256' in names
            assert root + 'deploy/README.md' in names
            assert any(n.startswith(root + 'deploy/' + ed + '/') for n in names), 'missing edition docs: ' + ed
            man = z.read(root + 'MANIFEST.sha256').decode().splitlines()
            for line in man:
                digest, name = line.split('  ', 1)
                got = hashlib.sha256(z.read(root + name)).hexdigest()
                assert got == digest, 'embedded source fails its manifest: ' + name
    print('OK: all editions reproducible, verified, self-consistent')


def main():
    p = argparse.ArgumentParser(description='Build offline synthetic-only distribution bundles')
    p.add_argument('--edition', choices=EDITIONS + ('all',), default='all')
    p.add_argument('--out', type=Path, default=ROOT / 'dist')
    a = p.parse_args()
    eds = EDITIONS if a.edition == 'all' else (a.edition,)
    for ed in eds:
        out = write(ed, a.out)
        print('built', out, '(' + hashlib.sha256(out.read_bytes()).hexdigest()[:12] + ')')


if __name__ == '__main__':
    main()
