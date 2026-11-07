"""Recount games that end with no jokers (row 136 / entry 42: 16 for shop02_s2 vs 6 for shop01b_s2). Read-only."""
import json, sys, collections
for path in ('runs/shop02_s2_panel/results.json', 'runs/shop01b_s2_panel/results.json', 'runs/shop02_s1_panel/results.json', 'runs/shop02_s3_panel/results.json'):
    try: d = json.load(open(path))
    except Exception as e: print(path, 'ERR', e); continue
    if isinstance(d, dict):
        print(path, 'top keys', list(d.keys())[:8])
        games = None
        for k, v in d.items():
            if isinstance(v, list) and v and isinstance(v[0], dict): games = (k, v); break
            if isinstance(v, dict):
                for k2, v2 in v.items():
                    if isinstance(v2, list) and v2 and isinstance(v2[0], dict): games = (k + '/' + k2, v2); break
            if games: break
        if not games: print('  no game list found'); continue
        k, rows = games
        print('  list', k, 'n', len(rows), 'row keys', sorted(rows[0].keys())[:40])
        zero = [r for r in rows if (r.get('jokers_at_end') == 0 or r.get('n_jokers_end') == 0 or r.get('jokers_end') in (0, []))]
        print('  games ending with 0 jokers:', len(zero), 'at ante>=4:', sum(1 for r in zero if (r.get('ante') or r.get('ante_reached') or 0) >= 4))
        if zero[:3]: print('  sample', {kk: zero[0][kk] for kk in list(zero[0].keys())[:12]})
