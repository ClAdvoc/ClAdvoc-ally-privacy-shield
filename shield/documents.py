"""Conservative synthetic-only file-to-text extraction.
No original document, metadata, XML, or binary output crosses the release interface.
Not a layout-preserving redactor. Unsupported/ambiguous structures are rejected.
"""
from __future__ import annotations
import base64, binascii, io, json, posixpath, re, subprocess, sys, zipfile
from pathlib import PurePosixPath
from .policy import MAX_TEXT, validate_text, Blocked

MAX_FILE = 600_000
MAX_UNPACKED = 8_000_000
MAX_PARTS = 150
MAX_PAGES = 30
MAX_CELLS = 20_000
FORMATS = ('txt', 'docx', 'xlsx', 'pdf')

class DocumentRejected(Exception):
    def __init__(self, code): self.code = code


def fail(code='UNSUPPORTED_DOCUMENT_STRUCTURE'):
    raise DocumentRejected(code)


def bounded_result(text):
    try: validate_text(text)
    except Blocked: fail('UNSUPPORTED_OR_EMPTY_EXTRACTED_TEXT')
    return text


def decode_payload(value):
    try:
        data=base64.b64decode(value,validate=True)
        if base64.b64encode(data).decode('ascii')!=value: fail('INVALID_FILE_ENCODING')
    except (binascii.Error,ValueError): fail('INVALID_FILE_ENCODING')
    if not data or len(data)>MAX_FILE: fail('FILE_SIZE_LIMIT')
    return data


class Package:
    def __init__(self,data,allowed):
        from defusedxml import ElementTree
        self.xml=ElementTree
        self.zip=zipfile.ZipFile(io.BytesIO(data))
        seen=set(); total=0
        for info in self.zip.infolist():
            name=info.filename
            if (name in seen or name.startswith('/') or '\\' in name or any(x in ('','.','..') for x in name.split('/')) or info.is_dir()
                or info.flag_bits&1 or info.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)
                or info.file_size>MAX_UNPACKED or not allowed.fullmatch(name)):
                fail('UNSUPPORTED_PACKAGE_PART')
            seen.add(name); total+=info.file_size
            if total>MAX_UNPACKED or len(seen)>MAX_PARTS: fail('PACKAGE_SIZE_LIMIT')
        self.names=seen
        if '[Content_Types].xml' not in seen or '_rels/.rels' not in seen: fail('INVALID_OFFICE_PACKAGE')
        for name in seen:
            if name.endswith('.rels'):
                root=self.read(name); ids=set()
                for item in root:
                    target=item.get('Target',''); ident=item.get('Id','')
                    if not target or not ident or ident in ids or item.get('TargetMode','Internal')!='Internal' or ':' in target or '?' in target or '#' in target or '\\' in target or '%' in target:
                        fail('UNSUPPORTED_OFFICE_RELATIONSHIP')
                    ids.add(ident)
                    base=posixpath.dirname(posixpath.dirname(name)) if name!='_rels/.rels' else ''
                    dest=posixpath.normpath(target.lstrip('/') if target.startswith('/') else posixpath.join(base,target))
                    if dest not in seen: fail('UNRESOLVED_OFFICE_RELATIONSHIP')
    def read(self,name):
        if name not in self.names: fail('MISSING_OFFICE_PART')
        return self.xml.fromstring(self.zip.read(name),forbid_dtd=True,forbid_entities=True,forbid_external=True)

W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
S='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
R='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
P='{http://schemas.openxmlformats.org/package/2006/relationships}'
BASE=r'(?:\[Content_Types\]\.xml|_rels/\.rels|docProps/(?:core|app)\.xml|'
DOCX=re.compile(BASE+r'word/(?:document|styles|settings|fontTable|webSettings|numbering)\.xml|word/theme/theme\d+\.xml|word/_rels/document\.xml\.rels)')
XLSX=re.compile(BASE+r'xl/(?:workbook|styles|sharedStrings)\.xml|xl/theme/theme\d+\.xml|xl/_rels/workbook\.xml\.rels|xl/worksheets/sheet\d+\.xml)')


def word_text(data):
    pkg=Package(data,DOCX)
    doc=pkg.read('word/document.xml')
    if doc.tag!=W+'document': fail('INVALID_WORD_DOCUMENT')
    # Explicitly allow only common text/table/formatting elements in the main document.
    # Hidden text, fields, changes, graphics, hyperlinks, content controls, headers,
    # and unknown layout objects must not silently disappear.
    permitted=set('document body p pPr r rPr t tab br cr tbl tblPr tblGrid gridCol tr trPr tc tcPr pStyle rStyle b bCs i iCs u strike dstrike color sz szCs highlight rFonts lang noProof spacing ind jc keepNext keepLines pageBreakBefore widowControl tabs contextualSpacing sectPr pgSz pgMar cols docGrid type tblStyle tblW tblBorders top left bottom right insideH insideV tblLook tblCellMar tcW gridSpan vAlign shd cantSplit tblHeader trHeight textDirection bidi rtl'.split())
    for node in doc.iter():
        if not node.tag.startswith(W) or node.tag[len(W):] not in permitted: fail('UNSUPPORTED_WORD_FEATURE')
        if node.tag==W+'br' and node.get(W+'type','textWrapping') not in ('textWrapping','page','column'): fail('UNSUPPORTED_WORD_FEATURE')
    # Reject styles/settings that explicitly hide or delete text or use fields.
    for name in ('word/styles.xml','word/settings.xml','word/numbering.xml'):
        if name not in pkg.names: continue
        root=pkg.read(name)
        for node in root.iter():
            if node.tag in {W+x for x in ('vanish','webHidden','specVanish','del','ins','fldSimple','instrText','trackRevisions','updateFields')}: fail('UNSUPPORTED_WORD_FEATURE')
    body=doc.find(W+'body')
    if body is None: fail('INVALID_WORD_DOCUMENT')
    def para(p):
        parts=[]
        for node in p.iter():
            if node.tag==W+'t': parts.append(node.text or '')
            elif node.tag==W+'tab' and not node.attrib: parts.append('\t')
            elif node.tag in (W+'br',W+'cr'): parts.append('\n')
        return ''.join(parts)
    lines=[]
    for item in body:
        if item.tag==W+'p': lines.append(para(item))
        elif item.tag==W+'tbl':
            for row in item.findall(W+'tr'):
                cells=[]
                for cell in row.findall(W+'tc'):
                    if any(child.tag not in (W+'tcPr',W+'p') for child in cell): fail('UNSUPPORTED_WORD_FEATURE')
                    cells.append('\n'.join(para(p) for p in cell.findall(W+'p')))
                lines.append('\t'.join(cells))
        elif item.tag!=W+'sectPr': fail('UNSUPPORTED_WORD_FEATURE')
    # Every text node in the main document must appear through the recognized
    # extraction path. Reject nonstandard structures rather than losing text.
    recognized=sum(1 for n in doc.iter(W+'t'))
    extracted=sum(1 for p in body.findall(W+'p') for n in p.iter(W+'t'))+sum(1 for tbl in body.findall(W+'tbl') for row in tbl.findall(W+'tr') for cell in row.findall(W+'tc') for p in cell.findall(W+'p') for n in p.iter(W+'t'))
    if extracted!=recognized: fail('UNSUPPORTED_WORD_FEATURE')
    return '\n'.join(lines)


def sheet_text(data):
    pkg=Package(data,XLSX); book=pkg.read('xl/workbook.xml')
    rels=pkg.read('xl/_rels/workbook.xml.rels')
    if book.tag!=S+'workbook': fail('INVALID_WORKBOOK')
    relmap={x.get('Id'):posixpath.normpath(x.get('Target','').lstrip('/') if x.get('Target','').startswith('/') else posixpath.join('xl',x.get('Target',''))) for x in rels}
    if any(n.tag in {S+x for x in ('definedName','externalReferences','pivotCaches','extLst')} for n in book.iter()): fail('UNSUPPORTED_WORKBOOK_FEATURE')
    sheets=book.find(S+'sheets')
    if sheets is None or not 1<=len(sheets)<=30: fail('SHEET_COUNT_LIMIT')
    shared=[]
    if 'xl/sharedStrings.xml' in pkg.names:
        root=pkg.read('xl/sharedStrings.xml')
        for item in root:
            if item.tag!=S+'si' or any(n.tag not in (S+'si',S+'t') for n in item.iter()): fail('UNSUPPORTED_SPREADSHEET_STRING')
            shared.append(''.join(n.text or '' for n in item.findall(S+'t')))
    # Preserve numeric source values as stored, not guessed date/currency formats.
    # Unsupported formulas, nonstandard styles, hidden content, errors and links block.
    styleformats=[0]
    if 'xl/styles.xml' in pkg.names:
        root=pkg.read('xl/styles.xml'); xf=root.find(S+'cellXfs')
        if xf is not None: styleformats=[int(x.get('numFmtId','0')) for x in xf]
    out=[]; count=0; used=set()
    for sheet in sheets:
        if sheet.tag!=S+'sheet' or sheet.get('state','visible')!='visible': fail('HIDDEN_OR_INVALID_SHEET')
        path=relmap.get(sheet.get(R+'id'))
        if not path or not re.fullmatch(r'xl/worksheets/sheet\d+\.xml',path) or path in used: fail('UNSUPPORTED_WORKBOOK_RELATIONSHIP')
        used.add(path); root=pkg.read(path)
        if root.tag!=S+'worksheet': fail('INVALID_WORKSHEET')
        if any(n.tag in {S+x for x in ('f','hyperlink','drawing','legacyDrawing','oleObjects','controls','extLst','conditionalFormatting','dataValidations','tableParts','mergeCells','autoFilter')} or n.get('hidden','0') not in ('0','false') for n in root.iter()): fail('UNSUPPORTED_WORKSHEET_FEATURE')
        content=root.find(S+'sheetData')
        if content is None: fail('INVALID_WORKSHEET')
        out.append('Sheet: '+sheet.get('name',''))
        refs=set()
        for row in content:
            if row.tag!=S+'row': fail('INVALID_WORKSHEET')
            for cell in row:
                if cell.tag!=S+'c': fail('INVALID_WORKSHEET')
                count+=1
                if count>MAX_CELLS: fail('CELL_COUNT_LIMIT')
                ref=cell.get('r',''); typ=cell.get('t','n'); style=int(cell.get('s','0'))
                if not re.fullmatch('[A-Z]{1,3}[1-9][0-9]{0,6}',ref) or ref in refs or style<0 or style>=len(styleformats): fail('INVALID_CELL')
                refs.add(ref)
                if any(n.tag not in (S+'c',S+'v',S+'is',S+'t') for n in cell.iter()): fail('UNSUPPORTED_WORKSHEET_FEATURE')
                v=cell.find(S+'v'); value=v.text or '' if v is not None else ''
                if typ=='inlineStr': value=''.join(n.text or '' for n in cell.iter(S+'t'))
                elif typ=='s':
                    i=int(value)
                    if i<0 or i>=len(shared): fail('INVALID_SHARED_STRING')
                    value=shared[i]
                elif typ=='n':
                    if value and (styleformats[style]!=0 or not re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?',value)): fail('UNSUPPORTED_NUMERIC_FORMAT')
                elif typ=='b':
                    if value not in ('0','1'): fail('INVALID_BOOLEAN')
                    value='TRUE' if value=='1' else 'FALSE'
                else: fail('UNSUPPORTED_CELL_TYPE')
                if value: out.append(ref+': '+value)
    if used!={n for n in pkg.names if re.fullmatch(r'xl/worksheets/sheet\d+\.xml',n)}: fail('UNREFERENCED_WORKSHEET')
    return '\n'.join(out)


def pdf_text(data):
    from pypdf import PdfReader
    from pypdf.generic import ContentStream
    if not data.startswith(b'%PDF-'): fail('INVALID_PDF')
    reader=PdfReader(io.BytesIO(data),strict=True)
    if reader.is_encrypted: fail('ENCRYPTED_PDF')
    if not 1<=len(reader.pages)<=MAX_PAGES: fail('PDF_PAGE_LIMIT')
    root=reader.trailer['/Root']
    if any(k in root for k in ('/AcroForm','/OpenAction','/AA','/Names','/OCProperties','/Collection','/Perms','/StructTreeRoot')): fail('UNSUPPORTED_PDF_FEATURE')
    # Restrict to simple text content. Complex drawing, forms, scanned images,
    # invisible text, clip paths and marked content are not supported.
    allowed={b'BT',b'ET',b'Tf',b'Tj',b'TJ',b'Td',b'TD',b'Tm',b'T*',b'Tc',b'Tw',b'Tz',b'TL',b"'",b'"',b'Tr',b'Ts',b'q',b'Q',b'cm',b'rg',b'RG',b'g',b'G',b'k',b'K',b'w',b'J',b'j',b'M',b'd'}
    out=[]
    for index,page in enumerate(reader.pages,1):
        if any(k in page for k in ('/Annots','/AA','/Thumb','/Trans','/PieceInfo')): fail('UNSUPPORTED_PDF_FEATURE')
        resources=page.get('/Resources',{}).get_object()
        if any(k in resources for k in ('/XObject','/Pattern','/Shading','/Properties')): fail('UNSUPPORTED_PDF_GRAPHICS_OR_LAYER')
        contents=page.get_contents()
        if contents is None: fail('PDF_TEXT_UNAVAILABLE')
        for operands,op in ContentStream(contents,reader).operations:
            if op not in allowed or (op==b'Tr' and (len(operands)!=1 or int(operands[0])!=0)): fail('UNSUPPORTED_PDF_CONTENT')
        text=page.extract_text(extraction_mode='plain')
        if not text or not text.strip() or '\ufffd' in text: fail('PDF_TEXT_UNAVAILABLE')
        out.append('Page '+str(index)+'\n'+text)
    return '\n\n'.join(out)


def extract(data,kind):
    if kind not in FORMATS: fail('UNSUPPORTED_FILE_TYPE')
    if not data or len(data)>MAX_FILE: fail('FILE_SIZE_LIMIT')
    try:
        if kind=='txt': text=data.decode('utf-8-sig',errors='strict')
        elif kind=='docx': text=word_text(data)
        elif kind=='xlsx': text=sheet_text(data)
        else: text=pdf_text(data)
        return bounded_result(text)
    except DocumentRejected: raise
    except Exception: fail('INVALID_OR_UNSUPPORTED_DOCUMENT')


def isolated_extract(data,kind):
    """Parser in a bounded local child. No original document persisted by application.
    This is not an OS network sandbox; target hardening remains mandatory.
    """
    if kind not in FORMATS or len(data)>MAX_FILE: fail('UNSUPPORTED_FILE_TYPE')
    if sys.platform=='win32' and kind!='txt': fail('DOCUMENT_WORKER_WINDOWS_UNVERIFIED')
    import os
    env={k:v for k,v in os.environ.items() if k in ('SYSTEMROOT','WINDIR','LANG','LC_ALL','PATH')}
    try:
        run=subprocess.run([sys.executable,'-I','-B','-c',
            'import sys;sys.path.insert(0,sys.argv[1]);from shield.documents import worker;worker(sys.argv[2])',
            str(__import__('pathlib').Path(__file__).resolve().parents[1]),kind],input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=12,env=env,check=True)
        if len(run.stdout)>MAX_TEXT*6+1024: fail('DOCUMENT_RESULT_LIMIT')
        result=json.loads(run.stdout)
        if not isinstance(result,dict): fail('DOCUMENT_WORKER_FAILED')
        if 'error' in result: fail(result['error'] if isinstance(result['error'],str) and re.fullmatch('[A-Z_]{1,80}',result['error']) else 'DOCUMENT_WORKER_FAILED')
        return bounded_result(result['text'])
    except DocumentRejected: raise
    except Exception: fail('DOCUMENT_WORKER_UNAVAILABLE')


def worker(kind):
    if sys.platform!='win32':
        import resource
        resource.setrlimit(resource.RLIMIT_CPU,(6,7))
        # RLIMIT_AS is a reliable address-space bound on Linux (the prod/cloud target) but is
        # unusable on macOS: CPython reserves a large virtual address space at startup, so a 1 GiB
        # cap makes the interpreter unable to allocate and the worker dies before parsing. On macOS
        # the parser stays bounded by RLIMIT_CPU (6s), the 12s subprocess timeout, RLIMIT_FSIZE 0,
        # and MAX_FILE. Keep the hard memory cap where it works.
        if sys.platform=='linux':
            resource.setrlimit(resource.RLIMIT_AS,(1024*1024*1024,1024*1024*1024))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        resource.setrlimit(resource.RLIMIT_FSIZE,(0,0))
    data=sys.stdin.buffer.read(MAX_FILE+1)
    try: result={'text':extract(data,kind)}
    except DocumentRejected as e: result={'error':e.code}
    sys.stdout.write(json.dumps(result,ensure_ascii=True,separators=(',',':')))
