"""Builder A diagnostic: the shop states of a native game (diag_native.py pickle) against 42404f6's records, pool cards
keyed by sort_id (the deck is reshuffled before the next blind), playing-card costs left out. Usage: cmp_native.py TAG SEED [N]"""
import pickle, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "scripts"), str(Path(__file__).resolve().parent)]
import s3_records as R
from diag_native import diff
tag, seed = sys.argv[1], int(sys.argv[2])
snaps=[d for k,d in pickle.load(open(f"/tmp/jru/native_{tag}_{seed}.pkl","rb")) if k=="decision" and d["phase"]=="shop"]
g=R.GameRecords(R.VISITS/tag/f"s{seed}.jsonl.gz")
rec=[r for r in g.recs if r["kind"]=="decision"]
POOL=("deck","hand","discard")
def norm(d):
    d=dict(d); a=dict(d["areas"])
    pool=sorted((c for x in POOL for c in a.get(x,[])), key=lambda c:c["sort_id"])
    pool=[{k:v for k,v in c.items() if k!="costs"} for c in pool]
    for x in POOL: a.pop(x,None)
    a["pool"]=pool; d["areas"]=a
    return d
for i,(r,d) in enumerate(zip(rec,snaps)):
    py=norm(R.native(R.canon.from_json_compatible(r["snap"]), r["sids"])); rs=norm(d)
    dd=[x for x in diff(py,rs) if "/played_this_ante" not in x]
    print(f"#{i} step {r['step']} dollars py={py['game']['dollars']} rs={rs['game']['dollars']}: {len(dd)} differ", flush=True)
    for x in dd[:int(sys.argv[3]) if len(sys.argv)>3 else 12]: print("   ",x[:220])
