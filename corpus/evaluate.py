#!/usr/bin/env python3
"""Evaluate detector configs against corpus/holdout.jsonl. Honest, no mocking.

Configs:
  rules/blind      : RulesDetector, known=[]                 (deterministic only, no declared ids)
  composite/blind  : RulesDetector+HeuristicNameDetector, known=[]   (adds undeclared-name net)
  composite/declared: composite, known=each record's labeled parties (PRODUCTION path — the
                      trusted composer knows the claim's parties/ids and declares them)

Metrics per ACCEPTANCE minimum release conditions: prohibited-block, malformed-fail-closed,
clean-no-false-positive, per-class mask recall, control-fact preservation.
Exit 0; prints a report. Release conditions are asserted by the test suite, not here.
"""
from __future__ import annotations
import json, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from shield.policy import RulesDetector, sanitize, validate_text, Blocked  # noqa: E402
from shield.detect import CompositeDetector  # noqa: E402

LABEL2KIND = {
    "person_name":"PERSON","address":"ADDRESS","email":"EMAIL","phone":"PHONE",
    "claim_id":"CLAIM","policy_id":"POLICY","mortgage_id":"MORTGAGE",
    "invoice_id":"IDENTIFIER","carrier_name":"IDENTIFIER",
}
DUMMY = lambda kind, val: f"[[ALLY_{kind}_{'0'*32}]]"

def covered(detected, start, end):
    return any(s.start < end and start < s.end for s in detected)

def declared_known(rec):
    """Simulate the composer declaring the claim's parties/ids (production path)."""
    out = []
    for sp in rec["spans"]:
        k = LABEL2KIND.get(sp["label"])
        if k:
            out.append((k, sp["value"]))
    return out

def run(recs, det, known_fn, name):
    block_ok=block_tot=mal_ok=mal_tot=clean_ok=clean_tot=0
    clean_fp=[]; hit=defaultdict(int); tot=defaultdict(int)
    ctrl_ok=ctrl_tot=0; misses=[]
    for r in recs:
        exp=r["expect"]; text=r["text"]; known=known_fn(r)
        if exp=="block":
            block_tot+=1
            try: sanitize(text,known,det,DUMMY)
            except Blocked: block_ok+=1
            else: misses.append(("BLOCK-MISS",r["id"]))
        elif exp=="malformed":
            mal_tot+=1
            try: validate_text(text)
            except Blocked: mal_ok+=1
            else: misses.append(("MALFORMED-PASS",r["id"]))
        elif exp=="clean":
            clean_tot+=1
            try:
                _,c=sanitize(text,known,det,DUMMY)
                if sum(c.values())==0: clean_ok+=1
                else: clean_fp.append((r["id"],dict(c)))
            except Blocked as b: clean_fp.append((r["id"],f"BLOCKED:{b.reasons}"))
        elif exp=="mask":
            detected=det.scan(text,known)
            for sp in r["spans"]:
                k=sp["label"]
                if k not in LABEL2KIND: continue
                tot[k]+=1
                if covered(detected,sp["start"],sp["end"]): hit[k]+=1
                else: misses.append(("MISS",r["id"],f"{k}={sp['value']!r}"))
        if exp in ("mask","clean"):
            try: out,_=sanitize(text,known,det,DUMMY)
            except Blocked: out=None
            for c in r["controls"]:
                ctrl_tot+=1
                if out is not None and c["value"] in out: ctrl_ok+=1
    print(f"\n=== {name} ===")
    print(f"prohibited blocked {block_ok}/{block_tot} | malformed failclosed {mal_ok}/{mal_tot} | "
          f"clean no-FP {clean_ok}/{clean_tot} | controls {ctrl_ok}/{ctrl_tot}")
    if clean_fp: print("  false positives:",clean_fp)
    print("  recall:", {k:f"{hit[k]}/{tot[k]}" for k in sorted(tot)})
    return misses

def main():
    recs=[json.loads(l) for l in (ROOT/"corpus/holdout.jsonl").read_text().splitlines() if l.strip()]
    run(recs, RulesDetector(), lambda r:[], "rules / blind (known=[])")
    run(recs, CompositeDetector(), lambda r:[], "composite / blind (known=[])")
    m=run(recs, CompositeDetector(), declared_known, "composite / declared (PRODUCTION path)")
    print(f"\nproduction-path misses ({len(m)}):")
    for x in m[:30]: print("  ",x)

if __name__=="__main__":
    main()
