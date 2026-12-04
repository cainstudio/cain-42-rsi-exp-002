#!/usr/bin/env python3
"""EXP-2: curation of the inherited library under a fixed search budget."""
from __future__ import annotations
import argparse, json, math, random, statistics, time
from collections import defaultdict
from pathlib import Path

N = 32
PRIMS = [("p0", tuple((x+1)%N for x in range(N))), ("p1", tuple((3*x+1)%N for x in range(N))),
         ("p2", tuple(x^5 for x in range(N))), ("p3", tuple((5*x+7)%N for x in range(N))),
         ("p4", tuple(x^17 for x in range(N))), ("p5", tuple((7*x+3)%N for x in range(N)))]
IDENT = tuple(range(N))
PRIMS_ITEMS = [{"id": n, "table": t, "seq": [n], "uses": 0} for n, t in PRIMS]


def comp(a, b): return tuple(a[b[x]] for x in range(N))


def make_chunks(rng, k=12):
    seen, out = set(), []
    pairs = [(i, j) for i in range(6) for j in range(6) if i != j]
    rng.shuffle(pairs)
    for i, j in pairs:
        t = comp(PRIMS[j][1], PRIMS[i][1])
        if t == IDENT or t in seen: continue
        seen.add(t); out.append({"id": f"c{len(out)}", "table": t, "seq": [PRIMS[i][0], PRIMS[j][0]], "uses": 0})
        if len(out) == k: break
    return out


def search(task, items, max_depth, budget):
    frontier = [(IDENT, ())]; count = 0
    for _ in range(1, max_depth+1):
        nxt = []
        for tab, seq in frontier:
            for i, it in enumerate(items):
                count += 1
                if count > budget: return False, budget, None
                t = comp(it["table"], tab)
                if t == task: return True, count, [items[j]["id"] for j in seq] + [it["id"]]
                nxt.append((t, seq+(i,)))
        frontier = nxt
    return False, count, None


def mcnemar(a, b):
    bb = sum(1 for x, y in zip(a, b) if x and not y); cc = sum(1 for x, y in zip(a, b) if y and not x)
    n = bb+cc
    p = 1.0 if n == 0 else sum(math.comb(n, k) for k in range(bb, n+1)) / 2**n
    return {"b": bb, "c": cc, "p": p}


def run_seed(seed, tasks_per_gen=500, budget=400, budget_2x=800, out=None):
    rng = random.Random(seed); chunks = make_chunks(rng)
    arms = ["FROZEN", "GROW_ALL", "TOP12", "TOP24", "COLD_2X"]
    libs = {a: [] for a in arms}
    rows = []; t0 = time.time()

    for gen in range(4):
        tasks = []
        if gen == 0:
            ids = list(range(len(chunks))); rng.shuffle(ids)
            picks = ids + [rng.randrange(len(chunks)) for _ in range(tasks_per_gen-len(chunks))]
            for tid, ci in enumerate(picks[:tasks_per_gen]):
                tasks.append({"task_id": f"g{gen}-{tid}", "chunks": [ci], "table": chunks[ci]["table"]})
        else:
            for tid in range(tasks_per_gen):
                i, j = rng.randrange(len(chunks)), rng.randrange(len(chunks))
                tasks.append({"task_id": f"g{gen}-{tid}", "chunks": [i, j], "table": comp(chunks[j]["table"], chunks[i]["table"])})

        for task in tasks:
            for arm in arms:
                if arm == "COLD_2X":
                    items, depth, b = PRIMS_ITEMS, 4, budget_2x
                else:
                    items, depth, b = PRIMS_ITEMS + libs[arm], 2, budget
                solved, evals, prog = search(task["table"], items, depth, b)
                rows.append({"seed": seed, "generation": gen, "task_id": task["task_id"], "arm": arm,
                             "solved": bool(solved), "evaluations": evals, "program": prog,
                             "chunks": task["chunks"], "library": len(items)-len(PRIMS_ITEMS)})
                if solved and arm != "COLD_2X" and (gen == 0 or arm != "FROZEN"):
                    # usage credit for every macro item used
                    for cid in prog:
                        for m in libs[arm]:
                            if m["id"] == cid: m["uses"] += 1
                    # mine verified 2-primitive windows
                    seq = []
                    for cid in prog:
                        if cid.startswith("c"): seq += chunks[int(cid[1:])]["seq"]
                        elif cid.startswith("m"):
                            m = next((x for x in libs[arm] if x["id"] == cid), None)
                            seq += (m["seq"] if m else [])
                        else: seq.append(cid)
                    by = dict(PRIMS); seen = {x["table"] for x in libs[arm]}
                    for k in range(len(seq)-1):
                        a_, b_ = seq[k], seq[k+1]
                        if a_ not in by or b_ not in by: continue
                        t = comp(by[b_], by[a_])
                        if t == IDENT or t in seen: continue
                        seen.add(t); libs[arm].append({"id": f"m{len(libs[arm])}", "table": t, "seq": [a_, b_], "uses": 0})
        if gen == 0:
            base = sorted([dict(x) for x in libs["FROZEN"]], key=lambda x: x["id"])
            for a in ("FROZEN", "GROW_ALL", "TOP12", "TOP24"): libs[a] = [dict(x) for x in base]
        else:
            for a in ("TOP12", "TOP24"):
                k = 12 if a == "TOP12" else 24
                libs[a] = sorted(libs[a], key=lambda x: (-x["uses"], x["id"]))[:k]

    rep = summarise(rows, seed, time.time()-t0)
    if out:
        Path(out).write_text("\n".join(json.dumps(r) for r in rows)+"\n")
        Path(out).with_name("report.json").write_text(json.dumps(rep, indent=1))
    return rows, rep


def summarise(rows, seed, seconds):
    agg = defaultdict(lambda: {"n": 0, "solved": 0})
    for r in rows:
        k = (r["generation"], r["arm"]); agg[k]["n"] += 1; agg[k]["solved"] += r["solved"]
    rates = {str(g): {a: round(agg[(g, a)]["solved"]/agg[(g, a)]["n"], 4) for a in ("FROZEN", "GROW_ALL", "TOP12", "TOP24", "COLD_2X")} for g in range(4)}
    by = defaultdict(dict)
    for r in rows:
        if r["generation"] >= 1: by[(r["generation"], r["task_id"])][r["arm"]] = r["solved"]
    tests = {}
    for other in ("FROZEN", "GROW_ALL", "TOP24", "COLD_2X"):
        a = [v["TOP12"] for v in by.values() if "TOP12" in v and other in v]
        b = [v[other] for v in by.values() if "TOP12" in v and other in v]
        tests[f"TOP12_vs_{other}"] = mcnemar(a, b)
    h = {
      "H1_growth_hurts": rates["3"]["GROW_ALL"] < rates["3"]["FROZEN"] - 0.02,
      "H2_top12_recovers": abs(rates["3"]["TOP12"] - rates["3"]["FROZEN"]) < 0.02,
      "H3_top24_between": min(rates["3"]["TOP12"], rates["3"]["GROW_ALL"]) <= rates["3"]["TOP24"] <= max(rates["3"]["TOP12"], rates["3"]["GROW_ALL"]),
      "H4_curation_beats_double": rates["3"]["TOP12"] >= rates["3"]["COLD_2X"] - 0.02,
    }
    return {"schema": "cain42.rsi.exp2.report.v1", "seed": seed, "seconds": round(seconds, 2), "rows": len(rows),
            "rates": rates, "paired": tests, "hypotheses": h}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--seed", type=int, default=101)
    ap.add_argument("--tasks", type=int, default=500); ap.add_argument("--out", default="rows.jsonl")
    a = ap.parse_args(); rows, rep = run_seed(a.seed, a.tasks, out=a.out)
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
