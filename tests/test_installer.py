import importlib.util, hashlib, os, shutil, subprocess, sys, tempfile, socket, time, urllib.request, json, re
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('install_preview',ROOT/'scripts/install_preview.py')
installer=importlib.util.module_from_spec(spec); spec.loader.exec_module(installer)


def test_verified_copy_and_live_installed_application(tmp_path):
    if sys.platform!='linux': pytest.skip('Linux installer verification; native endpoints separately gated')
    dest=tmp_path/'preview with spaces'; launcher=installer.install(ROOT,dest)
    assert launcher.is_file() and installer.verified_files(dest)
    assert not (dest/'preview-vault').exists()
    with pytest.raises(RuntimeError,match='already exists'): installer.install(ROOT,dest)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
    proc=subprocess.Popen([str(launcher),'--port',str(port),'--no-browser'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        first=proc.stdout.readline(); assert 'New local test access token' in first
        token=first.rstrip().split(': ',1)[1]
        assert len(token)>=40
        for _ in range(100):
            try:
                req=urllib.request.Request(f'http://127.0.0.1:{port}/api/v1/status',headers={'Authorization':'Bearer '+token})
                with opener.open(req,timeout=2) as r: data=json.load(r)
                break
            except OSError: time.sleep(0.1)
        else: raise AssertionError('Installed service did not start')
        assert data['mode']=='synthetic_only' and data['egress']=='disabled'
        assert set(data['local_import'])=={'txt','pdf','docx','xlsx'}
        assert (dest/'preview-vault'/'vault.sqlite3').exists()
        assert not (dest/'preview-vault').stat().st_mode & 0o077
    finally:
        proc.terminate(); proc.wait(timeout=10)
        proc.stdout.close(); proc.stderr.close()


def test_tampered_source_blocked(tmp_path):
    root=tmp_path/'copy'; shutil.copytree(ROOT,root,ignore=shutil.ignore_patterns('__pycache__','.pytest_cache','preview-vault'))
    (root/'shield/api.py').write_text('changed')
    with pytest.raises(RuntimeError,match='checksum mismatch'): installer.verified_files(root)
    dest=tmp_path/'must-not-exist'
    with pytest.raises(RuntimeError,match='checksum mismatch'): installer.install(root,dest)
    assert not dest.exists()


def test_unsafe_manifest_path_blocked(tmp_path):
    (tmp_path/'MANIFEST.sha256').write_text('a'*64+'  ../outside\n')
    with pytest.raises(RuntimeError,match='Unsafe manifest path'): installer.verified_files(tmp_path)
