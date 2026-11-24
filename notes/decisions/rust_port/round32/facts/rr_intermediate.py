"""Count RR78 post-reroll shelves in the Round 32 sample: total, last-in-firing (= post-scripted exit), intermediate."""
import csv, gzip, json, sys, collections
root = '/home/lostcase/personal_projects/balatro_rl/archive/round29/out/'
rows = list(csv.DictReader(open(sys.argv[1]), delimiter='\t'))
want = collections.defaultdict(set)
for r in rows: want[r['archive_file']].add(int(r['deal']))
tot = last = inter = firings_rr = games = 0
by_ante = collections.Counter()
for f, deals in want.items():
    for line in gzip.open(root + f):
        g = json.loads(line); sd = g['row']['seed'] if 'seed' in g['row'] else None
        rr = g['rr_log']
        if not rr: 
            if sd in deals: games += 1
            continue
        if rr[0]['seed'] not in deals: continue
        games += 1
        c = collections.Counter((r['visit'], r['ante']) for r in rr if r['kind'] == 'reroll')
        for (v, a), k in c.items():
            tot += k; last += 1; inter += k - 1; firings_rr += 1; by_ante[a] += k - 1
print(dict(games_with_rr_or_counted=games, rr78_rerolls=tot, firings_with_rerolls=firings_rr, last_in_firing=last, intermediate=inter, intermediate_by_ante=dict(sorted(by_ante.items()))))
