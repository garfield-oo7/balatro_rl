"""Extra checks for copy_jokers.md (read-only, stdlib). python3 -I extras.py"""
import csv, glob, gzip, json, statistics as st
from collections import Counter, defaultdict
D = '/home/lostcase/personal_projects/balatro_rl/data'; S21 = D + '/shop21_rao_952000/shop_baseline'
CP = ('j_blueprint', 'j_brainstorm')
# (a) fate of R-bought copiers; AO step vs R step; AO copies-nothing for R-bought BPs (join on seed, visit)
fate = Counter(); order = Counter(); rbp = Counter()
for d in sorted(glob.glob(S21 + '/*LH2RAOa4')):
    for r in csv.DictReader(open(d + '/rao_track.csv')):
        if r['bought_key'] in CP:
            fate[(r['bought_key'], r['removed_by'] or 'kept_to_end', int(r['removed_blinds_done'] or r['end_blinds_done']) - int(r['blinds_done']))] += 1
    ao = {(r['seed'], r['visit']): r for r in csv.DictReader(open(d + '/ao_firings.csv'))}
    for r in csv.DictReader(open(d + '/rao_log.csv')):
        if r['outcome'] == 'swap' and r['buy_key'] == 'j_blueprint':
            a = ao.get((r['seed'], r['visit'])); order['AO after R' if a and int(a['step']) > int(r['step']) else 'other'] += 1
            if a:
                rbp['before nothing'] += 'j_blueprint@' in a['copies_before'] and any(t.startswith('j_blueprint@') and t.endswith('->-') for t in a['copies_before'].split())
                rbp['after nothing'] += any(t.startswith('j_blueprint@') and t.endswith('->-') for t in a['copies_after'].split())
                rbp['n'] += 1
print('(a) R-bought fate (key, removed_by, blinds held):', sorted(fate.items()))
print('    AO vs R step at R BP buys:', dict(order), ' AO copies-nothing at those exits:', dict(rbp))
# (b) distinct games behind position counts, panel ownshop and AO, Ante 3+ blind entries
for arm in ('ownshop', 'shopAO'):
    g = defaultdict(set)
    for c in (1, 2, 3):
        for b in csv.DictReader(open(f'{D}/jackdaw_0.2.3/shop_baseline/shop13c_s{c}+ov2+{arm}/blinds.csv')):
            if int(b['ante']) < 3 or 'j_b' not in b['entry_board']: continue
            ks = [j['key'] for j in json.loads(b['entry_board'])]
            if 'j_blueprint' in ks: g['BP'].add((c, b['seed']))
            if ks and ks[-1] == 'j_blueprint': g['BP right'].add((c, b['seed']))
            if 'j_brainstorm' in ks: g['BS'].add((c, b['seed']))
            if ks and ks[0] == 'j_brainstorm': g['BS left'].add((c, b['seed']))
    print(f'(b) panel {arm} distinct (copy, deal) games, Ante 3+ entries:', {k: len(v) for k, v in g.items()},
          'BP-right copies', sorted({c for c, _ in g['BP right']}))
# (c) sizing: per copy, net copier buys A4-7 per 1,000 games and per 1,000 (A4-7 visits + rerolls); sd split by parent K
F = D + '/shop19_fresh950000/shop_baseline'
rows = []
for ag in ('shop19fa', 'shop19fb', 'shop19fc', 'shop19ra', 'shop19rb', 'shop19rc'):
    for k in (1, 2, 3):
        p = f'{F}/{ag}_s{k}+ov2+shopAO'
        b = sum(1 for e in csv.DictReader(open(p + '/events.csv')) if e['action'] == 'BuyCard' and e['key'] in CP and not e['rule'] and 4 <= int(e['ante']) <= 7)
        v = [r for r in csv.DictReader(open(p + '/visits.csv')) if 4 <= int(r['ante']) <= 7]
        rolls = len(v) + sum(int(r['rerolls']) for r in v)
        rows.append(dict(ag=ag, k=k, b=b, per_game=b, per_roll=1000 * b / rolls, rolls=rolls))
for lab in ('per_game', 'per_roll'):
    for grp, sel in (('F', lambda r: r['ag'][6] == 'f'), ('all18', lambda r: True)):
        g = [r for r in rows if sel(r)]; x = [r[lab] for r in g]
        par = {k: [r[lab] for r in g if r['k'] == k] for k in (1, 2, 3)}
        within = st.mean(st.variance(v) for v in par.values()) ** .5
        between = st.stdev([st.mean(v) for v in par.values()])
        print(f'(c) {grp} {lab}: mean {st.mean(x):.2f} sd {st.stdev(x):.2f}; parent means',
              {k: round(st.mean(v), 2) for k, v in par.items()}, f'sd within parent {within:.2f}, sd of parent means {between:.2f}')
m = st.mean(r['b'] for r in rows); print(f'(c) Poisson floor for per_game: sqrt(mean count {m:.1f}) = {m ** .5:.2f};',
      'mean A4-7 rolls per 1,000 games', round(st.mean(r['rolls'] for r in rows)))
# (d) OH rows naming a copier (owner-habits rule); events with a rule tag on a copier
oh = Counter()
for f in glob.glob(D + '/jackdaw_0.2.3/shop_baseline/shop13c_*/oh_log.csv'):
    for r in csv.DictReader(open(f)):
        if r['key'] in CP or r['sold_key'] in CP: oh[(f.split('+')[-1].split('/')[0], r['kind'], r['key'], r['sold_key'], r['how'])] += 1
print('(d) OH rows with a copier:', sorted(oh.items()))
