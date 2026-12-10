"""Start the verified, synthetic-only preview on loopback. No real claims."""
import argparse, os, sys, webbrowser
from pathlib import Path
from install_preview import verified_files, check_runtime
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from shield.store import Store


def main():
    p=argparse.ArgumentParser(description='Ally Privacy Shield engineering preview')
    p.add_argument('--port',type=int,default=8765)
    p.add_argument('--no-browser',action='store_true')
    a=p.parse_args()
    if not 1024<=a.port<=65535: p.error('Port must be 1024-65535')
    os.umask(0o077); verified_files(ROOT); check_runtime(ROOT)
    vault=Store(ROOT/'preview-vault'); vault.initialize(); vault.purge()
    with vault.tx() as c:
        existing=c.execute('SELECT count(*) FROM principals WHERE revoked=0').fetchone()[0]
    if not existing:
        _,token=vault.add_user()
        print('New local test access token (displayed once):',token,flush=True)
        print('Store privately in an approved local password manager. Never send to AI.',flush=True)
    url=f'http://127.0.0.1:{a.port}/'
    print('SYNTHETIC DATA ONLY. External AI transmission is disabled.',flush=True)
    print('Open',url,flush=True)
    if not a.no_browser:
        # Launch a local-only page. A browser opening before the service starts
        # may require one refresh. Never open or authenticate to an AI provider.
        import threading,time
        def open_local():
            time.sleep(0.7); webbrowser.open(url)
        threading.Thread(target=open_local,daemon=True).start()
    import uvicorn
    from shield.api import create_app
    uvicorn.run(create_app(vault.root,a.port),host='127.0.0.1',port=a.port,access_log=False,log_level='critical',proxy_headers=False,server_header=False,limit_concurrency=32,timeout_keep_alive=5)

if __name__=='__main__': main()
