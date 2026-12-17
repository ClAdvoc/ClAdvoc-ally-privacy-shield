import json
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictStr
from .store import Store, Missing, Capacity
from .documents import DocumentRejected, decode_payload, isolated_extract, MAX_FILE
from . import __version__
from .policy import RulesDetector, Blocked, VERSION, MAX_TEXT, TOKEN, RESERVED, sanitize, validate_text
from .detect import CompositeDetector

UI=Path(__file__).with_name('ui')
MAX_BODY=1_000_000
PROVIDERS=('ChatGPT','Claude','Gemini','Other AI')

class StrictModel(BaseModel):
    model_config=ConfigDict(extra='forbid', strict=True)
class Ack(StrictModel):
    synthetic_only: StrictBool
class Identifier(StrictModel):
    kind: Literal['PERSON','ADDRESS','EMAIL','PHONE','CLAIM','POLICY','MORTGAGE','IDENTIFIER','CONFIDENTIAL']
    value: StrictStr=Field(min_length=2,max_length=200)
class Prepare(Ack):
    text: StrictStr=Field(min_length=1,max_length=MAX_TEXT)
    provider: Literal['ChatGPT','Claude','Gemini','Other AI']
    identifiers: list[Identifier]=Field(default_factory=list,max_length=100)
class ImportDocument(Ack):
    kind: Literal['txt','docx','xlsx','pdf']
    encoded: StrictStr=Field(min_length=4,max_length=((MAX_FILE+2)//3)*4)
class Release(Ack):
    reviewed: StrictBool
class Restore(Ack):
    text: StrictStr=Field(min_length=1,max_length=MAX_TEXT)
class MobileMask(Ack):
    text: StrictStr=Field(min_length=1,max_length=MAX_TEXT)
    identifiers: list[Identifier]=Field(default_factory=list,max_length=100)


def error(code, status): return HTTPException(status_code=status,detail=code)
def require_ack(body):
    if not body.synthetic_only: raise error('SYNTHETIC_ONLY_ACK_REQUIRED',403)

class LocalBoundary:
    """Bounded JSON ingress, host/origin checks and security response headers."""
    def __init__(self,app,port): self.app=app; self.host=f'127.0.0.1:{port}'
    async def __call__(self,scope,receive,send):
        if scope['type']!='http': return await self.app(scope,receive,send)
        headers=dict(scope['headers']); host=headers.get(b'host',b'').decode('latin1')
        origin=headers.get(b'origin',b'').decode('latin1')
        async def secure_send(msg):
            if msg['type']=='http.response.start':
                msg['headers'] += [(b'cache-control',b'no-store'),(b'x-content-type-options',b'nosniff'),(b'x-frame-options',b'DENY'),(b'referrer-policy',b'no-referrer'),(b'content-security-policy',b"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"),(b'permissions-policy',b'camera=(), microphone=(), geolocation=()')]
            await send(msg)
        async def reject(status,code): await JSONResponse({'detail':code},status_code=status)(scope,receive,secure_send)
        if any(sum(k==name for k,v in scope['headers'])>1 for name in (b'host',b'origin',b'authorization',b'content-type',b'content-length')): return await reject(400,'DUPLICATE_HEADER')
        if host!=self.host or (origin and origin!='http://'+self.host): return await reject(403,'LOCAL_BOUNDARY')
        if scope['method'] in ('POST','PUT','PATCH'):
            if headers.get(b'content-type',b'').split(b';')[0].strip().lower()!=b'application/json': return await reject(415,'JSON_ONLY_NO_UPLOADS')
            if headers.get(b'content-encoding',b'identity').lower()!=b'identity': return await reject(415,'ENCODING_NOT_SUPPORTED')
            data=bytearray()
            while True:
                msg=await receive()
                if msg['type']=='http.disconnect': return
                chunk=msg.get('body',b'')
                if len(data)+len(chunk)>MAX_BODY: return await reject(413,'BODY_TOO_LARGE')
                data.extend(chunk)
                if not msg.get('more_body'): break
            # Duplicate keys and non-standard JSON numbers are rejected, rather than interpreted ambiguously.
            def pairs(items):
                result={}
                for k,v in items:
                    if k in result: raise ValueError('duplicate')
                    result[k]=v
                return result
            def invalid(_): raise ValueError('nonstandard number')
            try: json.loads(data.decode('utf-8'),object_pairs_hook=pairs,parse_constant=invalid)
            except (ValueError,RecursionError): return await reject(400,'INVALID_JSON')
            delivered=False
            async def replay():
                nonlocal delivered
                if delivered: return await receive()
                delivered=True
                return {'type':'http.request','body':bytes(data),'more_body':False}
            return await self.app(scope,replay,secure_send)
        return await self.app(scope,receive,secure_send)


def create_app(root,port=8765,detector=None):
    store=Store(root); store.initialize(); detector=detector if detector is not None else CompositeDetector()
    app=FastAPI(title='Ally AI Privacy Shield',version=__version__,docs_url=None,redoc_url=None,openapi_url=None)
    app.add_middleware(LocalBoundary,port=port)
    app.state.store=store

    @app.exception_handler(RequestValidationError)
    async def validation(_,exc): return JSONResponse({'detail':'INVALID_REQUEST'},status_code=422)
    @app.exception_handler(Missing)
    async def missing(_,exc): return JSONResponse({'detail':'NOT_FOUND_OR_EXPIRED'},status_code=404)
    @app.exception_handler(Capacity)
    async def capacity(_,exc): return JSONResponse({'detail':'LOCAL_CAPACITY_LIMIT'},status_code=429)
    @app.exception_handler(Exception)
    async def unavailable(_,exc):
        # Generic server errors; do not echo raw input, exceptions or stack details in response.
        return JSONResponse({'detail':'PROTECTION_UNAVAILABLE'},status_code=503,headers={'Cache-Control':'no-store'})

    def owner(request:Request):
        h=request.headers.get('authorization','')
        if not h.startswith('Bearer '): raise error('AUTH_REQUIRED',401)
        try: user=store.authenticate(h[7:])
        except Exception: raise error('PROTECTION_UNAVAILABLE',503) from None
        if not user: raise error('AUTH_REQUIRED',401)
        return user

    @app.get('/')
    def home(): return FileResponse(UI/'index.html',media_type='text/html')
    @app.get('/ui/app.js')
    def js(): return FileResponse(UI/'app.js',media_type='text/javascript')
    @app.get('/ui/style.css')
    def css(): return FileResponse(UI/'style.css',media_type='text/css')

    @app.get('/api/v1/status')
    def status(user=Depends(owner)):
        return {'mode':'synthetic_only','egress':'disabled','policy':VERSION,'detector':'composite (deterministic rules + heuristic names)','supported':['text/plain'],'local_import':['txt','docx','xlsx','pdf'],'import_semantics':'restricted text extraction; review against original; not a file redactor','providers':PROVIDERS}
    @app.get('/api/v1/cases')
    def list_cases(user=Depends(owner)):
        with store.tx() as c:
            store.active(c,user)
            return [dict(r) for r in c.execute('SELECT id,created_at,expires_at FROM cases WHERE owner_id=? AND expires_at>? ORDER BY created_at DESC,id',(user,store.now())).fetchall()]
    @app.post('/api/v1/cases',status_code=201)
    def new_case(body:Ack,user=Depends(owner)):
        require_ack(body); cid=store.uid(); now=store.now(); expiry=now+7*86400
        with store.tx() as c:
            store.active(c,user)
            c.execute('DELETE FROM cases WHERE owner_id=? AND expires_at<=?',(user,now))
            if c.execute('SELECT count(*) FROM cases WHERE owner_id=?',(user,)).fetchone()[0]>=50: raise Capacity()
            c.execute('INSERT INTO cases VALUES(?,?,?,?)',(cid,user,now,expiry)); store.event(c,user,cid,'case_created')
        return {'id':cid,'created_at':now,'expires_at':expiry}
    @app.delete('/api/v1/cases/{cid}')
    def delete_case(cid:str,user=Depends(owner)):
        with store.tx() as c:
            store.case(c,user,cid); c.execute('DELETE FROM cases WHERE id=? AND owner_id=?',(cid,user)); store.event(c,user,None,'case_deleted')
        return {'deleted':True}

    @app.post('/api/v1/cases/{cid}/import-document')
    def import_document(cid:str,body:ImportDocument,user=Depends(owner)):
        require_ack(body)
        # Check the authorized case before running any file parser.
        with store.tx() as c: store.case(c,user,cid)
        try:
            extracted=isolated_extract(decode_payload(body.encoded),body.kind)
        except DocumentRejected as exc:
            with store.tx() as c:
                store.case(c,user,cid); store.event(c,user,cid,'document_blocked')
            return JSONResponse({'state':'blocked','reasons':[exc.code]},status_code=422)
        with store.tx() as c:
            store.case(c,user,cid); store.event(c,user,cid,'document_imported')
        return {'state':'local_text_extracted','text':extracted,'kind':body.kind,
                'warning':'Synthetic only. Text derivative, not a protected document. Compare all content with the original before preparing a candidate.'}

    @app.post('/api/v1/cases/{cid}/prepare')
    def prepare(cid:str,body:Prepare,user=Depends(owner)):
        require_ack(body)
        try:
            with store.tx() as c:
                case=store.case(c,user,cid)
                c.execute('DELETE FROM reviews WHERE case_id=? AND expires_at<=?',(cid,store.now()))
                if c.execute('SELECT count(*) FROM reviews WHERE case_id=?',(cid,)).fetchone()[0]>=100: raise Capacity()
                known=store.known(c,user,cid)+[(i.kind,i.value) for i in body.identifiers]
                if len(known)>1000: raise Blocked(['MAPPING_LIMIT'])
                candidate,counts=sanitize(body.text,known,detector,lambda k,v:store.mapping(c,user,cid,k,v))
                rid=store.uid(); now=store.now(); expiry=min(now+900,case['expires_at']); count=sum(counts.values())
                c.execute('INSERT INTO reviews VALUES(?,?,?,?,?,?,?,?,?,?)',(rid,cid,user,body.provider,store.seal(candidate,'review',user,cid,rid),now,expiry,'pending',VERSION,count))
                store.event(c,user,cid,'prepared',count)
            return {'state':'review_required','review_id':rid,'candidate':candidate,'counts':counts,'expires_at':expiry,'warning':'Synthetic only. Review for missed identifiers; not certified safe.'}
        except Blocked as exc:
            with store.tx() as c:
                store.case(c,user,cid); store.event(c,user,cid,'blocked',len(exc.reasons))
            return JSONResponse({'state':'blocked','reasons':exc.reasons},status_code=422)
        except (Missing,Capacity): raise
        except Exception: raise error('PROTECTION_UNAVAILABLE',503) from None

    @app.post('/api/v1/cases/{cid}/reviews/{rid}/simulate')
    def simulate(cid:str,rid:str,body:Release,user=Depends(owner)):
        require_ack(body)
        if not body.reviewed: raise error('REVIEW_REQUIRED',403)
        with store.tx() as c:
            store.case(c,user,cid)
            row=c.execute('SELECT * FROM reviews WHERE id=? AND owner_id=? AND case_id=? AND expires_at>?',(rid,user,cid,store.now())).fetchone()
            if not row: raise Missing()
            if row['state']!='pending' or row['policy_version']!=VERSION: raise error('REVIEW_NOT_PENDING_OR_STALE',409)
            candidate=store.unseal(row['sealed'],'review',user,cid,rid)
            # The simulated sink is the returned JSON. There is intentionally no outbound transport.
            c.execute("UPDATE reviews SET state='simulated' WHERE id=?",(rid,)); store.event(c,user,cid,'simulated',row['replacements'])
        return {'state':'simulated','provider':row['provider'],'outbound_payload':candidate,'network_request':False}

    @app.post('/api/v1/cases/{cid}/restore')
    def restore(cid:str,body:Restore,user=Depends(owner)):
        require_ack(body)
        try: validate_text(body.text,tokens=True)
        except Blocked: raise error('UNSUPPORTED_TEXT',422) from None
        # Reject malformed or foreign placeholders instead of partially restoring.
        if RESERVED.search(TOKEN.sub('',body.text)): raise error('INVALID_PLACEHOLDER',422)
        with store.tx() as c:
            store.case(c,user,cid)
            try: restored=TOKEN.sub(lambda m:store.resolve(c,user,cid,m.group()),body.text)
            except (Missing,Capacity): raise error('UNKNOWN_OR_FOREIGN_PLACEHOLDER',422) from None
            store.event(c,user,cid,'restored',len(TOKEN.findall(body.text)))
        return {'restored':restored,'local_only':True}

    @app.post('/api/v1/mobile/mask')
    def mobile_mask(body:MobileMask,user=Depends(owner)):
        # One-call mask for the iOS Shortcut: create case + prepare + release in one round trip.
        # The user reading the masked text before pasting IS the review step (as on desktop), so
        # there is no separate review row. Reuses the SAME engine/sanitize — no second detector.
        # Fail-closed: a block or any error returns no raw text and persists no case (tx rolls back).
        require_ack(body)
        try:
            with store.tx() as c:
                store.active(c,user)
                c.execute('DELETE FROM cases WHERE owner_id=? AND expires_at<=?',(user,store.now()))
                if c.execute('SELECT count(*) FROM cases WHERE owner_id=?',(user,)).fetchone()[0]>=50: raise Capacity()
                cid=store.uid(); now=store.now(); expiry=now+7*86400
                c.execute('INSERT INTO cases VALUES(?,?,?,?)',(cid,user,now,expiry)); store.event(c,user,cid,'case_created')
                candidate,counts=sanitize(body.text,[(i.kind,i.value) for i in body.identifiers],detector,lambda k,v:store.mapping(c,user,cid,k,v))
                store.event(c,user,cid,'prepared',sum(counts.values()))
            return {'case_id':cid,'outbound_payload':candidate,'counts':counts,'expires_at':expiry,'network_request':False,'warning':'Synthetic only. Review the masked text before pasting; not certified safe.'}
        except Blocked as exc:
            with store.tx() as c: store.event(c,user,None,'blocked',len(exc.reasons))
            return JSONResponse({'state':'blocked','reasons':exc.reasons},status_code=422)
        except (Missing,Capacity): raise
        except Exception: raise error('PROTECTION_UNAVAILABLE',503) from None

    @app.get('/api/v1/events')
    def events(user=Depends(owner)):
        with store.tx() as c:
            store.active(c,user)
            return [dict(r) for r in c.execute('SELECT event,count,created_at,case_id FROM events WHERE owner_id=? ORDER BY id DESC LIMIT 100',(user,)).fetchall()]
    return app
