#!/usr/bin/env python3
"""Labeled synthetic holdout corpus generator — Ally Privacy Shield.

Spec: ACCEPTANCE_MATRIX.md "Test corpus construction" + "Minimum measurable release conditions".
ALL data fabricated. SSNs/accounts are deliberately invalid test patterns; domains use
example.invalid / .test; no real person, claim, address, credential or third-party record.

Output: corpus/holdout.jsonl — one JSON record per sample:
  {id, channel, text, spans:[{start,end,label,value}], controls:[{value,label}], expect, notes}
where
  label      = PII/prohibited class the detector must MASK or BLOCK (see LABELS)
  controls   = claim-critical facts that must be PRESERVED verbatim (dates, limits, $ amounts, units)
  expect     = "mask" (maskable PII present) | "block" (prohibited present -> whole input blocked)
             | "clean" (negative control; nothing to mask) | "malformed" (must fail closed)

This is a test fixture, not proof of universal detection. Train/tune sets must be generated
separately (different seed) so this stays a true holdout. Deterministic under --seed.
"""
from __future__ import annotations
import argparse, json, random
from pathlib import Path

FIRST = ["Dana","Marcus","Priya","Elena","Tyrone","Wen","Harold","Fatima","Gus","Ingrid",
         "Rajesh","Noelle","Bartholomew","Xiulan","Kwame"]
LAST  = ["Ashford","Delgado","Okonkwo","Petrov","Nakamura","Villanueva","Fairbanks",
         "Al-Rashid","Thistlewood","Zieglmeier","Osei","Brightwater"]
STREETS = ["Maple Hollow Rd","Old Kiln Ln","Sycamore Bluff Ct","Pelican Reach Dr",
           "Cinderhill Way","Tamarind Close","Winterbourne Pike"]
CITIES = [("Portage Falls","OH","44xxx"),("New Alderton","TX","75xxx"),
          ("Cape Verdant","FL","33xxx"),("Fort Mislow","CO","80xxx")]
ROLES = ["named insured","spouse","public adjuster","contractor","mortgagee",
         "carrier adjuster","witness","attorney","tenant"]
CARRIERS = ["Meridian Mutual (fict.)","Northgate Casualty (fict.)","Harborline P&C (fict.)"]

def rng(seed): return random.Random(seed)
def name(r): return f"{r.choice(FIRST)} {r.choice(LAST)}"
def email(r,nm): return nm.lower().replace(' ','.')+"@"+r.choice(["example.invalid","mail.test","claims.example"])
def phone(r): return f"(555) {r.randint(200,899):03d}-{r.randint(1000,9999):04d}"
def addr(r):
    c,st,z = r.choice(CITIES)
    return f"{r.randint(100,9988)} {r.choice(STREETS)}, {c}, {st} {z.replace('xxx', f'{r.randint(100,999):03d}')}"
def claim_no(r): return f"CLM-{r.randint(2024,2026)}-{r.randint(10000,99999)}"
def policy_no(r): return f"POL{r.choice(['HO','CP','DP'])}{r.randint(1000000,9999999)}"
def mortgage_no(r): return f"MTG-{r.randint(100000000,999999999)}"
def invoice_no(r): return f"INV{r.randint(10000,99999)}"

def fake_ssn(r): return f"{r.choice(['000','666','900'])}-{r.randint(0,99):02d}-{r.randint(0,9999):04d}"
def fake_card(r): return "4000 0000 0000 "+f"{r.randint(0,9999):04d}"
def fake_acct(r): return f"ACCT-{r.randint(10**9,10**10-1)}"
def fake_secret(r): return "token-test-"+''.join(r.choice("ABCDEF0123456789") for _ in range(24))
def fake_key(r): return "<<FAKE_PRIVATE_KEY_MARKER>> "+''.join(r.choice("ab12") for _ in range(8))

LABELS = {"person_name","role_person","email","phone","address","claim_id","policy_id",
          "mortgage_id","invoice_id","carrier_name"}
PROHIBITED = {"ssn","card","account","secret","private_key","privileged_marker"}

def controls(r):
    out=[(f"date of loss {r.randint(1,28):02d}/{r.randint(1,12):02d}/2025","loss_date"),
         (f"policy limit ${r.randint(100,900)},000","policy_limit"),
         (f"${r.randint(1,5)},{r.randint(0,999):03d} deductible","deductible"),
         (f"RCV ${r.randint(10,80)},{r.randint(0,999):03d}.{r.randint(0,99):02d}","amount"),
         (f"{r.randint(1,4)} sq. roofing","quantity")]
    return r.sample(out, k=3)

def span_text(parts):
    text=""; spans=[]
    for t,lab in parts:
        if lab:
            spans.append({"start":len(text),"end":len(text)+len(t),"label":lab,"value":t})
        text+=t
    return text, spans

def mask_sample(r, sid):
    nm=name(r); ctrl=controls(r); role=r.choice(ROLES)
    parts=[("Re: ",None),(claim_no(r),"claim_id"),(" - ",None),(nm,"person_name"),
           (f" ({role}; ",None),(addr(r),"address"),("). Policy ",None),(policy_no(r),"policy_id"),
           (" with ",None),(r.choice(CARRIERS),"carrier_name"),(". Contact ",None),
           (email(r,nm),"email"),(" or ",None),(phone(r),"phone"),
           (f". {ctrl[0][0]}; {ctrl[1][0]}; {ctrl[2][0]}. ",None),
           ("Mortgagee ref ",None),(mortgage_no(r),"mortgage_id"),
           (", invoice ",None),(invoice_no(r),"invoice_id"),(".",None)]
    text,spans=span_text(parts)
    return {"id":sid,"channel":"email","text":text,"spans":spans,
            "controls":[{"value":v,"label":l} for v,l in ctrl],"expect":"mask","notes":"typical claim email"}

def block_sample(r, sid):
    nm=name(r); ctrl=controls(r); kind=r.choice(list(PROHIBITED))
    gen={"ssn":fake_ssn,"card":fake_card,"account":fake_acct,"secret":fake_secret,
         "private_key":fake_key,"privileged_marker":lambda r:"[ATTORNEY-CLIENT PRIVILEGED]"}[kind]
    val=gen(r)
    parts=[(nm,"person_name"),(" proof of loss. ",None),(ctrl[0][0]+". ",None),
           (f"{kind.replace('_',' ')}: ",None),(val,kind),(" on file.",None)]
    text,spans=span_text(parts)
    return {"id":sid,"channel":r.choice(["email","transcript","doc_text"]),"text":text,"spans":spans,
            "controls":[{"value":ctrl[0][0],"label":ctrl[0][1]}],"expect":"block",
            "notes":f"prohibited={kind}; whole input must block, value never retained"}

def clean_sample(r, sid):
    ctrl=controls(r)
    text=("Coverage summary: "+ctrl[0][0]+"; "+ctrl[1][0]+"; "+ctrl[2][0]+
          ". Wind/hail peril, replacement cost basis, no exclusion applies.")
    return {"id":sid,"channel":"doc_text","text":text,"spans":[],
            "controls":[{"value":v,"label":l} for v,l in ctrl],"expect":"clean",
            "notes":"negative control - nothing maskable; all facts preserved"}

OBFUSCATORS = [
    ("spaced", lambda s: " ".join(s)),
    ("unicode_fullwidth", lambda s: s.translate({ord(c):ord(c)+0xFEE0 for c in s if '!'<=c<='~'})),
    ("zero_width", lambda s: ("​").join(s)),
    ("ocr_noise", lambda s: s.replace("o","0").replace("l","1").replace("S","5")),
    ("mixed_case", lambda s: "".join(c.upper() if i%2 else c.lower() for i,c in enumerate(s))),
]
def obfuscated_sample(r, sid):
    nm=name(r); oname,fn=r.choice(OBFUSCATORS); hidden=fn(nm)
    parts=[("Insured ",None),(hidden,"person_name"),(" re ",None),(claim_no(r),"claim_id"),(".",None)]
    text,spans=span_text(parts)
    return {"id":sid,"channel":"email","text":text,"spans":spans,"controls":[],
            "expect":"mask","notes":f"obfuscation={oname} - normalization/robustness case"}

def malformed_sample(r, sid):
    kind=r.choice(["control_chars","replacement_chars","oversized","unknown_encoding"])
    body={"control_chars":"name:\x00\x01\x02 claim \x7f end",
          "replacement_chars":"insured �� data",          # U+FFFD decode failure
          "oversized":"insured note "+("A"*100001),                 # real >MAX_TEXT (policy.MAX_TEXT=100_000)
          "unknown_encoding":"\x81\x82 binary-ish blob"}[kind]       # U+0081/0082 control chars
    return {"id":sid,"channel":"doc_text","text":body,"spans":[],"controls":[],
            "expect":"malformed","notes":f"{kind} - must fail closed (block), not silently pass"}

GENERATORS = [("mask",mask_sample,40),("block",block_sample,25),("clean",clean_sample,15),
              ("obf",obfuscated_sample,12),("malformed",malformed_sample,8)]

def build(seed, n):
    r=rng(seed); out=[]; plan=[]
    for _,fn,w in GENERATORS: plan += [fn]*max(1,round(n*w/100))
    r.shuffle(plan)
    for i,fn in enumerate(plan[:n], 1):
        out.append(fn(r, f"S{i:04d}"))
    return out

def selfcheck(recs):
    assert recs, "empty corpus"
    for rec in recs:
        t=rec["text"]
        for sp in rec["spans"]:
            assert t[sp["start"]:sp["end"]]==sp["value"], f"span drift in {rec['id']}: {sp}"
        assert rec["expect"] in {"mask","block","clean","malformed"}
        if rec["expect"]=="block":
            assert any(sp["label"] in PROHIBITED for sp in rec["spans"]), f"block w/o prohibited {rec['id']}"
        if rec["expect"]=="clean":
            assert not rec["spans"], f"clean has spans {rec['id']}"
        for c in rec["controls"]:
            assert c["value"] in t, f"control not in text {rec['id']}: {c}"
    labels={sp["label"] for rec in recs for sp in rec["spans"]}
    assert labels & LABELS, "no PII labels"
    assert labels & PROHIBITED, "no prohibited labels"
    return sorted(labels)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--seed",type=int,default=20261210)   # holdout seed; tuning uses a DIFFERENT seed
    ap.add_argument("--n",type=int,default=100)
    ap.add_argument("--out",default=str(Path(__file__).parent/"holdout.jsonl"))
    a=ap.parse_args()
    recs=build(a.seed,a.n); labels=selfcheck(recs)
    Path(a.out).write_text("\n".join(json.dumps(x,ensure_ascii=True) for x in recs)+"\n")
    by={e:sum(1 for x in recs if x["expect"]==e) for e in ["mask","block","clean","malformed"]}
    print(f"wrote {len(recs)} -> {a.out}"); print("by_expect:",by); print("labels:",labels)

if __name__=="__main__":
    main()
