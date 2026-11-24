"""Probe: R's `evaluate` on sanitized Round 24 shop-exit snapshots, from a bare Game (no env)."""
import gzip, json, glob, sys, time, collections
sys.path.insert(0, sys.argv[1])
import replacement_rule as rr, round24_clear as rc
rs = rc.rs
out = collections.Counter(); n = 0; t0 = time.time(); errs = []
for f in sorted(glob.glob('/home/lostcase/personal_projects/balatro_rl/archive/round24/replay_c2/exits/*.json.gz'))[:15]:
    D = json.load(gzip.open(f))
    for ex in D['exits']:
        s = rc.sanitize(ex['snapshot'], "R32R")
        g = rs.game_from_dict(s)
        d = g.to_dict()
        sellable = sorted({int(a.card_index) for a in g.legal_actions() if type(a).__name__ == 'SellCard' and a.area == 'jokers'})
        try:
            fr = rr.evaluate(d, sellable=sellable, hidden=False, owns_stone=False, deal=int(D['deal']), visit=int(ex['visit']))
            out[fr.outcome] += 1
        except Exception as e:
            errs.append(repr(e)[:200])
        n += 1
print(dict(states=n, outcomes=dict(out), errors=len(errs), first_errors=errs[:3], secs=round(time.time()-t0, 1)))
