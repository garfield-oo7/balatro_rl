"""Round 25 facts S1-S4 and H1-H2 from Round 24's saved rule-R shop exits (no engine calls, stdlib + numpy).
Usage: python exit_facts.py RUN_DIR   (RUN_DIR = jobs/round24/run, holding replay_{952000,c2,c3}, analysis_{952000,c2,c3})
S: what each Antes 4-6 exit had (money, spare money above the $25 interest cap, reroll cost, packs, voucher, slots).
H: the engine's fixed-policy clear rate of the observed board (Round 24 bank A) against the real outcome under LH."""
import gzip, json, os, sys
from collections import Counter, defaultdict
import numpy as np
run = sys.argv[1]
COPIES = [(1, 'replay_952000', 'analysis_952000'), (2, 'replay_c2', 'analysis_c2'), (3, 'replay_c3', 'analysis_c3')]
RES = ('bl_water', 'bl_needle', 'bl_wall')
def q(xs, ps=(.25, .5, .75)):
    return '/'.join(f'{np.quantile(xs, p):.0f}' for p in ps) if len(xs) else '-'
def cost(item):
    c = item.get('costs') or {}
    return c.get('buy', c.get('cost')) if isinstance(c, dict) else None
blinds, exits, scored = {}, {}, {}
for c, rp, an in COPIES:
    p = os.path.join(run, rp, 'results.json')
    data = json.load(open(p)) if os.path.exists(p) else json.load(gzip.open(p + '.gz'))
    for x in data['results']:
        for b in x['blinds']:
            blinds[(c, int(b['seed']), int(b['blind_no']))] = b
    for f in sorted(os.listdir(os.path.join(run, rp, 'exits'))):
        d = json.load(gzip.open(os.path.join(run, rp, 'exits', f)))
        for e in d['exits']:
            exits[(c, int(e['deal']), int(e['blinds_done']) + 1)] = e
    for line in open(os.path.join(run, an, 'exits.jsonl')):
        r = json.loads(line); scored[(c, r['deal'], r['blinds_done'] + 1)] = r
print(f'exits {len(exits)}, scored {len(scored)}, blinds {len(blinds)}')
first = next(iter(exits.values()))['snapshot']['areas']['shop_booster'][0]
print('cost field probe:', first.get('costs'))
# ---- S: shop state at each exit, joined to the next blind
rows = []
for k, e in exits.items():
    b = blinds.get(k); s = e['snapshot']
    if b is None or not 4 <= int(b['ante']) <= 6:
        continue
    g, a, cr = s['game'], s['areas'], s['current_round']
    rows.append(dict(copy=k[0], deal=k[1], bn=k[2], ante=int(b['ante']), slot=b['slot'], key=b['blind_key'],
        won=b['outcome'] == 'beaten', dollars=int(g['dollars']), reroll=int(cr.get('reroll_cost') or 0),
        free_slots=int(g['joker_slots']) - len(a['jokers']), n_offers=len(a['shop_jokers']),
        boosters=[x['center'] for x in a['shop_booster']], bcost=[cost(x) for x in a['shop_booster']],
        voucher=[x['center'] for x in a['shop_vouchers']], vcost=[cost(x) for x in a['shop_vouchers']],
        consum=len(a['consumables']), cslots=int(g['consumable_slots']), rerolled=int(cr.get('reroll_cost_increase') or 0),
        r_outcome=e.get('r_outcome')))
print(f'\nS1. Antes 4-6 exits joined to the next blind: {len(rows)}')
def grp(name, f):
    xs = [r for r in rows if f(r)]
    if not xs: return
    d = [r['dollars'] for r in xs]; spare = [max(r['dollars'] - 25, 0) for r in xs]
    rr = [r['reroll'] for r in xs]
    # rerolls affordable from the spare (escalating +1 per reroll from the current reroll cost)
    def nre(sp, c0):
        n = 0
        while sp >= c0 + n: sp -= c0 + n; n += 1
        return n
    nr = [nre(max(r['dollars'] - 25, 0), max(r['reroll'], 1)) for r in xs]
    print(f"  {name}: n={len(xs)} | $ q25/med/q75 {q(d)} | spare above $25 {q(spare)} | reroll cost {q(rr)} | "
          f"rerolls the spare buys {q(nr)} (0: {np.mean([n == 0 for n in nr]):.2f}) | free joker slot {np.mean([r['free_slots'] > 0 for r in xs]):.2f} | "
          f"consumable slot free {np.mean([r['consum'] < r['cslots'] for r in xs]):.2f} | agent rerolled this visit {np.mean([r['rerolled'] > 0 for r in xs]):.2f}")
for a in (4, 5, 6):
    grp(f'ante {a} all', lambda r, a=a: r['ante'] == a)
grp('before a resource boss, lost', lambda r: r['key'] in RES and not r['won'])
grp('before a resource boss, beaten', lambda r: r['key'] in RES and r['won'])
grp('before any blind lost', lambda r: not r['won'])
print('\nS2. Packs and vouchers on offer at Antes 4-6 exits (still in the shop at exit, i.e. not bought)')
bk = Counter(); vk = Counter(); bc = []; vc = []
for r in rows:
    for x, c in zip(r['boosters'], r['bcost']): bk[x.rsplit('_', 1)[0] if x[-1].isdigit() else x] += 1; bc.append(c)
    for x, c in zip(r['voucher'], r['vcost']): vk[x] += 1; vc.append(c)
print('  boosters per exit', np.mean([len(r['boosters']) for r in rows]).round(2), dict(bk.most_common(12)))
print('  booster cost', Counter(bc).most_common(6))
print('  voucher present', np.mean([len(r['voucher']) > 0 for r in rows]).round(2), 'cost', Counter(vc).most_common(4))
print('  voucher keys', dict(vk.most_common(32)))
aff = [r for r in rows if r['voucher'] and r['vcost'][0] is not None and r['dollars'] - r['vcost'][0] >= 25]
print(f'  exits where the voucher is affordable keeping $25: {len(aff)} of {len(rows)}')
# ---- H: fixed-policy clear rate of the observed board vs the LH outcome
def p_obs(r):
    o = ((r or {}).get('conf', {}).get('A', {}) or {}).get('observed')
    return None if not o else float(np.mean([ch == '1' for ch in o['flags']]))
print('\nH1. Calibration: fixed-policy clear rate p of the observed board (bank A, 256 draws) vs the real LH outcome, Antes 4-6')
bins = [(0, .05), (.05, .25), (.25, .5), (.5, .75), (.75, .95), (.95, 1.01)]
def cal(name, f):
    xs = []
    for k, e in exits.items():
        b = blinds.get(k)
        if b is None or not 4 <= int(b['ante']) <= 6 or not f(b): continue
        p = p_obs(scored.get(k))
        if p is None: continue
        xs.append((p, b['outcome'] == 'beaten'))
    if not xs: return
    P = np.array([p for p, _ in xs]); Y = np.array([y for _, y in xs], float)
    print(f'  {name}: n={len(xs)}, cleared {Y.mean():.3f}, mean p {P.mean():.3f}; expected losses sum(1-p) {np.sum(1-P):.0f} vs real {np.sum(1-Y):.0f}')
    for lo, hi in bins:
        m = (P >= lo) & (P < hi)
        if m.sum(): print(f'     p in [{lo:.2f},{min(hi,1):.2f}): n={m.sum()} mean p {P[m].mean():.3f} LH cleared {Y[m].mean():.3f}')
cal('Small', lambda b: b['slot'] == 'Small')
cal('Big', lambda b: b['slot'] == 'Big')
cal('Boss resource (Water, Needle, Wall)', lambda b: b['slot'] == 'Boss' and b['blind_key'] in RES)
for kk in RES: cal(f'  {kk}', lambda b, kk=kk: b['blind_key'] == kk)
cal('Boss other (face-down bosses included: their previews see hidden cards)', lambda b: b['slot'] == 'Boss' and b['blind_key'] not in RES)
