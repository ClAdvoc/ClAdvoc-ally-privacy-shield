import argparse, os
from pathlib import Path
from .store import Store


def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description='Synthetic-only local Ally Privacy Shield')
    p.add_argument('--data-dir',type=Path,default=Path.home()/'.ally-privacy-shield')
    sub=p.add_subparsers(dest='command',required=True)
    sub.add_parser('init'); sub.add_parser('add-user'); sub.add_parser('purge-expired')
    r=sub.add_parser('revoke'); r.add_argument('user_id')
    s=sub.add_parser('serve'); s.add_argument('--port',type=int,default=8765)
    # ponytail: default loopback-only. Pass the device's Tailscale IP (100.x) to reach it from a
    # phone; never 0.0.0.0 on an untrusted LAN. The boundary still requires Host 127.0.0.1:<port> +
    # a Bearer token, so binding the Tailscale interface only exposes it to the owner's own devices.
    s.add_argument('--host',default='127.0.0.1')
    a=p.parse_args(); store=Store(a.data_dir); store.initialize()
    if a.command=='init': print('Local vault initialized.')
    elif a.command=='add-user':
        user,token=store.add_user(); print('User ID:',user); print('One-time displayed access token:',token); print('Keep private; do not paste into external AI.')
    elif a.command=='revoke': store.revoke(a.user_id); print('User revoked; cases deleted logically.')
    elif a.command=='purge-expired': print('Expired cases, reviews removed:',store.purge())
    elif a.command=='serve':
        import uvicorn
        from .api import create_app
        store.purge(); uvicorn.run(create_app(a.data_dir,a.port),host=a.host,port=a.port,access_log=False,log_level='critical',proxy_headers=False,server_header=False,limit_concurrency=32,timeout_keep_alive=5)

if __name__=='__main__': main()
