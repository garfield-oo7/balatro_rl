"""Per-copy network buys of Blueprint/Brainstorm (AO arm), sd between copies. python3 -I sizing.py (needs copy_facts.json)"""
import csv, json, statistics as st
from collections import Counter
D = '/home/lostcase/personal_projects/balatro_rl/data'
J = json.load(open('copy_facts.json'))
def buys(path):
    c = Counter()
    for e in csv.DictReader(open(path + '/events.csv')):
        if e['action'] == 'BuyCard' and e['key'] in ('j_blueprint', 'j_brainstorm') and not e['rule']:
            a = int(e['ante']); k = 'BP' if e['key'] == 'j_blueprint' else 'BS'
            if a >= 3: c[k + '38'] += 1
            if 4 <= a <= 7: c[k + '47'] += 1
    return c
rows = []
for ag in ('shop19fa', 'shop19fb', 'shop19fc', 'shop19ra', 'shop19rb', 'shop19rc', 'shop18c', 'shop18d', 'shop13c'):
    for c in (1, 2, 3):
        if ag == 'shop13c': p, key = f'{D}/shop19_aov970000/shop_baseline/shop13c_s{c}+ov2+shopAO', f'shop19_970000|shopAO|{c}'
        else: p, key = f'{D}/shop19_fresh950000/shop_baseline/{ag}_s{c}+ov2+shopAO', f'fresh950000|{ag}|{c}'
        b = buys(p); s = J[key]
        r = dict(copy=f'{ag}_s{c}', n=s['n'], blinds=s['blinds'] / s['n'], **{k: b[k] for k in ('BP38', 'BS38', 'BP47', 'BS47')},
                 held=s.get('games held4 either', 0))
        r['any38'] = r['BP38'] + r['BS38']; r['any47'] = r['BP47'] + r['BS47']; rows.append(r)
        print(' | '.join(f'{v:.2f}' if isinstance(v, float) else str(v) for v in r.values()))
for lab, sel in (('9 F copies (fa,fb,fc)', lambda r: r['copy'][:8] in ('shop19fa', 'shop19fb', 'shop19fc')),
                 ('9 R copies (ra,rb,rc)', lambda r: r['copy'][:8] in ('shop19ra', 'shop19rb', 'shop19rc')),
                 ('all 18 shop19', lambda r: r['copy'].startswith('shop19')),
                 ('3 shop13c finals (970000)', lambda r: r['copy'].startswith('shop13c'))):
    g = [r for r in rows if sel(r)]
    for k in ('any38', 'any47', 'BS47', 'BP47', 'held'):
        v = [r[k] / r['n'] * 1000 for r in g]
        print(f'{lab} {k}: mean {st.mean(v):.1f} sd {st.stdev(v):.1f} per 1000 games (min {min(v):.0f} max {max(v):.0f})')
