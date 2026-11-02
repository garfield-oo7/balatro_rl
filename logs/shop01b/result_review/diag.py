"""shop01b result review: per-ante behaviour of own shop (shop01b_sK, shop01_sK) vs C (arm C, = ft01_sK@1M+shopC).
Read-only on the repo. Usage: .balatro/bin/python /tmp/shop01b_result/diag.py
"""
import collections
import json
import statistics as st
from pathlib import Path

ROOT = Path('/home/lostcase/personal_projects/balatro_rl')
LOST = [100079, 100230, 100276, 100279]


def load(run, k):
    d = json.load(open(ROOT / f'runs/{run}_s{k}_panel/results.json'))
    arms = {a['arm']: a for a in d['results']}
    return arms


def by_seed(events):
    out = collections.defaultdict(list)
    for e in events:
        out[e['seed']].append(e)
    return out


def summarize(name, arm):
    rows = {r['seed']: r for r in arm['rows']}
    ev = by_seed(arm['events'])
    n = len(rows)
    blinds = st.mean(r['blinds'] for r in rows.values())
    deaths = collections.Counter(r['ante'] for r in rows.values())
    reach = {a: sum(1 for r in rows.values() if r['ante'] >= a) for a in range(1, 9)}
    acts = collections.defaultdict(collections.Counter)  # ante -> action -> count
    sell_keys = collections.Counter()
    sell_ante = collections.Counter()
    sell_followed_by_buy = 0
    sell_total = 0
    sell_then_leave = 0
    sell_dollars = []
    buys_after_sell_cost = []
    sells_per_game = collections.Counter()
    for s, es in ev.items():
        for i, e in enumerate(es):
            acts[e['ante']][e['action']] += 1
            if e['action'] == 'SellJoker':
                sell_total += 1
                sell_keys[e['key']] += 1
                sell_ante[e['ante']] += 1
                sell_dollars.append(e['dollars'])
                sells_per_game[s] += 1
                # look at the rest of the visit: until NextRound
                j = i + 1
                bought = False
                while j < len(es) and es[j]['action'] != 'NextRound':
                    if es[j]['action'] in ('BuyCard', 'PickPackCard') and es[j]['set'] == 'Joker':
                        bought = True
                        buys_after_sell_cost.append(es[j]['cost'])
                        break
                    j += 1
                if bought:
                    sell_followed_by_buy += 1
                else:
                    sell_then_leave += 1
    # jokers at ante-4 death, five-joker share
    a4 = [r['n_jokers_at_end'] for r in rows.values() if r['ante'] == 4]
    five = sum(1 for r in rows.values() if r['n_jokers_at_end'] >= 5) / n
    # dollars at shop entry per ante: from visits list
    dollars = collections.defaultdict(list)
    for r in rows.values():
        for v in r['visits']:
            dollars[v['ante']].append(v['dollars_in'])
    # buy counts by set per ante
    joker_buys = collections.Counter()
    for s, es in ev.items():
        for e in es:
            if e['action'] in ('BuyCard', 'PickPackCard') and e['set'] == 'Joker':
                joker_buys[e['ante']] += 1
    print(f'--- {name}: n {n}, blinds {blinds:.2f}')
    print('  deaths by ante      ', [deaths.get(a, 0) for a in range(1, 10)])
    print('  reach ante          ', [reach[a] for a in range(1, 9)])
    print('  BuyCard by ante     ', [acts[a]['BuyCard'] for a in range(1, 9)])
    print('  joker buys+picks    ', [joker_buys[a] for a in range(1, 9)])
    print('  SellJoker by ante   ', [acts[a]['SellJoker'] for a in range(1, 9)])
    print('  Reroll by ante      ', [acts[a]['Reroll'] for a in range(1, 9)])
    print('  NextRound by ante   ', [acts[a]['NextRound'] for a in range(1, 9)])
    print('  UseConsumable by ante', [acts[a]['UseConsumable'] for a in range(1, 9)])
    print('  mean $ at shop entry', {a: round(st.mean(dollars[a]), 1) for a in range(1, 8) if dollars[a]})
    print(f'  jokers at Ante-4 death {st.mean(a4):.2f} (n {len(a4)}); games ending with >=5 jokers {five:.2f}')
    print(f'  sells {sell_total}: followed by joker buy in same visit {sell_followed_by_buy}, not {sell_then_leave}; '
          f'games with >=1 sell {len(sells_per_game)}, mean sells/game {sell_total/n:.2f}; '
          f'sells/game among sellers {st.mean(sells_per_game.values()) if sells_per_game else 0:.2f}')
    print('  sell $ at sell time: median', st.median(sell_dollars) if sell_dollars else None)
    print('  top sold keys', sell_keys.most_common(12))
    return dict(rows=rows, ev=ev, deaths=deaths, reach=reach, acts=acts, sells=sell_total)


def trace(seed, arms, labels):
    print(f'\n===== seed {seed}')
    for lab, arm in zip(labels, arms):
        rows = {r['seed']: r for r in arm['rows']}
        r = rows[seed]
        es = [e for e in arm['events'] if e['seed'] == seed]
        print(f'  [{lab}] blinds {r["blinds"]} ante {r["ante"]} won {r["won"]} jokers_end {r["jokers_at_end"]} $ {r["dollars_at_shops"]}')
        line = []
        for e in es:
            if e['action'] in ('BuyCard', 'SellJoker', 'PickPackCard', 'UseConsumable'):
                line.append(f"A{e['ante']} {e['action'][:4]} {e['key']}({e['cost']}${e['dollars']})")
            elif e['action'] == 'Reroll':
                line.append(f"A{e['ante']} RR")
            elif e['action'] == 'SkipPack':
                line.append(f"A{e['ante']} Skip")
        print('     ', ' | '.join(line))


if __name__ == '__main__':
    allres = {}
    for k in (1, 2, 3):
        b = load('shop01b', k)
        o = load('shop01', k)
        print(f'\n################ seed {k}')
        allres[('b', k)] = summarize(f'shop01b_s{k} own', b['A'])
        allres[('o', k)] = summarize(f'shop01_s{k} own', o['A'])
        allres[('c', k)] = summarize(f'ft01_s{k}+C (arm C)', b['C'])
        for seed in LOST:
            trace(seed, [b['A'], b['C']], [f'shop01b_s{k} own', f'C s{k}'])
