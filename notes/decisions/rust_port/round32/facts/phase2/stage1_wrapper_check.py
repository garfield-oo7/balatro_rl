"""Stage 1 development probe (Round 24 states only, A3 item 1 firewall).

    python stage1_wrapper_check.py LO HI   (from the worktree root; Round 24 copy-2 exit files LO..HI)

The bare-Game adapter against the wrapper's own recorded R result: each Round 24 exit ran R once through the
RunWrapper (`replacement_rule.fire`) and recorded `r_outcome`, `r_choice` and, for a swap, `r_row.sale_hash` and
`buy_hash` (the engine hashes after the two live legs). Here `round32_rr_bare.fire(exact_history=True)` (exact history,
the recorded deal and visit; `run(policy=None, limit=1)` before code review r1) runs on the raw snapshot; the outcome, the chosen pair and the two post-step hashes must
match. Prints counts only.
"""
import sys, gzip, json, glob, collections, copy, time
sys.path.insert(0, 'scripts')
import round32_rr_bare as rb
from jackdaw.core.game import Game, _from_json
fs = sorted(glob.glob('/home/lostcase/personal_projects/balatro_rl/archive/round24/replay_c2/exits/*.json.gz'))
lo, hi = int(sys.argv[1]), int(sys.argv[2])
c, bad, t0 = collections.Counter(), [], time.time()
for f in fs[lo:hi]:
    D = json.load(gzip.open(f)); deal = int(D['deal'])
    for ex in D['exits']:
        g = Game.from_dict(_from_json(copy.deepcopy(ex['snapshot'])))
        fr = rb.fire(g, deal, int(ex['visit']), exact_history=True)
        e = fr.evals[0]
        c['exits'] += 1
        c['outcome_equal'] += e['outcome'] == ex['r_outcome']
        if ex['r_outcome'] == 'swap':
            c['swaps'] += 1
            want = [ex['r_choice']['sell_sid'], ex['r_choice']['buy_sid']]
            ok_pair = e['chosen'] == want
            ok_hash = list(fr.hashes[:2]) == [ex['r_row']['sale_hash'], ex['r_row']['buy_hash']]
            c['swap_pair_equal'] += ok_pair; c['swap_hashes_equal'] += ok_hash
            if not (ok_pair and ok_hash): bad.append((deal, ex['visit'], 'swap', ok_pair, ok_hash))
        if e['outcome'] != ex['r_outcome']:
            bad.append((deal, ex['visit'], e['outcome'], ex['r_outcome']))
print(dict(c), round(time.time() - t0, 1)); print('differences', bad)
