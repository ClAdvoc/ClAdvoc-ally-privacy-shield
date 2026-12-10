"""Offline, source-based synthetic preview installer, not a production installer.
No dependency downloads, admin rights, OS policy changes, browser trust changes,
provider connections, or startup registration. Native release approval is separate.
"""
from __future__ import annotations
import argparse, hashlib, importlib.metadata, os, re, shlex, shutil, sys
from pathlib import Path, PurePosixPath

ROOT=Path(__file__).resolve().parents[1]
MANIFEST='MANIFEST.sha256'


def verified_files(root: Path):
    manifest=root/MANIFEST
    if manifest.is_symlink() or not manifest.is_file(): raise RuntimeError('Manifest missing or unsafe')
    lines=manifest.read_text(encoding='utf-8').splitlines(); seen=set(); out=[]
    if not 1<=len(lines)<=500: raise RuntimeError('Invalid manifest length')
    for line in lines:
        match=re.fullmatch(r'([a-f0-9]{64})  ([A-Za-z0-9_. /-]+)',line)
        if not match: raise RuntimeError('Invalid manifest entry')
        digest,name=match.groups(); p=PurePosixPath(name)
        if p.is_absolute() or any(x in ('','.','..') for x in name.split('/')) or name in seen or name==MANIFEST:
            raise RuntimeError('Unsafe manifest path')
        seen.add(name); src=root.joinpath(*p.parts)
        if any(x.is_symlink() for x in [src,*[root.joinpath(*p.parts[:i]) for i in range(1,len(p.parts))]]) or not src.is_file():
            raise RuntimeError('Missing or unsafe source file')
        if hashlib.sha256(src.read_bytes()).hexdigest()!=digest: raise RuntimeError('Source checksum mismatch: '+name)
        out.append((name,digest))
    required={'shield/__main__.py','shield/api.py','shield/documents.py','shield/ui/index.html','shield/schema.sql','requirements.txt','scripts/launch_preview.py','README.md'}
    if not required<=seen: raise RuntimeError('Incomplete preview manifest')
    return out


def check_runtime(root):
    if sys.version_info[:2]!=(3,13): raise RuntimeError('Preview requires Python 3.13')
    if sys.platform not in ('linux','darwin'): raise RuntimeError('Platform not approved for this preview')
    for line in (root/'requirements.txt').read_text().splitlines():
        if not line.strip() or line.startswith('#'): continue
        name,expected=line.split('==',1)
        try: actual=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError: raise RuntimeError('Missing reviewed local dependency: '+name) from None
        if actual!=expected: raise RuntimeError('Dependency version mismatch: '+name)


def install(root,dest):
    files=verified_files(root); check_runtime(root)
    dest=Path(dest).expanduser().absolute()
    if dest.exists() or dest.is_symlink(): raise RuntimeError('Destination already exists; never overwrite')
    if not dest.parent.is_dir() or dest.parent.is_symlink(): raise RuntimeError('Destination parent must be an existing non-symlink directory')
    # This preview uses a new private directory and a distinct vault, never existing company data.
    dest.mkdir(mode=0o700)
    try:
        for name,digest in files:
            target=dest/name; target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
            shutil.copyfile(root/name,target)
            if hashlib.sha256(target.read_bytes()).hexdigest()!=digest: raise RuntimeError('Installed file checksum mismatch')
            target.chmod(0o600)
        shutil.copyfile(root/MANIFEST,dest/MANIFEST); (dest/MANIFEST).chmod(0o600)
        launcher=dest/('Start Ally Privacy Shield.command' if sys.platform=='darwin' else 'start-preview.sh')
        launcher.write_text('#!/bin/sh\nset -eu\ncd -- "$(dirname -- "$0")"\nexec '+shlex.quote(sys.executable)+' scripts/launch_preview.py "$@"\n')
        launcher.chmod(0o700)
        verified_files(dest)
        return launcher
    except BaseException:
        shutil.rmtree(dest); raise


def main():
    p=argparse.ArgumentParser(description='Install a synthetic-only local engineering preview')
    p.add_argument('--destination',type=Path,required=True)
    p.add_argument('--synthetic-preview',action='store_true',required=True,help='Required acknowledgement; not authorized for real claim data')
    a=p.parse_args(); os.umask(0o077)
    try: launcher=install(ROOT,a.destination)
    except (OSError,RuntimeError,ValueError) as e: p.exit(1,'Installation blocked: '+str(e)+'\n')
    print('Synthetic-only preview copied and verified. No production installation performed.')
    print('Local launcher:',launcher)

if __name__=='__main__': main()
