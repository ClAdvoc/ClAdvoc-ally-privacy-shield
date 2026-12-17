import re, sqlite3, json, socket
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi.testclient import TestClient
from shield.api import create_app
from shield.policy import RulesDetector, Span, sanitize, Blocked, TOKEN
from shield.store import Store

BASE='http://127.0.0.1:8765'
ACK={'synthetic_only':True}
FIXTURE=Path(__file__).parents[1]/'fixtures'/'synthetic_claim.txt'
TEXT=FIXTURE.read_text()
VALUES=['Jordan Example','123 Example Avenue','claimant@example.invalid','202-555-0147','CLM-FAKE-2026-000123','POL-FAKE-FL-000987','MTG-FAKE-000654']
KNOWN=[{'kind':'PERSON','value':VALUES[0]},{'kind':'ADDRESS','value':VALUES[1]}]

@pytest.fixture
def env(tmp_path):
    root=tmp_path/'private'
    app=create_app(root)
    store=app.state.store
    uid,token=store.add_user(); other,second=store.add_user()
    c=TestClient(app,base_url=BASE,raise_server_exceptions=False)
    return c,store,uid,{'Authorization':'Bearer '+token},{'Authorization':'Bearer '+second}

def new(c,h):
    r=c.post('/api/v1/cases',json=ACK,headers=h)
    assert r.status_code==201,r.text
    return r.json()['id']
def prep(c,h,cid,text=TEXT,ids=KNOWN,**extra):
    return c.post(f'/api/v1/cases/{cid}/prepare',headers=h,json={**ACK,'text':text,'identifiers':ids,'provider':'ChatGPT',**extra})
def release(c,h,cid,rid,**extra):
    return c.post(f'/api/v1/cases/{cid}/reviews/{rid}/simulate',headers=h,json={**ACK,'reviewed':True,**extra})
def restore(c,h,cid,text):
    return c.post(f'/api/v1/cases/{cid}/restore',headers=h,json={**ACK,'text':text})

def test_end_to_end_exact_and_fidelity(env):
    c,_,_,h,_=env; cid=new(c,h); r=prep(c,h,cid); assert r.status_code==200,r.text
    p=r.json(); candidate=p['candidate']; assert p['state']=='review_required'; assert sum(p['counts'].values())==7
    assert not any(x in candidate for x in VALUES)
    assert 'August 12, 2026.' in candidate and '$250,000. Deductible: $2,500.' in candidate
    assert 'Carrier alleges repeated seepage and leakage.' in candidate
    out=release(c,h,cid,p['review_id']); assert out.status_code==200; assert out.json()['outbound_payload']==candidate
    assert out.json()['network_request'] is False
    result=restore(c,h,cid,candidate); assert result.status_code==200; assert result.json()['restored']==TEXT

def test_stable_mapping_and_claim_isolation(env):
    c,_,_,h,h2=env; a=new(c,h); b=new(c,h); d=new(c,h2)
    x=prep(c,h,a).json()['candidate']; y=prep(c,h,a).json()['candidate']; z=prep(c,h,b).json()['candidate']; w=prep(c,h2,d).json()['candidate']
    assert x==y and x!=z and x!=w
    assert restore(c,h,b,x).status_code==422
    assert restore(c,h2,d,x).status_code==422
    assert restore(c,h2,a,x).status_code==404
    assert prep(c,h2,a).status_code==404
    assert c.delete('/api/v1/cases/'+a,headers=h2).status_code==404
    assert [r['id'] for r in c.get('/api/v1/cases',headers=h2).json()]==[d]

def test_known_values_reused(env):
    c,_,_,h,_=env; cid=new(c,h); a=prep(c,h,cid).json()['candidate']
    r=prep(c,h,cid,'Draft a note to Jordan Example.',ids=[])
    assert r.status_code==200,r.text
    assert VALUES[0] not in r.json()['candidate']
    assert TOKEN.findall(a)[0] in r.json()['candidate']

@pytest.mark.parametrize('text', ['SSN: 000-00-0000','api_key: sk-test-NOTREAL-ALLY-000001','Bank account: FAKE-000123','Passport: TEST-000123','Card number: 4111 1111 1111 1111','Attorney-client privileged','password: fakepassword','-----BEGIN PRIVATE KEY-----','Text\u200bwith zero width','Text [[ALLY_PERSON_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa]]',''])
def test_prohibited_and_encoding(env,text):
    c,s,_,h,_=env; cid=new(c,h); r=prep(c,h,cid,text,ids=[])
    assert r.status_code==422,r.text; assert 'candidate' not in r.json(); assert 'review_id' not in r.json()
    with s.tx() as db:
        assert db.execute('SELECT count(*) FROM mappings').fetchone()[0]==0
        assert db.execute('SELECT count(*) FROM reviews').fetchone()[0]==0

def test_blocked_mixed_data_rolls_back(env):
    c,s,_,h,_=env; cid=new(c,h); r=prep(c,h,cid,TEXT+'\nSSN: 000-00-0000')
    assert r.status_code==422
    with s.tx() as db: assert db.execute('SELECT count(*) FROM mappings').fetchone()[0]==0

def test_ack_and_schema(env):
    c,_,_,h,_=env; cid=new(c,h)
    assert c.post('/api/v1/cases',headers=h,json={'synthetic_only':False}).status_code==403
    assert prep(c,h,cid,synthetic_only=False).status_code==403
    r=prep(c,h,cid,provider='https://example.invalid/private'); assert r.status_code==422 and 'example.invalid' not in r.text
    r=prep(c,h,cid,unrecognized='UNEXPECTED-SECRET'); assert r.status_code==422 and 'UNEXPECTED-SECRET' not in r.text
    assert prep(c,h,cid,text='a'*100001).status_code==422

def test_review_requires_confirmation_and_single_use(env):
    c,_,_,h,h2=env; cid=new(c,h); p=prep(c,h,cid).json(); rid=p['review_id']
    assert release(c,h,cid,rid,reviewed=False).status_code==403
    assert release(c,h,cid,rid,synthetic_only=False).status_code==403
    assert release(c,h,cid,rid,text='unscreened').status_code==422
    assert release(c,h2,cid,rid).status_code==404
    assert release(c,h,cid,rid).status_code==200
    assert release(c,h,cid,rid).status_code==409

def test_atomic_simulation(env):
    c,_,_,h,_=env; cid=new(c,h); rid=prep(c,h,cid).json()['review_id']
    with ThreadPoolExecutor(2) as pool:
        codes=list(pool.map(lambda _:release(c,h,cid,rid).status_code,range(2)))
    assert sorted(codes)==[200,409]

def test_expiration_and_purge(env):
    c,s,_,h,_=env; cid=new(c,h); rid=prep(c,h,cid).json()['review_id']
    with s.tx() as db: db.execute('UPDATE reviews SET expires_at=0 WHERE id=?',(rid,))
    assert release(c,h,cid,rid).status_code==404
    assert s.purge()==(0,1)
    with s.tx() as db: db.execute('UPDATE cases SET expires_at=0 WHERE id=?',(cid,))
    assert prep(c,h,cid).status_code==404
    assert c.get('/api/v1/cases',headers=h).json()==[]
    assert s.purge()[0]==1
    with s.tx() as db: assert db.execute('SELECT count(*) FROM mappings').fetchone()[0]==0

def test_delete_and_revoke(env):
    c,s,uid,h,_=env; cid=new(c,h); p=prep(c,h,cid).json()
    assert c.delete('/api/v1/cases/'+cid,headers=h).status_code==200
    assert release(c,h,cid,p['review_id']).status_code==404
    with s.tx() as db: assert db.execute('SELECT count(*) FROM mappings').fetchone()[0]==0
    other=new(c,h); prep(c,h,other); s.revoke(uid)
    assert c.get('/api/v1/cases',headers=h).status_code==401
    with s.tx() as db: assert db.execute('SELECT count(*) FROM cases WHERE owner_id=?',(uid,)).fetchone()[0]==0

def test_at_rest_ciphertext_and_metadata(env):
    c,s,_,h,_=env; cid=new(c,h); prep(c,h,cid)
    for path in s.root.iterdir():
        if path.is_file():
            raw=path.read_bytes(); assert not any(v.encode() in raw for v in VALUES)
    events=c.get('/api/v1/events',headers=h).json(); assert events and not any(v in json.dumps(events) for v in VALUES)
    with s.tx() as db:
        rows=db.execute('SELECT sealed FROM mappings').fetchall(); assert len(rows)==7 and all(len(row[0])>28 for row in rows)

def test_tampered_ciphertext_fails_closed(env):
    c,s,_,h,_=env; cid=new(c,h); p=prep(c,h,cid).json()
    with s.tx() as db: db.execute('UPDATE reviews SET sealed=? WHERE id=?',(b'corrupt',p['review_id']))
    r=release(c,h,cid,p['review_id']); assert r.status_code==503 and 'outbound_payload' not in r.json()

def test_unknown_token_rejected(env):
    c,_,_,h,_=env; cid=new(c,h)
    assert restore(c,h,cid,'[[ALLY_PERSON_'+('a'*32)+']]').status_code==422
    assert restore(c,h,cid,'[[ALLY_PERSON_invalid]]').status_code==422

def test_http_boundary(env):
    c,_,_,h,_=env
    assert c.get('/api/v1/status').status_code==401
    assert c.get('/api/v1/status',headers={**h,'Host':'evil.example'}).status_code==403
    assert c.get('/api/v1/status',headers={**h,'Origin':'https://evil.example'}).status_code==403
    assert c.get('/api/v1/status',headers={**h,'Origin':'chrome-extension://abcdefghijklmnopabcdefghijklmnop'}).status_code==200  # extension client admitted; auth still required
    assert c.post('/api/v1/cases',headers=h,files={'file':('claim.pdf',b'raw data')}).status_code==415
    assert c.post('/api/v1/cases',headers={**h,'Content-Type':'application/json','Content-Encoding':'gzip'},content=b'{}').status_code==415
    assert c.post('/api/v1/cases',headers={**h,'Content-Type':'application/json'},content=b'{"synthetic_only":true,"synthetic_only":false}').status_code==400
    assert c.post('/api/v1/cases',headers={**h,'Content-Type':'application/json'},content=b' '*1000001).status_code==413
    assert c.post('/api/v1/cases',headers={**h,'Content-Type':'application/json'},content=b'{"synthetic_only":NaN}').status_code==400
    root=c.get('/'); assert root.status_code==200 and root.headers['cache-control']=='no-store'
    assert "default-src 'none'" in root.headers['content-security-policy']
    assert c.get('/docs').status_code==404
    assert c.get('/ui/app.js').status_code==200
    assert c.get('/ui/style.css').status_code==200
    assert c.post('/v1/chat/completions',headers=h,json={}).status_code==404

def test_detector_failure_no_candidate(tmp_path):
    class Broken:
        def scan(self,*args): raise RuntimeError('UNSAFE_RAW_DEBUG_DETAIL')
    app=create_app(tmp_path/'private',detector=Broken()); s=app.state.store; _,t=s.add_user(); h={'Authorization':'Bearer '+t}
    c=TestClient(app,base_url=BASE,raise_server_exceptions=False); cid=new(c,h); r=prep(c,h,cid)
    assert r.status_code==503 and 'UNSAFE_RAW_DEBUG_DETAIL' not in r.text and 'candidate' not in r.json()
    with s.tx() as db: assert db.execute('SELECT count(*) FROM reviews').fetchone()[0]==0

def test_no_network_during_local_flow(env,monkeypatch):
    c,_,_,h,_=env
    def forbidden(*args,**kwargs): raise AssertionError('network attempted')
    monkeypatch.setattr(socket.socket,'connect',forbidden); monkeypatch.setattr(socket,'create_connection',forbidden)
    cid=new(c,h); p=prep(c,h,cid).json(); assert release(c,h,cid,p['review_id']).json()['network_request'] is False
    assert restore(c,h,cid,p['candidate']).json()['restored']==TEXT

def test_overlapping_spans_do_not_leak_tail():
    class Overlap:
        def scan(self,text,known): return [Span(0,5,'PERSON'),Span(3,9,'ADDRESS')] if text=='ABCDEFGHI.' else []
    out,counts=sanitize('ABCDEFGHI.',[],Overlap(),lambda k,v:'[[ALLY_'+k+'_'+('a'*32)+']]')
    assert out=='[[ALLY_IDENTIFIER_'+('a'*32)+']].' and counts=={'IDENTIFIER':1}

def test_detector_span_invalid_and_residual():
    class Invalid:
        def scan(self,*args):return [Span(-1,10,'PERSON')]
    with pytest.raises(RuntimeError):sanitize('synthetic',[],Invalid(),lambda *a:'token')
    class Residual:
        def scan(self,text,known): return [Span(0,1,'PERSON')]
    with pytest.raises(Blocked):sanitize('synthetic',[],Residual(),lambda *a:'[[ALLY_PERSON_'+('a'*32)+']]')

def test_legal_control_phrases_are_unchanged(env):
    c,_,_,h,_=env; cid=new(c,h); text='Claim-related costs and policy-based coverage are not mortgage-related charges. See Section I, $12,345.67.'
    result=prep(c,h,cid,text,ids=[]); assert result.status_code==200,result.text
    assert result.json()['candidate']==text

def test_contiguous_ssn_label_is_blocked(env):
    c,_,_,h,_=env; cid=new(c,h); r=prep(c,h,cid,'SSN: 000000000',ids=[])
    assert r.status_code==422 and 'SSN' in r.json()['reasons']

def test_review_capacity_is_fail_closed(env):
    c,s,uid,h,_=env; cid=new(c,h); now=s.now()
    with s.tx() as db:
        for i in range(100):
            rid=s.uid(); db.execute('INSERT INTO reviews VALUES(?,?,?,?,?,?,?,?,?,?)',(rid,cid,uid,'ChatGPT',s.seal('fixture','review',uid,cid,rid),now,now+900,'pending','synthetic-policy-1',0))
    r=prep(c,h,cid); assert r.status_code==429 and 'candidate' not in r.json()

def test_stale_policy_version_blocks_release(env):
    c,s,_,h,_=env; cid=new(c,h); rid=prep(c,h,cid).json()['review_id']
    with s.tx() as db: db.execute("UPDATE reviews SET policy_version='SUPERSEDED' WHERE id=?",(rid,))
    r=release(c,h,cid,rid); assert r.status_code==409 and 'outbound_payload' not in r.json()
