"""shop04s training Spectral readout from <run>/spectral_layer.jsonl (episode_end lines only; episodes in flight at the end
are not counted). Usage: python3 -I exposure_check.py <run>/spectral_layer.jsonl ...
'250k' = totals up to and including the first episode whose cumulative completed policy steps reach 250,000 (an
approximation of the 250k checkpoint, not an exact snapshot). Nudge opens per nudged game use nudged games only;
agent-opened Spectral packs and the agent's picks are counted over ALL games, with nudged / unnudged subtotals.
(Fix of Sol results r1: the first version counted agent opens in nudged games only.)"""
import json, sys, collections
for path in sys.argv[1:]:
    steps = 0; at = None
    t = dict(games=0, nudged=0, opens=0, agent_all=0, agent_nudged=0, agent_unnudged=0, soul=0, bh=0, soul_ill=0, bh_ill=0)
    picks = collections.Counter()
    for line in open(path):
        e = json.loads(line)
        if e.get("event") != "episode_end": continue
        steps += e["policy_steps"]; t["games"] += 1
        a = e["agent_opened_spectral"]; t["agent_all"] += a
        if e["nudged"]:
            t["nudged"] += 1; t["opens"] += e["nudge_opens"]; t["agent_nudged"] += a
        else:
            t["agent_unnudged"] += a
        t["soul"] += e["soul"]; t["bh"] += e["black_hole"]; t["soul_ill"] += e["soul_illegal"]; t["bh_ill"] += e["black_hole_illegal"]
        for k, v in (e.get("agent_picks") or {}).items(): picks[k] += v
        if at is None and steps >= 250000: at = dict(t)
    run = path.split("/")[-2]
    for name, x in (("250k", at), ("all", t)):
        if x: print(run, name, x, "nudge opens per nudged game %.3f" % (x["opens"] / max(x["nudged"], 1)))
    print(run, "agent picks in Spectral packs (all games, by card):", dict(sorted(picks.items(), key=lambda kv: -kv[1])))
