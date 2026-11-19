"""Copy-joker facts from recorder files on disk (read-only, stdlib, one process). python3 -I copy_facts.py"""
import csv, gzip, json, glob, os, statistics as st
from collections import Counter, defaultdict
H = '/home/lostcase/personal_projects/balatro_rl'; D = H + '/data'; A = H + '/archive'
BP, BS = 'j_blueprint', 'j_brainstorm'; CP = (BP, BS)
op = lambda p: gzip.open(p, 'rt') if p.endswith('.gz') else open(p)
def rd(d, name):
    for p in (f'{d}/{name}.csv', f'{d}/{name}.csv.gz'):
        if os.path.exists(p): return list(csv.DictReader(op(p)))
    return []
band = lambda a: '1-3' if int(a) <= 3 else ('4-7' if int(a) <= 7 else '8')
def games_csv(d):
    by = defaultdict(lambda: {'events': [], 'hand_events': [], 'blinds': [], 'ao_log': []})
    for r in rd(d, 'runs'): by[r['seed']]['row'] = r
    for nm, key in (('events', 'events'), ('hand_events', 'hand_events'), ('blinds', 'blinds'), ('ao_firings', 'ao_log')):
        for r in rd(d, nm): by[r['seed']][key].append(r)
    return [g for g in by.values() if 'row' in g]
def games_ckpt(pat):
    out = {}
    for f in sorted(glob.glob(pat)):
        for line in gzip.open(f, 'rt'):
            r = json.loads(line); out[r['row']['seed']] = r          # dedupe by seed within (agent, arm)
    return list(out.values())
def keys_of(board):
    return [j['key'] for j in json.loads(board)] if board and ('j_blue' in board or 'j_brain' in board) else []
def stats(games):
    s = Counter(); hold_games = Counter()
    for g in games:
        s['n'] += 1; s['blinds'] += int(g['row']['blinds'])
        for e in g['events']:
            if e['key'] not in CP: continue
            k = 'BP' if e['key'] == BP else 'BS'; rule = e.get('rule') or 'net'
            if e['action'] == 'BuyCard': s[f'{k} buy {rule} {band(e["ante"])}'] += 1
            elif e['action'] == 'PickPackCard': s[f'{k} pick {rule} {band(e["ante"])}'] += 1
            elif e['action'] == 'SellJoker': s[f'{k} sell {rule}'] += 1
        for e in g['hand_events']:
            if e['key'] in CP and e['action'] == 'SellJoker': s[('BP' if e['key'] == BP else 'BS') + ' sell hand'] += 1
        held4 = set()
        for b in g['blinds']:
            if int(b['ante']) >= 4: s['entries4'] += 1
            ks = keys_of(b['entry_board'])
            for k, lab in ((BP, 'BP'), (BS, 'BS')):
                if k in ks:
                    s[f'{lab} held a{b["ante"]}'] += 1
                    if int(b['ante']) >= 4: held4.add(lab)
                    for i, kk in enumerate(ks):
                        if kk == k:
                            s[f'{lab} inst'] += 1; a3 = int(b['ante']) >= 3; s[f'{lab} inst a3+'] += a3
                            if lab == 'BP' and i == len(ks) - 1: s['BP rightmost'] += 1; s['BP rightmost a3+'] += a3
                            if lab == 'BS' and i == 0: s['BS leftmost'] += 1; s['BS leftmost a3+'] += a3
        for a in g['ao_log']:
            if int(a['ante']) >= 4:
                for lab, k in (('BP', BP), ('BS', BS)):
                    if k in a['board_after'].split() or any(t.split('/')[0] == k for t in a['board_after'].split()): held4.add(lab)
            for side in ('before', 'after'):
                for t in (a[f'copies_{side}'] or '').split():
                    k = t.split('@')[0]; lab = 'BP' if k == BP else 'BS'
                    s[f'AO {lab} {side} inst'] += 1; s[f'AO {lab} {side} nothing'] += t.endswith('->-')
                    if side == 'before': s[f'AO {lab} reason={a["reason"] or "-"} changed={a["changed"]}'] += 1
        for lab in held4: hold_games[lab] += 1
        if held4: hold_games['either'] += 1
    for k, v in hold_games.items(): s[f'games held4 {k}'] = v
    return s
SRC = []
P = D + '/jackdaw_0.2.3/shop_baseline'
for arm in ('ownshop', 'shopAO', 'shopLH2AO'): SRC += [('panel100000', arm, c, f'{P}/shop13c_s{c}+ov2+{arm}') for c in (1, 2, 3)]
for blk, arms in (('shop17_910000', ('shopAO', 'shopLH2AO')), ('shop19_970000', ('shopAO',)),
                  ('shop20_951000', ('shopLH2AO', 'shopLH2AOa4')), ('shop21_952000', ('shopLH2AOa4', 'shopLH2RAOa4'))):
    root = {'shop17_910000': 'shop17_confirm910000', 'shop19_970000': 'shop19_aov970000', 'shop20_951000': 'shop20_lh4_951000',
            'shop21_952000': 'shop21_rao_952000'}[blk]
    for arm in arms: SRC += [(blk, arm, c, f'{D}/{root}/shop_baseline/shop13c_s{c}+ov2+{arm}') for c in (1, 2, 3)]
for arm in ('RAO', 'RBAO'): SRC += [('shop22_961100', arm, c, f'{A}/shop22/stageA_games_A_961100/ckpt/shop13c_s{c}+ov2_{arm}_part*.jsonl.gz') for c in (1, 2, 3)]
F = D + '/shop19_fresh950000/shop_baseline'
for ag in ('shop19fa', 'shop19fb', 'shop19fc', 'shop19ra', 'shop19rb', 'shop19rc', 'shop18c', 'shop18d'):
    SRC += [('fresh950000', ag, c, f'{F}/{ag}_s{c}+ov2+shopAO') for c in (1, 2, 3)]
res = {}
for blk, arm, c, path in SRC:
    g = games_ckpt(path) if path.endswith('.gz') else games_csv(path)
    res[(blk, arm, c)] = stats(g)
json.dump({'|'.join(map(str, k)): v for k, v in res.items()}, open(os.path.dirname(os.path.abspath(__file__)) + '/copy_facts.json', 'w'), indent=0)
def g(s, k): return s.get(k, 0)
print('block arm copy | n blinds | BP net buys 1-3/4-7/8 R-buys picks net-sells | BS same | held4 games BP/BS/either '
      '| BP inst rightmost | BS inst leftmost | AO BP before->after copies-nothing | AO BS same')
for (blk, arm, c), s in res.items():
    row = []
    for lab in ('BP', 'BS'):
        nb = '/'.join(str(g(s, f'{lab} buy net {b}')) for b in ('1-3', '4-7', '8'))
        rb = sum(v for k, v in s.items() if k.startswith(f'{lab} buy RAO'))
        pk = sum(v for k, v in s.items() if k.startswith(f'{lab} pick'))
        row.append(f'{nb} R{rb} p{pk} s{g(s, f"{lab} sell net")}+h{g(s, f"{lab} sell hand")}')
    print(f'{blk} {arm} s{c} | {s["n"]} {s["blinds"]/s["n"]:.2f} | {row[0]} | {row[1]} | '
          f'{g(s,"games held4 BP")}/{g(s,"games held4 BS")}/{g(s,"games held4 either")} | {g(s,"BP inst")} {g(s,"BP rightmost")} | '
          f'{g(s,"BS inst")} {g(s,"BS leftmost")} | {g(s,"AO BP before nothing")}/{g(s,"AO BP before inst")}->{g(s,"AO BP after nothing")}/{g(s,"AO BP after inst")} | '
          f'{g(s,"AO BS before nothing")}/{g(s,"AO BS before inst")}->{g(s,"AO BS after nothing")}/{g(s,"AO BS after inst")}')
print('\nheld at blind entry by ante (entries), pooled per (block, arm):')
pool = defaultdict(Counter)
for (blk, arm, c), s in res.items(): pool[(blk, arm)].update(s)
for k, s in pool.items():
    print(k, 'BP', [g(s, f'BP held a{a}') for a in range(1, 9)], 'BS', [g(s, f'BS held a{a}') for a in range(1, 9)],
          'entries A4+', s['entries4'], 'n', s['n'])
print('\nAO reasons for firings with a copier (pooled all):')
tot = Counter()
for s in res.values(): tot.update({k: v for k, v in s.items() if 'reason=' in k})
for k, v in sorted(tot.items()): print(' ', k, v)
