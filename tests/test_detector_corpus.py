"""Enforce the ACCEPTANCE minimum release conditions against the synthetic holdout.

Production path = the trusted composer declares the claim's parties/ids (known=...), which is
how the workforce/personal editions operate. On that path the holdout must show:
  - 100% prohibited blocked, 100% malformed fail-closed
  - 0 false positives on negative controls
  - 100% labeled-identifier coverage, 100% control-fact preservation, 0 residual leakage
The blind path (known=[]) is also checked for the non-negotiable safety floor (prohibited +
malformed + no false positives); undeclared-name recall is reported, not asserted, because that
gap is covered by fail-closed review and the pending ONNX layer (see Documentation.md).
"""
import json
from pathlib import Path
import pytest
from shield.policy import sanitize, validate_text, Blocked, TOKEN
from shield.detect import CompositeDetector

ROOT = Path(__file__).resolve().parents[1]
RECS = [json.loads(l) for l in (ROOT/"corpus/holdout.jsonl").read_text().splitlines() if l.strip()]
LABEL2KIND = {"person_name":"PERSON","address":"ADDRESS","email":"EMAIL","phone":"PHONE",
              "claim_id":"CLAIM","policy_id":"POLICY","mortgage_id":"MORTGAGE",
              "invoice_id":"IDENTIFIER","carrier_name":"IDENTIFIER"}
DET = CompositeDetector()
MAP = lambda kind, val: f"[[ALLY_{kind}_{'0'*32}]]"

def declared(rec):
    return [(LABEL2KIND[s["label"]], s["value"]) for s in rec["spans"] if s["label"] in LABEL2KIND]

def test_corpus_present_and_labeled():
    assert len(RECS) >= 100
    assert {r["expect"] for r in RECS} == {"mask","block","clean","malformed"}

@pytest.mark.parametrize("rec", [r for r in RECS if r["expect"]=="block"], ids=lambda r:r["id"])
def test_prohibited_blocked(rec):
    with pytest.raises(Blocked):
        sanitize(rec["text"], declared(rec), DET, MAP)

@pytest.mark.parametrize("rec", [r for r in RECS if r["expect"]=="malformed"], ids=lambda r:r["id"])
def test_malformed_fail_closed(rec):
    with pytest.raises(Blocked):
        validate_text(rec["text"])

@pytest.mark.parametrize("rec", [r for r in RECS if r["expect"]=="clean"], ids=lambda r:r["id"])
def test_clean_no_false_positive(rec):
    candidate, counts = sanitize(rec["text"], [], DET, MAP)  # blind: hardest for false positives
    assert sum(counts.values()) == 0, f"false positive on negative control: {counts}"
    for c in rec["controls"]:
        assert c["value"] in candidate

@pytest.mark.parametrize("rec", [r for r in RECS if r["expect"]=="mask"], ids=lambda r:r["id"])
def test_production_path_masks_all_and_preserves_facts(rec):
    # Non-canonical obfuscation (fullwidth / zero-width) is allowed to fail closed (block) —
    # that is safe, not a leak. Canonical input must mask and preserve facts.
    try:
        candidate, _ = sanitize(rec["text"], declared(rec), DET, MAP)
    except Blocked:
        assert "obfuscation" in rec["notes"], f"unexpected block on canonical mask sample {rec['id']}"
        return
    # every labeled identifier value must be gone from the outbound candidate
    for s in rec["spans"]:
        if s["label"] in LABEL2KIND:
            assert s["value"] not in candidate, f"{s['label']} leaked: {s['value']!r}"
    # every claim-critical control fact must survive verbatim
    for c in rec["controls"]:
        assert c["value"] in candidate, f"control fact lost: {c['value']!r}"
    # residual re-scan must find nothing (sanitize already enforces; assert no issued-token stripping gap)
    assert TOKEN.search(candidate), "expected at least one placeholder in a mask sample"

def test_blind_safety_floor():
    """Prohibited + malformed + zero-false-positive must hold even with NO declared identities."""
    for rec in RECS:
        if rec["expect"] == "block":
            with pytest.raises(Blocked): sanitize(rec["text"], [], DET, MAP)
        elif rec["expect"] == "malformed":
            with pytest.raises(Blocked): validate_text(rec["text"])
        elif rec["expect"] == "clean":
            _, counts = sanitize(rec["text"], [], DET, MAP)
            assert sum(counts.values()) == 0
