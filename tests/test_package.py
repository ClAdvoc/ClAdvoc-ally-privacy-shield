import io, zipfile, importlib.util
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('aps_package', ROOT / 'deploy/package.py')
pkg = importlib.util.module_from_spec(spec); spec.loader.exec_module(pkg)


def test_self_check_passes():
    pkg.demo()  # reproducible + embedded manifest verifies embedded sources, all editions


@pytest.mark.parametrize('edition', pkg.EDITIONS)
def test_bundle_is_reproducible_and_scoped(edition):
    a, b = pkg.build(edition), pkg.build(edition)
    assert a == b
    with zipfile.ZipFile(io.BytesIO(a)) as z:
        names = z.namelist()
    root = 'ally-privacy-shield/'
    assert root + 'shield/api.py' in names and root + 'MANIFEST.sha256' in names
    assert any(n.startswith(root + 'deploy/' + edition + '/') for n in names)
    # No other edition's docs leak into this bundle.
    for other in pkg.EDITIONS:
        if other != edition:
            assert not any(n.startswith(root + 'deploy/' + other + '/') for n in names)


def test_unknown_edition_rejected():
    with pytest.raises(ValueError):
        pkg.build('enterprise')


def test_stray_or_symlink_file_in_edition_dir_is_refused(tmp_path):
    # B1 regression: a non-doc file must be refused, and a symlink must never be bundled.
    edir = ROOT / 'deploy' / 'personal'
    stray = edir / '_b1probe.txt'
    link = edir / '_b1link.md'
    try:
        stray.write_text('secret-ish stray bytes')
        with pytest.raises(RuntimeError, match='non-doc'):
            pkg.build('personal')
        stray.unlink()
        link.symlink_to('/etc/hostname')
        blob = pkg.build('personal')  # symlink skipped, not followed
        import io, zipfile
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            assert not any('_b1link' in n for n in z.namelist())
    finally:
        for p in (stray, link):
            if p.is_symlink() or p.exists():
                p.unlink()
