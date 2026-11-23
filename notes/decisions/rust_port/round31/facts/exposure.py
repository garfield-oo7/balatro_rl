"""Round 31 facts (ops): recount LD exposure on the Round 29 Stage B LHF2RR78AOa4 world, read-only.

World rule (Round 29 zero fill, data/round29_lhf_980000/pairs.csv): the played LHF2RR78AOa4 game where one was
played, else the LH2RR78AOa4 control game. Candidate row: an lh_log row with hands_left == 1, discards_left > 0,
lh_type == 0 (LH played) and best_value == 0 (every searched option valued 0); matched to the blind whose
[entry_step, end_step) holds its step, same ante and blind_key.
"""
import csv, gzip, json, re, statistics as st, sys
from collections import Counter, defaultdict
from pathlib import Path

ARCH = Path("/home/lostcase/personal_projects/balatro_rl/archive/round29/out")
PAIRS = Path("/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/data/round29_lhf_980000/pairs.csv")
ROLL = {"j_misprint", "j_bloodstone", "j_space"}
MONEY = {"j_bull", "j_bootstraps"}
MONEY2 = {"j_business", "j_reserved_parking", "j_rough_gem", "j_golden_ticket", "j_to_the_moon"}
OUT = Path(__file__).resolve().parent


def load(d):
    g = {}
    for p in sorted(d.glob("ckpt/*.jsonl.gz")):
        k = int(re.search(r"shop13c_s(\d)", p.name)[1])
        with gzip.open(p, "rt") as h:
            for line in h:
                x = json.loads(line)
                key = (k, int(x["row"]["seed"]))
                assert key not in g
                g[key] = x
    return g


pairs = {(int(r["copy"]), int(r["deal"])): r for r in csv.DictReader(open(PAIRS))}
world, src, chunk_of = {}, {}, {}
n_ctrl = n_treat = 0
hand_ev_nonempty = Counter()
for cd in sorted(ARCH.glob("B??_control")):
    c = load(cd); t = load(cd.with_name(cd.name.replace("_control", "_treatment")))
    n_ctrl += len(c); n_treat += len(t)
    for arm, gs in (("control", c), ("treatment", t)):
        for x in gs.values():
            hand_ev_nonempty[arm] += bool(x.get("hand_events"))
    for key, cg in c.items():
        p = pairs[key]
        played = p["source"].startswith("played")
        assert (key in t) == played
        g = t[key] if played else cg
        assert (g["row"]["blinds"], g["row"]["won"]) == (int(p["world_blinds"]), int(p["world_won"]))
        world[key] = g; src[key] = p["source"]; chunk_of[key] = cd.name[:3]
assert len(world) == 3000 and world.keys() == pairs.keys()
print("games: control", n_ctrl, "treatment", n_treat, "world", len(world), "wins", sum(g["row"]["won"] for g in world.values()))
print("games with non-empty hand_events:", dict(hand_ev_nonempty))


def cand(r):
    return (r.get("hands_left") == 1 and r.get("discards_left", 0) > 0 and r.get("lh_type") == 0
            and r.get("best_value") == 0)


def board_keys(s):
    return {j["key"] for j in json.loads(s)} if s else set()


rows = []   # one dict per candidate row
for key, g in world.items():
    bl = sorted(g["blinds"], key=lambda b: int(b["blind_no"]))
    last = bl[-1] if bl else None
    for i, r in enumerate(x for x in g["lh_log"] if cand(x)):
        m = [b for b in bl if b["ante"] == r["ante"] and b["blind_key"] == r["blind_key"]
             and b["entry_step"] <= r["step"] < b["end_step"]]
        assert len(m) == 1, (key, r)
        b = m[0]
        hidden = r.get("path") == "hidden" or r.get("n_face_down", 0) > 0 or (r.get("m_size", 0) or 0) > 0
        eb, nb = board_keys(b["entry_board"]), board_keys(b["end_board"])
        hs = [h for h in g["hands"] if h["blind_no"] == b["blind_no"]]
        last_hand = hs[-1] if hs else None
        terminal = b is last and b["outcome"] == "lost" and r["step"] + 1 == b["end_step"]
        rows.append(dict(
            key=key, copy=key[0], deal=key[1], src=src[key], chunk=chunk_of[key], won=g["row"]["won"],
            blinds=g["row"]["blinds"], ante=b["ante"], slot="Boss" if b["boss"] else b["slot"], blind_key=b["blind_key"],
            outcome=b["outcome"], terminal=terminal, last_step=r["step"] + 1 == b["end_step"], hidden=hidden,
            nfd=r.get("n_face_down", 0), lhf_row=bool(r.get("lhf")), path=r.get("path", ""),
            roll=bool((eb | nb) & ROLL), roll_entry=bool(eb & ROLL), money=bool((eb | nb) & MONEY),
            money_entry=bool(eb & MONEY), money2=bool((eb | nb) & MONEY2),
            bones=("j_mr_bones" in eb or "j_mr_bones" in nb), bones_entry="j_mr_bones" in eb,
            hook=b["blind_key"] == "bl_hook", dl=r["discards_left"], need=r["need"], best=r["best_score"],
            total=(last_hand or {}).get("total"), last_hand_step=(last_hand or {}).get("step"), step=r["step"],
            seconds=g.get("seconds"), first_in_game=(i == 0), board_changed=(json.loads(b["entry_board"]) != json.loads(b["end_board"])),
            entry_keys=" ".join(sorted(eb))))

print("\ncandidate rows (superset, incl. cleared blinds):", len(rows), "in games", len({r["key"] for r in rows}))
term = [r for r in rows if r["terminal"]]
nonterm = [r for r in rows if not r["terminal"]]
print("terminal rows:", len(term), "non-terminal rows:", len(nonterm))
for r in nonterm:
    print("  non-terminal", r["key"], r["ante"], r["slot"], r["blind_key"], r["outcome"], "hidden", r["hidden"],
          "bones_entry", r["bones_entry"], "last_step", r["last_step"], "first_in_game", r["first_in_game"],
          "game also terminal", any(t["key"] == r["key"] for t in term))
games_multi = Counter(r["key"] for r in rows)
print("games with >1 candidate row:", sum(v > 1 for v in games_multi.values()))
plain = [r for r in term if not r["hidden"]]
print("\nterminal outside hidden path (Sol def: path hidden or n_face_down>0 or m_size>0):", len(plain))
print("  by copy:", sorted(Counter(r["copy"] for r in plain).items()), "distinct deals", len({r["deal"] for r in plain}))
print("  terminal with n_face_down == 0 (Opus def):", sum(r["nfd"] == 0 for r in term))
a8 = [r for r in plain if (r["ante"], r["slot"]) == (8, "Boss")]
print("  Ante 8 Boss:", len(a8), "by copy", sorted(Counter(r["copy"] for r in a8).items()), "distinct deals", len({r["deal"] for r in a8}))
print("  by cell:", sorted(Counter((r["ante"], r["slot"]) for r in plain).items()))
print("  by source:", dict(Counter(r["src"] for r in plain)), " LHF-written rows (lhf==1):", sum(r["lhf_row"] for r in plain))
print("\nflags on the 1,245 (plain terminal):")
for f in ("hook", "roll", "roll_entry", "money", "money_entry", "money2", "bones", "bones_entry"):
    print(f"  {f}: {sum(r[f] for r in plain)}")
nfd0 = [r for r in term if r["nfd"] == 0]
print("  roll (entry board) among n_face_down==0 terminal (Opus 334 def):", sum(r["roll_entry"] for r in nfd0))
print("  roll (entry board) among the 1,245:", sum(r["roll_entry"] for r in plain))
print("  hook & roll:", sum(r["hook"] and r["roll"] for r in plain), " hook or roll:", sum(r["hook"] or r["roll"] for r in plain))
print("  hook or roll or money(Bull/Bootstraps):", sum(r["hook"] or r["roll"] or r["money"] for r in plain))
cleanset = [r for r in plain if not (r["hook"] or r["roll"] or r["money"] or r["bones"])]
print("  none of hook/roll/Bull/Bootstraps/Bones:", len(cleanset), "of which A8 Boss",
      sum((r["ante"], r["slot"]) == (8, "Boss") for r in cleanset))
print("  A8 Boss: hook", sum(r["hook"] for r in a8), "roll", sum(r["roll"] for r in a8), "money", sum(r["money"] for r in a8))
print("  Hook triggers by cell:", sorted(Counter((r["ante"], r["slot"]) for r in plain if r["hook"]).items()))
print("  board changed within trigger blind (entry != end):", sum(r["board_changed"] for r in plain))
print("  discards_left at trigger:", sorted(Counter(r["dl"] for r in plain).items()))
cmp = Counter()
for r in plain:
    k = "roll" if r["roll"] else ("hook" if r["hook"] else "other")
    s = "none" if r["total"] is None else ("equal" if r["total"] == r["best"] else ("higher" if r["total"] > r["best"] else "lower"))
    cmp[(k, s)] += 1
print("  executed last-hand total vs logged best_score:", sorted(cmp.items()))
# timing
sec = lambda xs: [x for x in xs if x is not None]
allw = sec(g.get("seconds") for k, g in world.items() if chunk_of[k] not in ("B11", "B16"))
tp = sec(r["seconds"] for r in plain if r["chunk"] not in ("B11", "B16"))
tpa = sec(r["seconds"] for r in plain)
print("\ntiming (archived checkpoint seconds, Mac W=12):")
print(f"  world all, no B11/B16: n {len(allw)} mean {st.mean(allw):.2f}")
allw2 = sec(g.get("seconds") for g in world.values())
print(f"  world all, all chunks: n {len(allw2)} mean {st.mean(allw2):.2f} sum {sum(allw2):.0f}")
print(f"  1,245 trigger games, no B11/B16: n {len(tp)} mean {st.mean(tp):.2f}; all chunks n {len(tpa)} mean {st.mean(tpa):.2f} sum {sum(tpa):.0f}")
nontrig = sec(g.get("seconds") for k, g in world.items() if k not in {r['key'] for r in rows})
print(f"  games with no candidate row: n {len(nontrig)} mean {st.mean(nontrig):.2f}")
ta8 = sec(r["seconds"] for r in a8)
print(f"  A8 Boss trigger games: n {len(ta8)} mean {st.mean(ta8):.2f} sum {sum(ta8):.0f}")
# opus play order cells
order = Counter((r["ante"], r["slot"]) for r in plain)
json.dump([{k: v for k, v in r.items() if k != "key"} for r in rows], open(OUT / "candidate_rows.json", "w"))
print("\nwrote", OUT / "candidate_rows.json")

# ---- consolidated extras (were extra*.py, price.py) ----
import numpy as np
plain_all=[r for r in rows if not r["hidden"]]
print("\nplain candidate rows incl. Bones-saved non-terminal:", len(plain_all))
print("best_score < need on the 1,245:", sum(r["best"] < r["need"] for r in plain))
mb=[r for r in plain if r["money"] and not r["roll"] and not r["hook"]]
print("Bull/Bootstraps boards without roll or Hook:", len(mb), dict(Counter("equal" if r["total"]==r["best"] else ("higher" if r["total"]>r["best"] else "lower") for r in mb)))
print("A8 Boss by blind_key:", sorted(Counter(r["blind_key"] for r in a8).items()))
bones_games={r["key"] for r in nonterm}
print("Bones-saved games whose terminal row is in the 1,245:", sorted(k for k in bones_games if any(p["key"]==k for p in plain)))
# hl==1 rows by class
c=Counter(); lhfc=Counter(); secs_trig=[]; secs_disc=[]; secs_all=[]; kc=Counter(); hs=Counter(); he=Counter(); dol=Counter(); rr=Counter(); gap=[]
for key,g in world.items():
    bl=sorted(g["blinds"], key=lambda b:int(b["blind_no"]))
    for x in g["lh_log"]:
        secs_all.append(x.get("seconds",0))
        if not (x.get("hands_left")==1 and x.get("discards_left",0)>0): continue
        bv=x.get("best_value"); cls="bv=-1" if bv==-1 else ("bv=0" if bv==0 else ("0<bv<1" if bv<1 else "bv>=1"))
        c[(x.get("lh_type"),cls,"score<need" if x.get("best_score",-1)<x.get("need",0) else "score>=need","lhf" if x.get("lhf") else "lh")]+=1
        hidden = x.get("path")=="hidden" or x.get("n_face_down",0)>0 or (x.get("m_size",0) or 0)>0
        if x.get("lhf") and x.get("lh_type")==0 and x.get("best_score",-1)<x.get("need",0):
            lhfc[(bv, x.get("path"), x.get("shortcut"), "hidden" if hidden else "plain")]+=1
        if hidden: continue
        if x.get("lh_type")==1: secs_disc.append(x["seconds"])
        if not cand(x): continue
        secs_trig.append(x["seconds"])
        b=[b for b in bl if b["ante"]==x["ante"] and b["blind_key"]==x["blind_key"] and b["entry_step"]<=x["step"]<b["end_step"]][0]
        ek=[j["key"] for j in json.loads(b["entry_board"])]; nk=[j["key"] for j in json.loads(b["end_board"])]
        kc["same keys+order" if ek==nk else "keys differ"]+=1
        h=[y for y in g["hands"] if y["blind_no"]==b["blind_no"]]
        hs["last hand step == row step+1" if h and h[-1]["step"]==x["step"]+1 else "other"]+=1
        ev=[e for e in g.get("hand_events",[]) if e.get("ante")==b["ante"] and e.get("step") is not None and b["entry_step"]<=e["step"]<=x["step"]]
        he["hand_events in blind before row" if ev else "none"]+=1
        dol["entry_dollars==dollars_end" if b["entry_dollars"]==b["dollars_end"] else "differ"]+=1
        prev=[b2 for b2 in bl if b2["blind_no"]==b["blind_no"]-1]
        hsteps=[y["step"] for y in g.get("rr_log",[]) if y.get("hash_before") and y["step"]<x["step"]]
        if not hsteps: rr["no rr hash before row"]+=1
        else:
            last=max(hsteps); gap.append(x["step"]-last)
            rr["rr hash in the shop just before the blind" if prev and prev[0]["end_step"]<=last<=b["entry_step"] else "rr hash earlier"]+=1
print("hands_left==1, discards_left>0 rows by (lh_type, best_value class, score vs need, writer):")
for k,v in sorted(c.items(), key=str): print("  ",k,v)
print("LHF rows (play, score<need) by (best_value, path, shortcut, class):")
for k,v in sorted(lhfc.items(), key=str): print("  ",k,v)
print("plain candidate rows: board keys", dict(kc), "| hands", dict(hs), "| hand events", dict(he), "| dollars", dict(dol))
print("plain candidate rows: rr_log state hash", dict(rr), "steps from last rr hash to row: median", st.median(gap), "max", max(gap))
rrh=Counter()
for g in world.values():
    for y in g.get("rr_log",[]):
        for f in ("hash_before","hash_after"): rrh[(y.get("kind"),f,bool(y.get(f)))]+=1
print("rr_log hash fields:", sorted(rrh.items(), key=str))
for name,v in (("LH seconds on plain candidate rows",secs_trig),("LH seconds on plain hl1 rows where LH discarded",secs_disc),("LH seconds, all lh_log rows",secs_all)):
    v=np.array(v); print(name,"n",len(v),"mean %.3f p50 %.3f p90 %.3f p99 %.3f max %.3f"%(v.mean(),*np.percentile(v,[50,90,99]),v.max()))
# pricing
RATIO=1.0554833292456798; F=1.42; W=12
hh=lambda s: s*F/(W*3600)
sup={}
for r in rows: sup[r["key"]]=r["seconds"]
s=sum(r["seconds"] for r in plain)
print("\nPRICE superset games",len(sup),"sum s",round(sum(sup.values())),"h raw",round(hh(sum(sup.values())),2),"h x ratio",round(hh(sum(sup.values())*RATIO),2))
print("PRICE 1,245 sum s",round(s),"h raw",round(hh(s),2),"h x ratio",round(hh(s*RATIO),2))
for dig in (10,40,60): print(f"PRICE 1,245 x ratio + dig {dig} s/game:", round(hh(s*RATIO+dig*len(plain)),2))
order=[(8,"Boss"),(8,"Big"),(8,"Small"),(7,"Boss"),(7,"Big"),(7,"Small"),(6,"Boss"),(6,"Big"),(6,"Small"),(5,"Boss"),(5,"Big"),(5,"Small"),(4,"Boss"),(4,"Big"),(4,"Small")]
cells=defaultdict(list)
for r in plain: cells[(r["ante"],r["slot"])].append(r["seconds"])
cum=cum10=0
for cc in order:
    v=cells.get(cc,[])
    if not v: continue
    cum+=sum(v)*RATIO; cum10+=sum(v)*RATIO+10*len(v)
    print("PRICE cell",cc,len(v),"mean s",round(sum(v)/len(v),1),"cum h",round(hh(cum),2),"cum h +10s",round(hh(cum10),2))
nh=[r for r in plain if not (r["hook"] or r["roll"] or r["money"])]; nr=[r for r in plain if not (r["hook"] or r["roll"])]
print("PRICE minus hook/roll/Bull/Bootstraps",len(nh),round(hh(sum(r["seconds"] for r in nh)*RATIO),2),"| minus hook/roll",len(nr),round(hh(sum(r["seconds"] for r in nr)*RATIO),2))

# Acrobat / Dusk (read hands_left; LD acts only at hands_left == 1) on the 1,245, and preview vs executed total there
HL = {"j_acrobat", "j_dusk"}
hl = []
for r in plain:
    g = world[r["key"]]
    b = [b for b in g["blinds"] if b["ante"] == r["ante"] and b["entry_step"] <= r["step"] < b["end_step"]][0]
    if (board_keys(b["entry_board"]) | board_keys(b["end_board"])) & HL:
        hl.append(r)
c = Counter(("roll" if r["roll"] else "hook" if r["hook"] else "other",
             "equal" if r["total"] == r["best"] else "higher" if r["total"] > r["best"] else "lower") for r in hl)
print("\nAcrobat or Dusk on the trigger blind's entry or end board:", len(hl), "Ante 8 Boss:",
      sum((r["ante"], r["slot"]) == (8, "Boss") for r in hl), "executed total vs best_score:", sorted(c.items()))
