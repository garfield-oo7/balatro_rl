"""Probe: AO v1's order applied on a bare jackdaw Game (no env), from Round 24 shop-exit snapshots (sanitized)."""
import gzip, json, glob, sys
sys.path.insert(0, sys.argv[1])
import joker_order_rule as jor, round24_clear as rc, rust_shop_state as rs3
import rust_scripted_shop as rss
rs = rc.rs
n = ok = changed = noop = skipped = 0
for f in sorted(glob.glob('/home/lostcase/personal_projects/balatro_rl/archive/round24/replay_c2/exits/*.json.gz'))[:40]:
    D = json.load(gzip.open(f))
    for ex in D['exits']:
        d = None
        for k in ('snapshot', 'board', 'd', 'state'):
            if isinstance(ex, dict) and k in ex: d = ex[k]; break
        if d is None: d = ex if isinstance(ex, dict) and 'areas' in ex else None
        if d is None: skipped += 1; continue
        try: s = rc.sanitize(d, "R32AO")
        except rc.Unsupported: skipped += 1; continue
        ctx = jor.board_ctx(s); board = [jor.classify(c, ctx) for c in s['areas']['jokers']]
        n += 1
        reason = jor.noop_reason(board)
        if reason: noop += 1; continue
        ch = jor.target(board); plan = [("L", i) for i in jor.swap_plan(ch.perm)]
        g = rs.game_from_dict(s)
        for _, i in plan:
            acts = [a for a in g.legal_actions() if type(a).__name__ == 'SwapJokersLeft' and getattr(a, 'idx', None) == i]
            if len(acts) != 1:
                cand = [ (type(a).__name__, vars(a) if hasattr(a,'__dict__') else repr(a)) for a in g.legal_actions() if 'Swap' in type(a).__name__][:4]
                print('NO ACTION', f, i, cand); raise SystemExit
            g.step(acts[0])
        final = [int(c['sort_id']) for c in g.to_dict()['areas']['jokers']]
        want = [board[i].sid for i in ch.perm]
        ok += final == want; changed += final != [j.sid for j in board]
print(dict(states=n, noop=noop, reordered_ok=ok, changed=changed, skipped=skipped))
