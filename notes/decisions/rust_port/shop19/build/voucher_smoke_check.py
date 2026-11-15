"""shop19 AOV smoke readout (voucher_smoke.sh): old-tree AO vs new-tree AO (existing arm unchanged, every stream),
AO vs AOV per game (identical when the rule never fires; shop events identical up to the first redemption), the
whitelisted keys offered / redeemed, the validity counts and the exposure per game.

    python voucher_smoke_check.py OLD_AO/results.json NEW/results.json > voucher_smoke.txt
Exit 1 when a check fails (the failures are printed first)."""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5] / "scripts"))
import voucher_rule as vr  # noqa: E402

STREAMS = ("rows", "events", "hand_events", "blinds", "hands", "game_end", "ao_log", "af_changes", "af_sales")


def load(p):
    d = json.loads(Path(p).read_text())
    return d, {(r["agent"], r["arm"]): r for r in d["results"]}


def by_seed(lst):
    out = defaultdict(list)
    for e in lst:
        out[e["seed"]].append(e)
    return out


def main(old_p, new_p):
    fails, out = [], []
    od, old = load(old_p)
    nd, new = load(new_p)
    agents = sorted({a for a, _ in new})
    out.append(f"deals {nd['seed_offset']}..{nd['seed_offset'] + nd['n'] - 1}; agents {' '.join(agents)}")
    # 1. existing arm byte-identical: old-tree AO == new-tree AO, every stream and the identity
    for a in agents:
        o, n = old.get((a, "AO")), new.get((a, "AO"))
        if o is None or n is None:
            fails.append(f"{a}: AO missing in old or new")
            continue
        diff = [k for k in (*STREAMS, "identity") if o.get(k) != n.get(k)]
        out.append(f"1 old-tree AO vs new-tree AO {a}: {len(n['rows'])} games, streams {'identical' if not diff else 'DIFFER ' + str(diff)}")
        if diff:
            fails.append(f"{a}: AO differs between the old and new tree in {diff}")
    # 2. AO vs AOV per game
    keys_off, keys_red, excl_red, fires, agent_red = Counter(), Counter(), Counter(), [], Counter()
    for a in agents:
        ao, aov = new[(a, "AO")], new[(a, "AOV")]
        ev_ao, ev_v = by_seed(ao["events"]), by_seed(aov["events"])
        he_ao, he_v = by_seed(ao["hand_events"]), by_seed(aov["hand_events"])
        rows_ao = {r["seed"]: r for r in ao["rows"]}
        same, prefix_ok, fired_games = 0, 0, 0
        for r in aov["rows"]:
            s, ra = r["seed"], rows_ao[r["seed"]]
            fires.append(r["aov_redeems"])
            if r["steps"] != r["engine_steps"] or r["steps"] != r["agent_steps"] + r["rule_swaps"] + r["aov_redeems"]:
                fails.append(f"{a} {s}: steps {r['steps']} engine {r['engine_steps']} agent {r['agent_steps']} "
                             f"swaps {r['rule_swaps']} redeems {r['aov_redeems']}")
            if [x["key"] for x in r["aov_log"]] != [e["key"] for e in ev_v[s] if e["rule"] == "AOV"]:
                fails.append(f"{a} {s}: aov_log and the AOV events disagree")
            for x in r["aov_log"]:
                if x["key"] not in vr.WHITELIST or x["dollars_before"] - x["cost"] < vr.THRESHOLD \
                        or x["dollars_after"] != x["dollars_before"] - x["cost"]:
                    fails.append(f"{a} {s}: bad redemption {x}")
            for o in r["aov_seen"]:
                keys_off[o["key"]] += 1
                keys_red[o["key"]] += o["rule_redeemed"]
                agent_red[o["key"]] += o["agent_redeemed"]
                if o["key"] not in vr.WHITELIST and o["rule_redeemed"]:
                    excl_red[o["key"]] += 1
            if r["aov_redeems"] == 0:
                common = {k: v for k, v in r.items() if not k.startswith("aov_")}
                if common == ra and ev_v[s] == ev_ao[s] and he_v[s] == he_ao[s]:
                    same += 1
                else:
                    fails.append(f"{a} {s}: no redemption but AOV's game differs from AO's")
            else:
                fired_games += 1
                k = next(i for i, e in enumerate(ev_v[s]) if e["rule"] == "AOV")
                if ev_v[s][:k] == ev_ao[s][:k]:
                    prefix_ok += 1
                else:
                    fails.append(f"{a} {s}: shop events differ before the first redemption")
        out.append(f"2 AO vs AOV {a}: games without a redemption {len(aov['rows']) - fired_games}, identical to AO "
                   f"{same}; games with one or more {fired_games}, shop events identical up to the first redemption "
                   f"{prefix_ok}")
    # 3. coverage per key (offers = (visit, sort_id) pairs where the RedeemVoucher entry was legal at a shop decision)
    out.append("3 voucher offers seen at shop decisions (one per visit and offer) and redemptions, per key:")
    for k in sorted(keys_off, key=lambda k: (k not in vr.WHITELIST, k)):
        out.append(f"   {k:20s} {'whitelisted' if k in vr.WHITELIST else 'excluded   '} offered {keys_off[k]:4d} "
                   f"rule-redeemed {keys_red[k]:3d} agent-redeemed {agent_red[k]:3d}")
    never = [k for k in vr.WHITELIST if keys_off[k] and not keys_red[k]]
    out.append(f"   whitelisted keys offered but never redeemed: {never or 'none'}; whitelisted keys never offered: "
               f"{[k for k in vr.WHITELIST if not keys_off[k]]}")
    out.append(f"   rule redemptions of excluded keys: {sum(excl_red.values())}; "
               f"aov_missed (whitelisted, affordable at some decision, not redeemed): "
               f"{sum(r['aov_missed'] for a in agents for r in new[(a, 'AOV')]['rows'])}")
    if excl_red:
        fails.append(f"excluded keys redeemed by the rule: {dict(excl_red)}")
    # 4. validity per cell
    for (a, arm), res in sorted(new.items()):
        rows = res["rows"]
        trunc = sum(1 for g in res.get("game_end", []) if g.get("outcome") == "truncated")
        dead = sum(r["dead_end"] for r in rows)
        masked = sum(r["masked_taken"] for r in rows)
        unread = sum(int(x.get("unreadable", 0)) for x in res.get("ao_log", []))
        n_end = len(res.get("game_end", []))
        out.append(f"4 {a} {arm}: games {len(rows)}, game_end rows {n_end}, masked_taken {masked}, dead ends {dead}, "
                   f"truncated {trunc}, AO unreadable jokers {unread}, blinds mean {sum(r['blinds'] for r in rows) / len(rows):.3f}, "
                   f"wins {sum(r['won'] for r in rows)}, seconds per game {res['seconds'] / len(rows):.2f}")
        if masked or dead or trunc or unread or n_end != len(rows) or sorted(r["seed"] for r in rows) != \
                list(range(nd["seed_offset"], nd["seed_offset"] + nd["n"])):
            fails.append(f"{a} {arm}: validity")
    # 5. exposure
    c = Counter(fires)
    out.append(f"5 rule redemptions per AOV game: n {len(fires)}, mean {sum(fires) / len(fires):.2f}, "
               f"distribution {dict(sorted(c.items()))}")
    for a in agents:
        log = [x for r in new[(a, "AOV")]["rows"] for x in r["aov_log"]]
        out.append(f"   {a}: redemptions {len(log)}, by ante {dict(sorted(Counter(x['ante'] for x in log).items()))}, "
                   f"dollars before median {sorted(x['dollars_before'] for x in log)[len(log) // 2] if log else '-'}")
    print("\n".join([f"FAIL {f}" for f in fails] + [f"RESULT {'PASS' if not fails else 'FAIL'}"] + out))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
