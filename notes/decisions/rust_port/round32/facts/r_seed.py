"""Opus plan r2 probe, copied into facts: R evaluate on raw vs sanitized Round 24 snapshots (bare Game), recorded seed vs seed+7; sellable from SellCard(area=jokers)."""
import gzip, json, glob, sys, collections, time
sys.path.insert(0, sys.argv[1])
import replacement_rule as rr, round24_clear as rc, public_view as pv
rs = rc.rs
c = collections.Counter(); first=True; t0=time.time()
def run(d0, deal, visit):
    g = rs.game_from_dict(d0); d = g.to_dict()
    sells = [a for a in g.legal_actions() if type(a).__name__ == 'SellCard']
    global first
    if False: print([ (a, [x for x in dir(a) if not x.startswith('_')]) for a in sells[:2]]); first=False
    sellable = sorted({int(a.card_index) for a in sells if a.area == 'jokers'})
    fr = rr.evaluate(d, sellable=sellable, hidden=pv.gate_j(g), owns_stone=pv.owns_stone(g, list(g.hand)), deal=deal, visit=visit)
    return fr, sellable
for f in sorted(glob.glob('/home/lostcase/personal_projects/balatro_rl/archive/round24/replay_c2/exits/*.json.gz'))[:15]:
    D = json.load(gzip.open(f))
    for ex in D['exits']:
        deal, visit = int(D['deal']), int(ex['visit'])
        a, sa = run(ex['snapshot'], deal, visit)
        s = rc.sanitize(ex['snapshot'], "R32R")
        b, sb = run(s, deal, visit); x, _ = run(s, deal + 7, visit)
        key = lambda fr: (fr.outcome, fr.row.get('sell_key'), fr.row.get('buy_key'), fr.row.get('passing'), [round(p['mean_new'],6) for p in fr.pairs if 'mean_new' in p])
        c['states'] += 1; c['sellable_raw'] += len(sa); c['pairs_legal'] += int(a.row['pairs_legal'] or 0)
        c['scored'] += bool(a.row['current_attempt']); c['raw==san'] += key(a) == key(b); c['san==seed+7'] += key(b) == key(x)
        c['out_'+a.outcome] += 1; c['swap_raw'] += a.outcome == 'swap'; c['swap_seed7'] += x.outcome == 'swap'
        c['choice_differs_seed7'] += (a.row.get('buy_sid'), a.row.get('sell_sid')) != (x.row.get('buy_sid'), x.row.get('sell_sid'))
print(dict(c), round(time.time()-t0,1))
