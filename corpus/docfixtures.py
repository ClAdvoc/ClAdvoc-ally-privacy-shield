"""Build minimal, VALID synthetic documents that the strict shield.documents parser accepts.
All content fabricated. Each carries seeded PII (to be masked) + claim-critical control facts
(to be preserved). Used by tests/test_document_fidelity.py. No real records.
"""
from __future__ import annotations
import io, zipfile

# Seeded identifiers (must be masked) and control facts (must survive) shared across fixtures.
PII = {
    "person": "Dana Petrov",
    "email": "dana.petrov@example.invalid",
    "phone": "(555) 848-7436",
    "claim": "CLM-2025-81077",
    "policy": "POLCP1853367",
}
CONTROLS = ["date of loss 08/12/2025", "policy limit $250,000", "$2,500 deductible", "RCV $57,019.50"]

def _zip(parts: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)
    return buf.getvalue()

_CT_DOCX = ('<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '</Types>')
_RELS_ROOT_DOCX = ('<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                   '</Relationships>')
_RELS_DOC = '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>'

def _para(text):
    W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    return f'<w:p xmlns:w="{W}"><w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>'

def make_docx() -> bytes:
    W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    lines = [f"Insured: {PII['person']}", f"Claim number: {PII['claim']}", f"Policy number: {PII['policy']}",
             f"Contact {PII['email']} or {PII['phone']}.", "; ".join(CONTROLS) + "."]
    body = "".join(f'<w:p><w:r><w:t xml:space="preserve">{l}</w:t></w:r></w:p>' for l in lines)
    doc = f'<?xml version="1.0"?><w:document xmlns:w="{W}"><w:body>{body}<w:sectPr/></w:body></w:document>'
    return _zip({"[Content_Types].xml": _CT_DOCX, "_rels/.rels": _RELS_ROOT_DOCX,
                 "word/document.xml": doc, "word/_rels/document.xml.rels": _RELS_DOC})

_CT_XLSX = ('<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
            '</Types>')
_RELS_ROOT_XLSX = ('<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
                   '</Relationships>')

def make_xlsx() -> bytes:
    S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    strings = [f"Insured {PII['person']}", PII['claim'], PII['policy'], "policy limit $250,000"]
    sst = (f'<?xml version="1.0"?><sst xmlns="{S}" count="{len(strings)}" uniqueCount="{len(strings)}">'
           + "".join(f"<si><t>{s}</t></si>" for s in strings) + "</sst>")
    # A1..A4 shared strings; B1 numeric control (deductible 2500)
    cells = ("".join(f'<row r="{i+1}"><c r="A{i+1}" t="s"><v>{i}</v></c></row>' for i in range(len(strings)))
             .replace('<row r="4">', '<row r="4"><c r="B4" t="n"><v>2500</v></c>').replace('</row><row r="4">', '</row><row r="4">'))
    # simpler: build rows explicitly
    rows = "".join(f'<row r="{i+1}"><c r="A{i+1}" t="s"><v>{i}</v></c></row>' for i in range(len(strings)))
    rows += '<row r="5"><c r="B5" t="n"><v>2500</v></c></row>'
    sheet = f'<?xml version="1.0"?><worksheet xmlns="{S}"><sheetData>{rows}</sheetData></worksheet>'
    wb = (f'<?xml version="1.0"?><workbook xmlns="{S}" xmlns:r="{R}"><sheets>'
          f'<sheet name="Claim" sheetId="1" r:id="rId1"/></sheets></workbook>')
    wb_rels = ('<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
               '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
               '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>'
               '</Relationships>')
    return _zip({"[Content_Types].xml": _CT_XLSX, "_rels/.rels": _RELS_ROOT_XLSX,
                 "xl/workbook.xml": wb, "xl/_rels/workbook.xml.rels": wb_rels,
                 "xl/worksheets/sheet1.xml": sheet, "xl/sharedStrings.xml": sst})

def make_pdf() -> bytes:
    """Minimal 1-page PDF with a text object using only allowed operators."""
    lines = [f"Insured: {PII['person']}  Claim {PII['claim']}", f"Policy {PII['policy']}  {PII['email']}",
             "; ".join(CONTROLS)]
    # build a content stream: BT /F1 12 Tf 72 720 Td (line) Tj T* ... ET
    body_ops = "BT /F1 12 Tf 72 720 Td 14 TL "
    for ln in lines:
        esc = ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        body_ops += f"({esc}) Tj T* "
    body_ops += "ET"
    stream = body_ops.encode("latin-1")
    objs = []
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    objs.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>")
    objs.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out = io.BytesIO(); out.write(b"%PDF-1.4\n")
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(out.tell())
        out.write(f"{i} 0 obj\n".encode() + o + b"\nendobj\n")
    xref_pos = out.tell()
    out.write(f"xref\n0 {len(objs)+1}\n".encode()); out.write(b"0000000000 65535 f \n")
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF".encode())
    return out.getvalue()

if __name__ == "__main__":
    for name, fn in [("docx", make_docx), ("xlsx", make_xlsx), ("pdf", make_pdf)]:
        print(name, len(fn()), "bytes")
