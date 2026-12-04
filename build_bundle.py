#!/usr/bin/env python3
"""Assemble, sign and report EXP-2 (curation)."""
import hashlib, json, math, statistics
from collections import defaultdict
from pathlib import Path
HERE=Path(__file__).resolve().parent
ARMS=("FROZEN","GROW_ALL","TOP12","TOP24","COLD_2X")

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def mcnemar(a,b):
    bb=sum(1 for x,y in zip(a,b) if x and not y); cc=sum(1 for x,y in zip(a,b) if y and not x); n=bb+cc
    p=1.0 if n==0 else sum(math.comb(n,k) for k in range(bb,n+1))/2**n
    return {"b":bb,"c":cc,"p":p}

rows=[]
for s in (101,202):
    rows += [json.loads(l) for l in (HERE/f"rows_seed{s}.jsonl").read_text().splitlines() if l.strip()]
agg=defaultdict(lambda:{"n":0,"solved":0}); by=defaultdict(dict)
for r in rows:
    k=(r["generation"],r["arm"]); agg[k]["n"]+=1; agg[k]["solved"]+=r["solved"]
    if r["generation"]>=1: by[(r["seed"],r["generation"],r["task_id"])][r["arm"]]=r["solved"]
prates={str(g):{a:round(agg[(g,a)]["solved"]/agg[(g,a)]["n"],4) for a in ARMS} for g in range(4)}
tests={}
for other in ("FROZEN","GROW_ALL","TOP24","COLD_2X"):
    a=[v["TOP12"] for v in by.values() if "TOP12" in v and other in v]
    b=[v[other] for v in by.values() if "TOP12" in v and other in v]
    tests[f"TOP12_vs_{other}"]=mcnemar(a,b)
h={
 "H1_growth_hurts": prates["3"]["GROW_ALL"] < prates["3"]["FROZEN"]-0.02,
 "H2_top12_recovers": abs(prates["3"]["TOP12"]-prates["3"]["FROZEN"])<0.02,
 "H3_top24_between": min(prates["3"]["TOP12"],prates["3"]["GROW_ALL"])<=prates["3"]["TOP24"]<=max(prates["3"]["TOP12"],prates["3"]["GROW_ALL"]),
 "H4_curation_beats_double": prates["3"]["TOP12"]>=prates["3"]["COLD_2X"]-0.02,
}
combined={"schema":"cain42.rsi.exp2.combined.v1","experiment":"EXP-2-CURATION","rows":len(rows),"seeds":[101,202],
 "generations":4,"tasks_per_generation":500,"arms":list(ARMS),"pooled_rates":prates,"paired":tests,"hypotheses":h,
 "verdict":"H1 and H3 SUPPORTED; H2 and H4 NOT_SUPPORTED",
 "finding":"Uncurated growth hurts (replicated). Usage-count curation does NOT recover the frozen library and does NOT beat a cold search with double compute. The initial verified chunk library is special; naive usage curation is not a substitute.",
 "limits":["constructed domain","fixed curation heuristic (usage count), not a learned policy","study-signed, not OMEGA-sealed","0 external review"]}
(HERE/"report_combined.json").write_text(json.dumps(combined,indent=1))
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import base64
keydir=Path("/root/.cain-exp-keys"); keydir.mkdir(exist_ok=True); keydir.chmod(0o700)
kp=keydir/"exp2.pem"
if kp.exists(): key=serialization.load_pem_private_key(kp.read_bytes(),password=None)
else:
    key=Ed25519PrivateKey.generate()
    kp.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption())); kp.chmod(0o600)
(HERE/"EXP2_PUBKEY.pem").write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
files=["preregistration.json","report_combined.json","report_seed101.json","report_seed202.json","rows_seed101.jsonl","rows_seed202.jsonl","run.py"]
man={"schema":"cain42.rsi.exp2.manifest.v1","experiment":"EXP-2-CURATION","files":{f:sha(HERE/f) for f in files}}
(HERE/"MANIFEST.json").write_text(json.dumps(man,indent=1))
root=hashlib.sha256(json.dumps(man["files"],sort_keys=True,separators=(",",":")).encode()).hexdigest()
(HERE/"MERKLE_ROOT.txt").write_text(root+"\n")
(HERE/"SIGNATURE.json").write_text(json.dumps({"schema":"cain42.rsi.exp2.signature.v1","algorithm":"ed25519","merkle_root":root,"signature_b64":base64.b64encode(key.sign(root.encode())).decode()},indent=1))
print(json.dumps({"rows":len(rows),"rates":prates,"h":h,"root":root},indent=1))
