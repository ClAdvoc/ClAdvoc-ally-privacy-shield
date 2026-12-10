"""End-to-end smoke through real loopback HTTP; no AI service calls."""
import json, socket, subprocess, sys, tempfile, time, urllib.request, urllib.error
from pathlib import Path
from shield.store import Store

ROOT=Path(__file__).resolve().parents[1]
TEXT=(ROOT/'fixtures'/'synthetic_claim.txt').read_text()

def main():
    with tempfile.TemporaryDirectory() as tmp:
        store=Store(Path(tmp)/'vault'); store.initialize(); _,token=store.add_user()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
        base=f'http://127.0.0.1:{port}'
        proc=subprocess.Popen([sys.executable,'-m','shield','--data-dir',str(store.root),'serve','--port',str(port)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        # Ignore proxy environment variables for this local test only.
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        def call(path,method='GET',data=None,expected=200,auth=True):
            headers={'Authorization':'Bearer '+token} if auth else {}
            if data is not None: headers['Content-Type']='application/json'
            req=urllib.request.Request(base+path,method=method,headers=headers,data=None if data is None else json.dumps(data).encode())
            try:
                with opener.open(req,timeout=5) as response:
                    code=response.status; raw=response.read(); typ=response.headers.get('Content-Type','')
            except urllib.error.HTTPError as err:
                code=err.code; raw=err.read(); typ=err.headers.get('Content-Type','')
            assert code==expected,(path,code,expected)
            return json.loads(raw) if 'application/json' in typ else raw
        try:
            for _ in range(100):
                try: assert b'Privacy Shield' in call('/',auth=False); break
                except OSError: time.sleep(.1)
            else: raise RuntimeError('Local service did not start')
            assert b'fetch(' in call('/ui/app.js',auth=False)
            assert b'.panel' in call('/ui/style.css',auth=False)
            assert call('/api/v1/status')['egress']=='disabled'
            assert call('/api/v1/status',auth=False,expected=401)['detail']=='AUTH_REQUIRED'
            cid=call('/api/v1/cases','POST',{'synthetic_only':True},201)['id']
            prefix='/api/v1/cases/'+cid
            review=call(prefix+'/prepare','POST',{'synthetic_only':True,'text':TEXT,'provider':'ChatGPT','identifiers':[{'kind':'PERSON','value':'Jordan Example'},{'kind':'ADDRESS','value':'123 Example Avenue'}]})
            assert sum(review['counts'].values())==7
            candidate=review['candidate']; assert 'Jordan Example' not in candidate and '$250,000' in candidate
            result=call(prefix+'/reviews/'+review['review_id']+'/simulate','POST',{'synthetic_only':True,'reviewed':True})
            assert result['outbound_payload']==candidate and result['network_request'] is False
            assert call(prefix+'/restore','POST',{'synthetic_only':True,'text':candidate})['restored']==TEXT
            assert call(prefix+'/prepare','POST',{'synthetic_only':True,'text':'SSN: 000-00-0000','provider':'Claude'},422)['state']=='blocked'
            assert call(prefix,'DELETE')['deleted'] is True
            print('PASS: real loopback HTTP server, UI assets, auth, 7 replacements, exact simulated payload, restoration, blocking, deletion.')
        finally:
            proc.terminate(); proc.wait(timeout=10)

if __name__=='__main__':main()
