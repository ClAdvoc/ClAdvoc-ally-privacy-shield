"""Composite detector (ADR-001 layered design).

Layer 1: policy.RulesDetector — deterministic insurance/prohibited recognizers (reused).
Layer 2a: declared-identity exact masking — the trusted composer passes the claim's known
          parties/ids as `known`; RulesDetector already masks those exactly. This is the
          PRIMARY name path in production (scope-aware), not blind NER.
Layer 2b: HeuristicNameDetector — a conservative, offline, $0 safety net for UNDECLARED
          person/organization names (TitleCase runs + role-anchored captures). Fail-closed
          posture: the egress gate blocks on low confidence, so a miss here does not silently
          leak — it either is caught by declared-identity masking or blocks at review.
Layer 2c: OnnxNameDetector — dslim/bert-base-NER (MIT) as a quantized ONNX model, behind this
          same interface, for novel / obfuscated / out-of-anchor person & org names. Fail-safe:
          disabled (returns []) when the model assets are absent; see shield/ner.py.

CompositeDetector merges all active layers' spans; policy.sanitize() does the union + residual
re-scan + fail-closed enforcement unchanged.
"""
from __future__ import annotations
import re
from .policy import RulesDetector, Span
from .ner import OnnxNameDetector

# Role/context anchors that strongly precede a person or org name in claim text.
_ANCHOR = re.compile(
    r'(?i)\b(?:insured|named\s+insured|policyholder|claimant|adjuster|contractor|mortgagee|'
    r'tenant|witness|attorney|spouse|customer|contact|attn|re|mr|mrs|ms|dr)\b[\s:.,-]*')
# A TitleCase run: 2-3 words each Capital + lowercase tail (ASCII). Deliberately strict to
# protect the zero-false-positive requirement on negative-control text.
_TITLE_RUN = re.compile(r'\b[A-Z][a-z]{1,}(?:[ \t]+[A-Z][a-z]+){1,2}\b')
# Org/carrier marker: a TitleCase run followed by a company marker or the fiction tag.
_ORG = re.compile(r'\b[A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z&.]+){0,3}\s*(?:\(fict\.\)|'
                  r'Mutual|Casualty|Insurance|Underwriters|P&C|LLC|Inc\.?|Group|Co\.?)\b')
# Words that can begin a capitalized run in prose but are not names — guard false positives.
_STOP = {"Coverage","Replacement","Policy","Claim","Wind","Hail","Date","Loss","Proof",
         "Mortgagee","Invoice","Contact","Street","Mailing","Property","Re","See","Section",
         "Carrier","Claimant","Insured","Deductible","Dear","The","This","Please","Attn"}
# Spaced-out letters ("B a r t" ...) — a common obfuscation; mask the whole run as a name.
_SPACED = re.compile(r'\b(?:[A-Za-z][ \t]){3,}[A-Za-z]\b')

class HeuristicNameDetector:
    """Offline, model-free person/org name net. Conservative by design (precision > recall);
    the ONNX layer (2c) raises recall once its weights can be fetched."""
    def scan(self, text, known):
        spans = []
        # spaced-out obfuscation -> mask whole run
        for m in _SPACED.finditer(text):
            spans.append(Span(m.start(), m.end(), 'PERSON'))
        # role-anchored names: a TitleCase run immediately after an anchor
        for a in _ANCHOR.finditer(text):
            m = _TITLE_RUN.match(text, a.end())
            if m and text[m.start():m.end()].split()[0] not in _STOP:
                spans.append(Span(m.start(), m.end(), 'PERSON'))
        # free-standing TitleCase runs (unanchored) — skip prose stopwords and sentence-initial
        # capitalization (a run right after . ! ? : or at text start is usually not a name;
        # the declared-identity path covers a name that genuinely opens a sentence).
        for m in _TITLE_RUN.finditer(text):
            first = text[m.start():m.end()].split()[0]
            if first in _STOP:
                continue
            before = text[:m.start()].rstrip()
            if not before or before[-1] in '.!?:':
                continue
            spans.append(Span(m.start(), m.end(), 'PERSON'))
        # org / carrier names
        for m in _ORG.finditer(text):
            if text[m.start():m.end()].split()[0] not in _STOP:
                spans.append(Span(m.start(), m.end(), 'IDENTIFIER'))
        return spans

class CompositeDetector:
    def __init__(self, layers=None):
        self.layers = layers if layers is not None else [RulesDetector(), HeuristicNameDetector(), OnnxNameDetector()]
    def scan(self, text, known):
        out = []
        for d in self.layers:
            out.extend(d.scan(text, known))
        return out
