"""Synthetic file-ingress fixtures and failure-path checks."""
import base64, io, zipfile
import pytest
from shield.documents import extract, isolated_extract, DocumentRejected
from tests.test_workbench import env, new, prep, release, restore, ACK

W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
S='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
P='http://schemas.openxmlformats.org/package/2006/relationships'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
T='http://schemas.openxmlformats.org/package/2006/content-types'
FAKE='Policyholder: Jordan Example'
EMAIL='claimant@example.invalid'


def zip_parts(parts):
    data=io.BytesIO()
    with zipfile.ZipFile(data,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for name,text in parts: z.writestr(name,text)
    return data.getvalue()


def docx(extra='',extra_parts=(),metadata='SECRET-METADATA-ONLY'):
    return zip_parts([
        ('[Content_Types].xml',f'<Types xmlns="{T}"/>'),
        ('_rels/.rels',f'<Relationships xmlns="{P}"><Relationship Id="rId1" Type="{R}/officeDocument" Target="word/document.xml"/></Relationships>'),
        ('word/document.xml',f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>{FAKE}</w:t></w:r></w:p><w:p><w:r><w:t>{EMAIL}</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r><w:t>Deductible: $2,500</w:t></w:r></w:p></w:tc></w:tr></w:tbl>{extra}<w:sectPr/></w:body></w:document>'),
        ('docProps/core.xml',f'<metadata>{metadata}</metadata>'), *extra_parts])


def xlsx(cell_extra='',state='visible',row_extra='',sheet_extra='',other_parts=(),style=''):
    return zip_parts([
        ('[Content_Types].xml',f'<Types xmlns="{T}"/>'),
        ('_rels/.rels',f'<Relationships xmlns="{P}"><Relationship Id="rId1" Type="{R}/officeDocument" Target="xl/workbook.xml"/></Relationships>'),
        ('xl/workbook.xml',f'<workbook xmlns="{S}" xmlns:r="{R}"><sheets><sheet name="Claim" sheetId="1" state="{state}" r:id="rId1"/></sheets></workbook>'),
        ('xl/_rels/workbook.xml.rels',f'<Relationships xmlns="{P}"><Relationship Id="rId1" Type="{R}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>'),
        ('xl/worksheets/sheet1.xml',f'<worksheet xmlns="{S}"><sheetData><row r="1" {row_extra}><c r="A1" t="inlineStr"><is><t>{FAKE}</t></is></c><c r="B1" t="inlineStr"><is><t>{EMAIL}</t></is></c><c r="C1" {style}><v>2500</v>{cell_extra}</c></row></sheetData>{sheet_extra}</worksheet>'),*other_parts])


def pdf(mode='normal'):
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject, ArrayObject
    writer=PdfWriter(); page=writer.add_blank_page(612,792)
    font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
    page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):writer._add_object(font)})})
    stream=DecodedStreamObject(); content=f'BT /F1 12 Tf 40 740 Td ({FAKE}) Tj 0 -20 Td ({EMAIL}) Tj ET'.encode()
    if mode=='invisible': content=b'BT /F1 12 Tf 3 Tr 40 740 Td (SECRET-HIDDEN) Tj ET'
    elif mode=='empty': content=b'BT /F1 12 Tf ET'
    elif mode=='graphics': content=b'0 0 20 20 re f '+content
    stream.set_data(content); page[NameObject('/Contents')]=writer._add_object(stream)
    if mode=='annotations': page[NameObject('/Annots')]=ArrayObject([])
    if mode=='encrypted': writer.encrypt('synthetic-test')
    writer.add_metadata({'/Author':'SECRET-METADATA-ONLY'})
    buf=io.BytesIO(); writer.write(buf); return buf.getvalue()


def imported(c,h,cid,kind,raw):
    return c.post(f'/api/v1/cases/{cid}/import-document',headers=h,json={**ACK,'kind':kind,'encoded':base64.b64encode(raw).decode()})


@pytest.mark.parametrize('kind,make', [('txt',lambda:(FAKE+'\n'+EMAIL).encode()),('docx',docx),('xlsx',xlsx),('pdf',pdf)])
def test_file_to_review_to_restore(env,kind,make):
    c,store,_,h,_=env; cid=new(c,h); raw=make(); r=imported(c,h,cid,kind,raw)
    assert r.status_code==200,r.text
    text=r.json()['text']; assert FAKE in text and EMAIL in text and 'SECRET-METADATA-ONLY' not in text
    p=prep(c,h,cid,text,ids=[{'kind':'PERSON','value':'Jordan Example'}]).json()
    assert p['state']=='review_required'; assert 'Jordan Example' not in p['candidate'] and EMAIL not in p['candidate']
    assert release(c,h,cid,p['review_id']).json()['network_request'] is False
    assert restore(c,h,cid,p['candidate']).json()['restored']==text
    for f in store.root.iterdir():
        if f.is_file(): assert EMAIL.encode() not in f.read_bytes() and b'SECRET-METADATA-ONLY' not in f.read_bytes()


@pytest.mark.parametrize('kind,make',[('docx',lambda:docx(extra='<w:ins><w:r><w:t>SECRET</w:t></w:r></w:ins>')),('docx',lambda:docx(extra_parts=[('word/comments.xml','<comments/>')])),('docx',lambda:docx(extra_parts=[('word/media/image.png',b'fake')])),('docx',lambda:docx(extra_parts=[('word/header1.xml','<h/>')])),('docx',lambda:docx(extra_parts=[('../secret.txt','bad')])),('docx',lambda:docx(extra='<!ENTITY test "value">')),('docx',lambda:docx(extra='<w:p><w:r><w:rPr><w:vanish/></w:rPr><w:t>SECRET</w:t></w:r></w:p>')),('xlsx',lambda:xlsx(state='hidden')),('xlsx',lambda:xlsx(row_extra='hidden="1"')),('xlsx',lambda:xlsx(cell_extra='<f>SUM(1,2)</f>')),('xlsx',lambda:xlsx(sheet_extra='<drawing/>')),('xlsx',lambda:xlsx(other_parts=[('xl/comments1.xml','<c/>')])),('xlsx',lambda:xlsx(other_parts=[('xl/externalLinks/externalLink1.xml','<c/>')])),('pdf',lambda:pdf('invisible')),('pdf',lambda:pdf('empty')),('pdf',lambda:pdf('annotations')),('pdf',lambda:pdf('encrypted')),('pdf',lambda:pdf('graphics')),('txt',lambda:b'\xff\x00'),('pdf',lambda:b'not a pdf'),('docx',lambda:b'not a zip')])
def test_unsupported_fails_closed(env,kind,make):
    c,store,_,h,_=env; cid=new(c,h); r=imported(c,h,cid,kind,make()); assert r.status_code==422,r.text
    assert r.json()['state']=='blocked' and 'text' not in r.json() and 'candidate' not in r.json()
    with store.tx() as conn: assert conn.execute('SELECT count(*) FROM reviews').fetchone()[0]==0


def test_import_authorization_and_rejected_encoding(env):
    c,_,_,h,h2=env; cid=new(c,h)
    assert imported(c,h2,cid,'txt',b'fake').status_code==404
    assert imported(c,{},cid,'txt',b'fake').status_code==401
    route=f'/api/v1/cases/{cid}/import-document'
    assert c.post(route,headers=h,json={**ACK,'kind':'png','encoded':'AAAA'}).status_code==422
    assert c.post(route,headers=h,json={'synthetic_only':False,'kind':'txt','encoded':'AAAA'}).status_code==403
    assert c.post(route,headers=h,json={**ACK,'kind':'txt','encoded':'!!!!'}).status_code==422
    assert imported(c,h,cid,'txt',b' '*600001).status_code==422


def test_file_worker_failure(env,monkeypatch):
    import subprocess
    def timeout(*args,**kwargs): raise subprocess.TimeoutExpired('private',1)
    monkeypatch.setattr(subprocess,'run',timeout)
    c,_,_,h,_=env; cid=new(c,h); result=imported(c,h,cid,'txt',b'fake')
    assert result.status_code==422 and result.json()['reasons']==['DOCUMENT_WORKER_UNAVAILABLE']
