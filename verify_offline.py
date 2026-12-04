#!/usr/bin/env python3
"""Verify EXP-2 offline: hashes, Merkle, Ed25519, recomputed rates and McNemar counts."""
import base64, hashlib, json, math, sys
from collections import defaultdict
from pathlib import Path
HERE=Path(__file__).resolve().parent

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def mcnemar(a,b):
    bb=sum(1 for x,y in zip(a,b) if x and not y); cc=sum(1 for x,y in zip(a,b) if y and not x); n=bb+cc
    p=1.0 if n==0 else sum(math.comb(n,k) for k in range(bb,n+1))/2**n
    return {"b":bb,"c":cc,"p":p}

def main():
    fails=[]
    man=json.loads((HERE/"MANIFEST.json").read_text())
    for f,h in man["files"].items():
        if not (HERE/f).exists(): fails.append("missing "+f)
        elif sha(HERE/f)!=h: fails.append("hash "+f)
    root=hashlib.sha256(json.dumps(man["files"],sort_keys=True,separators=(",",":")).encode()).hexdigest()
    if (HERE/"MERKLE_ROOT.txt").read_text().strip()!=root: fails.append("merkle")
    sig=json.loads((HERE/"SIGNATURE.json").read_text())
    from cryptography.hazmat.primitives import serialization
    pub=serialization.load_pem_public_key((HERE/"EXP2_PUBKEY.pem").read_bytes())
    try: pub.verify(base64.b64decode(sig["signature_b64"]),root.encode())
    except Exception: fails.append("signature")
    rows=[]
    for s in (101,202): rows+=[json.loads(l) for l in (HERE/f"rows_seed{s}.jsonl").read_text().splitlines() if l.strip()]
    agg=defaultdict(lambda:{"n":0,"solved":0}); by=defaultdict(dict)
    for r in rows:
        k=(r["generation"],r["arm"]); agg[k]["n"]+=1; agg[k]["solved"]+=r["solved"]
        if r["generation"]>=1: by[(r["seed"],r["generation"],r["task_id"])][r["arm"]]=r["solved"]
    rep=json.loads((HERE/"report_combined.json").read_text())
    for g in range(4):
        for a in ("FROZEN","GROW_ALL","TOP12","TOP24","COLD_2X"):
            v=round(agg[(g,a)]["solved"]/agg[(g,a)]["n"],4)
            if abs(v-rep["pooled_rates"][str(g)][a])>1e-9: fails.append(f"rate g{g} {a}")
    for other in ("FROZEN","GROW_ALL","TOP24","COLD_2X"):
        a=[v["TOP12"] for v in by.values() if "TOP12" in v and other in v]
        b=[v[other] for v in by.values() if "TOP12" in v and other in v]
        t=mcnemar(a,b)
        if t["b"]!=rep["paired"][f"TOP12_vs_{other}"]["b"]: fails.append(f"mcnemar {other}")
    print(json.dumps({"rows":len(rows),"rates":rep["pooled_rates"]["3"],"hypotheses":rep["hypotheses"],"fails":fails},indent=1))
    print("PASS" if not fails else "FAIL"); return 0 if not fails else 1

if __name__=="__main__": sys.exit(main())
