"""M3 end-to-end document fidelity: a synthetic DOCX/XLSX/PDF carrying seeded PII + control
facts, extracted by the strict parser then run through the production sanitize path, must:
  - mask every seeded identifier (none survives in the outbound candidate),
  - preserve every claim-critical control fact verbatim,
  - never forward original document bytes (the derivative is text; base64 original absent),
  - fail closed on a hidden/complex structure (no silent text loss).
"""
import base64
import pytest
from shield.documents import extract, isolated_extract, DocumentRejected
from shield.policy import sanitize, Blocked, TOKEN
from shield.detect import CompositeDetector
import corpus.docfixtures as F

DET = CompositeDetector()
MAP = lambda kind, val: f"[[ALLY_{kind}_{'0'*32}]]"
KNOWN = [("PERSON", F.PII["person"]), ("EMAIL", F.PII["email"]), ("PHONE", F.PII["phone"]),
         ("CLAIM", F.PII["claim"]), ("POLICY", F.PII["policy"])]

@pytest.mark.parametrize("kind,maker", [("docx", F.make_docx), ("xlsx", F.make_xlsx), ("pdf", F.make_pdf)])
def test_extract_mask_preserve_no_original(kind, maker):
    data = maker()
    # extraction yields a TEXT derivative (never original bytes)
    text = isolated_extract(data, kind)
    assert isinstance(text, str) and text
    # production sanitize with declared claim parties
    candidate, counts = sanitize(text, KNOWN, DET, MAP)
    # every seeded identifier that the extractor surfaced must be masked
    present = [v for _, v in KNOWN if v in text]
    assert present, f"{kind}: fixture surfaced no identifiers"
    for value in present:
        assert value not in candidate, f"{kind}: identifier leaked: {value!r}"
    assert sum(counts.values()) >= 1  # adjacent identifiers may merge into one placeholder
    assert TOKEN.search(candidate)
    # every control fact the extractor surfaced must survive verbatim
    for fact in F.CONTROLS:
        if fact in text:
            assert fact in candidate, f"{kind}: control fact lost: {fact!r}"
    # original document bytes never appear in the outbound candidate
    assert base64.b64encode(data).decode() not in candidate
    assert "PK\x03\x04" not in candidate and "%PDF" not in candidate

def test_hidden_docx_text_fails_closed():
    """A DOCX whose settings hide/delete text must be rejected, not silently stripped."""
    W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    import io, zipfile
    doc = (f'<?xml version="1.0"?><w:document xmlns:w="{W}"><w:body>'
           f'<w:p><w:r><w:rPr><w:vanish/></w:rPr><w:t>SSN 000-00-0000 hidden</w:t></w:r></w:p>'
           f'<w:sectPr/></w:body></w:document>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", F._CT_DOCX)
        z.writestr("_rels/.rels", F._RELS_ROOT_DOCX)
        z.writestr("word/document.xml", doc)
        z.writestr("word/_rels/document.xml.rels", F._RELS_DOC)
    with pytest.raises(DocumentRejected):
        extract(buf.getvalue(), "docx")

def test_image_formats_are_blocked():
    """Images/screenshots (EXIF/GPS/faces/OCR) are out of scope and must be blocked, not guessed."""
    for kind in ("png", "jpg", "jpeg", "gif", "tiff", "heic"):
        with pytest.raises(DocumentRejected):
            extract(b"\x89PNG\r\n", kind)
