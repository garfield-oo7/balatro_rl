import json, sys
for path in sys.argv[1:]:
    steps = 0; at = None; tot = dict(games=0, nudged=0, opens=0, agent=0, soul=0, bh=0, soul_ill=0)
    for line in open(path):
        e = json.loads(line)
        if e.get("event") != "episode_end": continue
        steps += e["policy_steps"]; tot["games"] += 1
        if e["nudged"]: tot["nudged"] += 1; tot["opens"] += e["nudge_opens"]; tot["agent"] += e["agent_opened_spectral"]
        tot["soul"] += e["soul"]; tot["bh"] += e["black_hole"]; tot["soul_ill"] += e["soul_illegal"]
        if at is None and steps >= 250000: at = dict(tot)
    for name, t in (("250k", at), ("all", tot)):
        if t: print(path.split("/")[-2], name, t, "opens/nudged=%.3f" % (t["opens"] / max(t["nudged"], 1)))
