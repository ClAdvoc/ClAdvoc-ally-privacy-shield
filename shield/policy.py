"""Narrow deterministic baseline; not a comprehensive PII detector."""
import re, unicodedata
from dataclasses import dataclass
from typing import Protocol

VERSION = 'synthetic-policy-1'
MAX_TEXT = 100_000
KINDS = ('PERSON','ADDRESS','EMAIL','PHONE','CLAIM','POLICY','MORTGAGE','IDENTIFIER','CONFIDENTIAL')
TOKEN = re.compile(r'\[\[ALLY_[A-Z]+_[0-9a-f]{32}\]\]')
RESERVED = re.compile(r'\[\[\s*ALLY_', re.I)

# Invisible / format codepoints that are NFKC-stable and not in Cc/Cf/Cs, so they would
# otherwise slip past validation and either hide injected text or split a pattern (e.g. an SSN).
INVISIBLE = ({0x034F, 0x115F, 0x1160, 0x1680, 0x17B4, 0x17B5, 0x2800, 0x3164, 0xFFA0}
             | set(range(0x180B, 0x180F)) | set(range(0xFE00, 0xFE10))
             | set(range(0xE0100, 0xE01F0)))


def _fold(s):
    """Length-preserving accent/compat fold for declared-identity matching: one output char per
    input char (NFKD first codepoint), so match offsets stay valid against the original text."""
    return ''.join((unicodedata.normalize('NFKD', c)[:1] or c) for c in s)


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    kind: str
    block: bool = False

class Detector(Protocol):
    def scan(self, text: str, known: list[tuple[str,str]]) -> list[Span]: ...

# Patterns deliberately limited to documented, synthetic fixture formats.
# Separators between grouped digits in SSN/card formats (space, hyphen, dot, slash, en/em dash).
_SEP = r'[-.–— ]'
_CSEP = r'[-.–—/ ]'
BLOCKS = {
    'SSN': r'(?i)(?:(?<!\d)\d{3}' + _SEP + r'\d{2}' + _SEP + r'\d{4}(?!\d)|\bSSN[ \t]*[:#=]?[ \t]*\d{9}(?!\d))',
    'FINANCIAL': r'(?i)\b(?:bank[ \t]+account|routing[ \t]+number|account(?:[ \t]+(?:number|no\.?|#))?|credit[ \t]+card|card[ \t]+number|IBAN)[ \t]*[:#=]?[ \t]*(?:no\.?|#)?[ \t]*[A-Z0-9][A-Z0-9 -]{3,35}',
    'ACCOUNT_TOKEN': r'(?i)\bACCT[-_]?\d{6,}\b',
    'CARD_LIKE': r'(?<!\d)(?:\d' + _CSEP + r'?){12,18}\d(?!\d)',
    # Atomic gap (?>...) between keyword and value: bounded + no backtracking, so a long run of
    # spaces cannot trigger ReDoS. Still catches "passport is A1234567" / "passport no.: X".
    'GOVERNMENT_ID': r'(?i)\b(?:passport|driver[’\']?s?[ \t]+licen[cs]e|government[ \t]+id|social[ \t]+security(?:[ \t]+number)?)(?>[ \t:=#]{0,8}(?:[A-Za-z]{1,10}[ \t:=#]{1,8})?)[A-Z0-9][A-Z0-9-]{3,30}',
    'SECRET': (r'(?i)(?:\b(?:sk|rk|ghp|github_pat|xox[baprs])[-_][A-Z0-9_-]{8,}'
               r'|\bAKIA[A-Z0-9]{16}\b|-----BEGIN [A-Z ]*PRIVATE KEY-----'
               r'|(?:pass(?:word|phrase|wd)|pwd|api[_ -]?key|secret|access[_ -]?token|client[_ -]?secret|private[_ -]?key|authorization|bearer|token)["\s]{0,3}[:=][ \t]*\S'
               r'|(?:pass(?:word|phrase)|pwd)[ \t]+is[ \t]+\S)'),
    'RESTRICTED': r'(?i)\b(?:attorney[\s-]+client[\s-]+privileg\w*|attorney[\s-]+work[\s-]+product|privileged[\s-]+and[\s-]+confidential|strictly[\s-]+confidential|do[\s-]+not[\s-]+distribute)\b',
}
REPLACES = {
    'EMAIL': r'(?i)\b[A-Z0-9.!#$%&\'*+/=?^_`{|}~-]{1,64}@[A-Z0-9-]{1,63}(?:\.[A-Z0-9-]{1,63}){1,8}\b',
    'PHONE': r'(?<!\d)(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?!\d)',
    'CLAIM': r'(?i)\b(?:CLM|CLAIM)[-_]?[A-Z0-9]+(?:[-_][A-Z0-9]+)*\b',
    'POLICY': r'(?i)\b(?:POL|POLICY)[-_]?[A-Z0-9]+(?:[-_][A-Z0-9]+)*\b',
    'MORTGAGE': r'(?i)\b(?:MTG|MORTGAGE)[-_]?[A-Z0-9]+(?:[-_][A-Z0-9]+)*\b',
    'IDENTIFIER': r'(?i)\bINV[-_]?\d{4,}\b',
    'ADDRESS': r'(?i)\b\d{1,6}[ \t]+(?:[A-Z0-9][A-Z0-9.\'-]*[ \t]+){1,6}(?:Avenue|Ave\.?|Street|St\.?|Road|Rd\.?|Drive|Dr\.?|Lane|Ln\.?|Court|Ct\.?|Boulevard|Blvd\.?|Way|Place|Pl\.?)\b',
}
LABELS = {
    # Keyword (number/no/#/id) is OPTIONAL so bare "Claim MMIC-2025-0456" / "policy HO-88213"
    # are caught; \b-anchored to avoid matching inside "claimant". The digit guard in scan()
    # keeps prose ("claim was denied", "policy limit") from being consumed.
    'CLAIM': r'(?i)\bclaim\b[ \t]*(?:number|no\.?|#|id)?[ \t]*[:#=]?[ \t]*([A-Z0-9][A-Z0-9/_-]{2,79})',
    'POLICY': r'(?i)\bpolicy\b[ \t]*(?:number|no\.?|#|id)?[ \t]*[:#=]?[ \t]*([A-Z0-9][A-Z0-9/_-]{2,79})',
    'MORTGAGE': r'(?i)\b(?:mortgage|loan)\b[ \t]*(?:number|no\.?|#|id)?[ \t]*[:#=]?[ \t]*([A-Z0-9][A-Z0-9/_-]{2,79})',
    # Date of birth only (anchored) — never "date of loss", which is a preserved control fact.
    'IDENTIFIER': r'(?i)\b(?:date\s+of\s+birth|d\.?o\.?b\.?|birth\s*date|born(?:\s+on)?)\b[ \t:=#]*((?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4})|(?:\d{4}-\d{2}-\d{2}))',
    'PERSON': r'(?im)\b(?:policyholder|insured|claimant|customer)(?:\s+name)?[ \t]*:[ \t]*([^\r\n;,.]{2,100})',
    'ADDRESS': r'(?im)\b(?:property|mailing|loss|street)\s+address[ \t]*:[ \t]*([^\r\n;]{3,200})',
}
# US state abbreviations, for a City/State[/ZIP] locality that is not attached to a street number.
_STATE = (r'(?:AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|'
          r'NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC)')
# "City, ST [ZIP]" (comma form, always), "City ST ZIP" (zip present), or "City ST" followed by
# clause-ending punctuation/end. The last branch needs punctuation so a capitalized word + a word
# that happens to equal a state code mid-sentence ("Go OR stay") is NOT masked.
CITYSTATE = re.compile(
    r'\b[A-Z][a-z]+(?:[ \t][A-Z][a-z]+){0,2}'
    r'(?:'
    r',[ \t]+' + _STATE + r'\b(?:[ \t]+\d{5}(?:-\d{4})?)?'
    r'|[ \t]+' + _STATE + r'\b[ \t]+\d{5}(?:-\d{4})?'
    r'|[ \t]+' + _STATE + r'\b(?=[.,;:)\]]|$|\n)'
    r')')

# Overprotective-by-design extra identifiers (data stays local; a false mask only costs the AI a
# little context, never data). Standalone shapes:
EXTRA_REPLACE = [
    ('IDENTIFIER', r'\b[A-HJ-NPR-Z0-9]{17}\b'),                                  # VIN (no I/O/Q)
    ('IDENTIFIER', r'\b\d{2}-\d{7}\b'),                                          # EIN / TIN
    ('IDENTIFIER', r'\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b'),  # IPv4
    ('ADDRESS',    r'\b\d{5}-\d{4}\b'),                                          # ZIP+4 (unambiguous)
]
# Keyword-anchored IDs common to insurance/public-adjusting (digit-guarded in scan so a bare word
# like "certificate of occupancy" is not consumed):
EXTRA_LABEL = [
    ('IDENTIFIER', r'(?i)\b(?:npn|npi|producer(?:\s+license)?|agent\s+license|license|lic|'
                   r'certificate|cert|member(?:\s+id)?|subscriber|group|parcel|apn|ein|tin|fein|'
                   r'tax\s*id)\b[ \t]*(?:number|no\.?|#|id)?[ \t]*[:#=]?[ \t]*([A-Z0-9][A-Z0-9/_-]{3,79})'),
]

class RulesDetector:
    def scan(self, text, known):
        spans=[]
        for kind, pattern in BLOCKS.items():
            spans.extend(Span(m.start(),m.end(),kind,True) for m in re.finditer(pattern,text))
        for kind, pattern in REPLACES.items():
            spans.extend(Span(m.start(),m.end(),kind) for m in re.finditer(pattern,text) if kind not in ('CLAIM','POLICY','MORTGAGE') or any(c.isdigit() for c in m.group()))
        for kind, pattern in LABELS.items():
            for m in re.finditer(pattern,text):
                # ID labels should have a digit, otherwise avoid consuming prose.
                if kind in ('CLAIM','POLICY','MORTGAGE') and not any(c.isdigit() for c in m[1]): continue
                end=m.start(1)+len(m[1].rstrip())
                if end>m.start(1): spans.append(Span(m.start(1),end,kind))
        # City/State[/ZIP] locality not attached to a street number (blind-path coverage).
        for m in CITYSTATE.finditer(text):
            spans.append(Span(m.start(),m.end(),'ADDRESS'))
        # Extra standalone identifiers (VIN, EIN/TIN, IPv4, ZIP+4).
        for kind, pat in EXTRA_REPLACE:
            spans.extend(Span(m.start(),m.end(),kind) for m in re.finditer(pat,text))
        # Keyword-anchored IDs; require a digit in the captured value to avoid consuming prose.
        for kind, pat in EXTRA_LABEL:
            for m in re.finditer(pat,text):
                if not any(c.isdigit() for c in m[1]): continue
                end=m.start(1)+len(m[1].rstrip())
                if end>m.start(1): spans.append(Span(m.start(1),end,kind))
        # Declared-identity masking (primary production path): match each known value
        # accent-insensitively and with flexible whitespace/separators between its tokens.
        folded=_fold(text)
        for kind,value in known:
            toks=[t for t in re.split(r'[\s\-_]+',value.strip()) if t]
            if not toks: continue
            pat=r'[\s\-_]+'.join(re.escape(_fold(t)) for t in toks)
            spans.extend(Span(m.start(),m.end(),kind) for m in re.finditer(pat,folded,re.I))
        return spans

class Blocked(Exception):
    def __init__(self, reasons): self.reasons=sorted(set(reasons))


def validate_text(text, *, tokens=False):
    if not text.strip() or len(text)>MAX_TEXT: raise Blocked(['EMPTY_OR_OVERSIZE'])
    # Reject noncanonical Unicode rather than silently modifying material claim facts.
    if '�' in text:  # U+FFFD = a decoding failure upstream; never trust-partially, fail closed
        raise Blocked(['DECODING_REPLACEMENT_CHAR'])
    if unicodedata.normalize('NFKC',text)!=text:
        raise Blocked(['UNSUPPORTED_ENCODING_OR_CONTROL'])
    for c in text:
        if c in '\n\r\t': continue
        cat=unicodedata.category(c)
        if cat in ('Cc','Cf','Cs','Zl','Zp') or (cat=='Zs' and c!=' ') or ord(c) in INVISIBLE:
            raise Blocked(['UNSUPPORTED_ENCODING_OR_CONTROL'])
    if not tokens and RESERVED.search(text): raise Blocked(['RESERVED_PLACEHOLDER'])


def merge(spans, length):
    """Union overlapping spans: never leave the tail of a lower-priority finding."""
    out=[]
    for s in sorted(spans,key=lambda x:(x.start,-x.end,x.kind)):
        if not 0<=s.start<s.end<=length or (not s.block and s.kind not in KINDS): raise RuntimeError('Invalid detector span')
        if out and s.start<out[-1].end:
            p=out.pop(); kind=p.kind if p.kind==s.kind else 'IDENTIFIER'
            out.append(Span(p.start,max(p.end,s.end),kind,p.block or s.block))
        else: out.append(s)
    return out


def sanitize(text,known,detector,map_value):
    validate_text(text)
    for kind,value in known:
        if kind not in KINDS or not 2<=len(value)<=200: raise Blocked(['INVALID_DECLARED_IDENTIFIER'])
        validate_text(value)
    findings=detector.scan(text,known)
    blocks=[s.kind for s in findings if s.block]
    if blocks: raise Blocked(blocks)
    spans=merge(findings,len(text))
    parts=[]; cursor=0; counts={}
    for s in spans:
        if s.end-s.start>200: raise Blocked(['IDENTIFIER_SPAN_TOO_LARGE'])
        parts.append(text[cursor:s.start]); parts.append(map_value(s.kind,text[s.start:s.end])); cursor=s.end
        counts[s.kind]=counts.get(s.kind,0)+1
    parts.append(text[cursor:]); candidate=''.join(parts)
    if len(candidate)>MAX_TEXT: raise Blocked(['CANDIDATE_TOO_LARGE'])
    # Strip only issued placeholders before residual inspection. Review cannot be released if a rule still detects data.
    residual=TOKEN.sub('\n',candidate)
    if detector.scan(residual,known): raise Blocked(['RESIDUAL_DETECTION'])
    return candidate,counts
