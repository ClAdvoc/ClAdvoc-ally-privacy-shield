"""Blind-path (known=[]) coverage for free-text PII forms the extension sees when no
declared identity is supplied (ad-hoc typing into ChatGPT). Asserts the common forms get
masked AND that negative controls (money, loss/coverage dates, ordinary prose) are preserved.
This is the extension's effective path, so it is the one that must not leak."""
import pytest
from shield.policy import sanitize
from shield.detect import CompositeDetector

DET = CompositeDetector()
MAP = lambda kind, val: f"[[ALLY_{kind}_{'0'*32}]]"

def blind(text):
    cand, counts = sanitize(text, [], DET, MAP)
    return cand, counts

# (text, substrings that MUST be masked out of the outbound candidate)
MUST_MASK = [
    ("Claim MMIC-2025-0456 is open.", ["MMIC-2025-0456"]),
    ("See policy HO-88213 for terms.", ["HO-88213"]),
    ("Property at 3274 Weatherstone Way, Marietta GA.", ["3274 Weatherstone Way", "Marietta GA"]),
    ("Insured lives in Cape Verdant, FL 33266 now.", ["Cape Verdant, FL 33266"]),
    ("Mailing: 18 Birch Ct, Atlanta, GA 30301.", ["18 Birch Ct", "Atlanta, GA 30301"]),
    ("Claimant date of birth 04/12/1980 on file.", ["04/12/1980"]),
    ("Mortgage 553720011 held by the bank.", ["553720011"]),
]

# (text, substrings that MUST survive — negative controls, no false positive)
MUST_KEEP = [
    ("Coverage summary: policy limit $537,000; RCV $48,007.95.", ["policy limit $537,000", "RCV $48,007.95"]),
    ("Date of loss 10/01/2025; wind/hail peril.", ["Date of loss 10/01/2025"]),
    ("The claim was denied and the policy lapsed.", ["claim was denied", "policy lapsed"]),
    ("We can go OR stay; either works.", ["go OR stay"]),
    ("Replacement cost value applies to this loss.", ["Replacement cost value"]),
    ("Deductible $4,222 under the homeowners policy.", ["Deductible $4,222"]),
]

@pytest.mark.parametrize("text,subs", MUST_MASK, ids=[t[:24] for t,_ in MUST_MASK])
def test_blind_masks(text, subs):
    cand, _ = blind(text)
    for s in subs:
        assert s not in cand, f"LEAKED {s!r} in blind outbound: {cand!r}"

@pytest.mark.parametrize("text,subs", MUST_KEEP, ids=[t[:24] for t,_ in MUST_KEEP])
def test_blind_keeps_controls(text, subs):
    cand, counts = blind(text)
    for s in subs:
        assert s in cand, f"FALSE POSITIVE: {s!r} removed from {cand!r} (counts={counts})"
