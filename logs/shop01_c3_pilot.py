"""shop01 stage 1 pilot (firing rates only, never a verdict): ft01_s1@1M + C3 and + C on the 30 pilot seeds (offset 200000).
Usage: .balatro/bin/python logs/shop01_c3_pilot.py --workers 6 --out runs/shop01_c3_pilot"""
import argparse, json, sys, time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import scripted_shop as ss

def job(args):
    arm, seed = args
    from sb3_contrib import MaskablePPO
    from evaluate import make_env
    m = MaskablePPO.load(str(ROOT / "runs/ft01_s1/ckpt/ppo_1000000_steps.zip"), device="cpu")
    env = make_env(honest_menu=True, discard_menu=True, actions=640)
    ev, t0 = [], time.perf_counter()
    row = ss.play_seed(env, m, ss.ShopController(arm), seed, ev)
    row["seconds"] = time.perf_counter() - t0
    row["rules"] = dict(Counter(e["rule"] for e in ev))
    row["tarots"] = [e["key"] for e in ev if e["rule"] == "tarot_pick"]
    row["arm"] = arm
    return row

p = argparse.ArgumentParser(); p.add_argument("--workers", type=int, default=6); p.add_argument("--out", required=True); a = p.parse_args()
jobs = [(arm, ss.PILOT["offset"] + k) for arm in ("C3", "C") for k in range(ss.PILOT["seeds"])]
t0 = time.perf_counter()
with ProcessPoolExecutor(a.workers) as ex:
    rows = list(ex.map(job, jobs))
Path(a.out).mkdir(parents=True, exist_ok=True)
(Path(a.out) / "rows.json").write_text(json.dumps(rows, indent=1, default=str))
for arm in ("C3", "C"):
    r = [x for x in rows if x["arm"] == arm]; n = len(r)
    rules = Counter(); [rules.update(x["rules"]) for x in r]
    print(f"{arm}: games {n}, blinds {sum(x['blinds'] for x in r)/n:.2f}, wins {sum(x['won'] for x in r)}, s/game {sum(x['seconds'] for x in r)/n:.1f}, "
          f"arcana opened/game {rules['arcana']/n:.2f}, tarot picks/game {rules['tarot_pick']/n:.2f}, joker buys/game {(rules['buy']+rules['exception'])/n:.2f}, rules {dict(rules)}")
print("tarots picked:", Counter(t for x in rows for t in x["tarots"]).most_common())
print(f"wall {time.perf_counter()-t0:.0f} s")
