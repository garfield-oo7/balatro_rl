"""Fix round 2 archive check through round28_check's real functions, on every archived Round 27 out:
anchor_failures on every game of both arms (firings with rerolls and with swaps counted), preflight_failures on every
RR / RR78 eval row, the full per-game gates (game_gates as the control arm) on every RR78 game, and Sol's two finding-3
mutations on s1 964033 (stageA_treatment)."""
import collections, copy, gc, sys
from pathlib import Path
sys.path.insert(0, "scripts")
import round28_check as r28, shop22_check as c22, shop25_check as c25
_i = c25._i
A = r28.ARCHIVE / "from_mac"
tot, fails = collections.Counter(), collections.defaultdict(list)
for p in sorted(A.glob("*/results.json*")):
    doc, _ = c22.read_results_file(p)
    jobs = [(p.parent.name, j) for j in doc["results"]]
    for arm in sorted({j["arm"] for _, j in jobs}):
        games, dup = r28.games_of(jobs, arm)
        tot["duplicates"] += len(dup)
        for (k, d), g in games.items():
            tot[f"{arm} games"] += 1
            for f in c25.parse_firings(g.get("rr_log", []))[0]:
                tot[f"{arm} firings"] += 1
                tot[f"{arm} firings with rerolls"] += bool(f["rerolls"])
                tot[f"{arm} firings with a swap"] += _i(f["head"].get("firing_swap_k")) not in (-1, None)
                tot[f"{arm} cash_joker stops"] += f["head"].get("firing_stop") == "cash_joker"
                for e in f["evals"]:
                    tot["eval rows"] += 1
                    tot[f"eval rows current_attempt {e.get('current_attempt')} current_fail {e.get('current_fail')}"] += 1
                    fails["preflight"] += [(p.parent.name, k, d, x) for x in r28.preflight_failures(e)]
            fails["anchor"] += [(p.parent.name, x) for x in r28.anchor_failures(f"copy {k} {arm} deal {d}", g)]
            if arm == r28.CTRL:
                gates = r28.new_gates()
                r28.game_gates(gates, g, f"copy {k} deal {d}", k, d)
                tot["RR78 games through game_gates"] += 1
                for gate, xs in gates.items():
                    fails[f"game_gates {gate}"] += [(p.parent.name, x) for x in xs]
            if p.parent.name == "stageA_treatment" and arm == r28.CTRL and (k, d) == (1, 964033):
                f23 = r28.exit23(g)
                print("964033 exit-23 firing:", f23["head"]["step"], f23["head"]["blinds_done"], f23["head"]["firing_stop"],
                      "rerolls", len(f23["rerolls"]), "trigger", r28.is_trigger(g))
                g1 = copy.deepcopy(g)
                for r in r28.exit23(g1)["rows"]:
                    r.update(step=172, blinds_done=22)
                g2 = copy.deepcopy(g)
                for r in r28.exit23(g2)["rows"]:
                    r["firing_stop"] = "cash_joker"
                g2["row"]["rr_stop_floor"] = int(g2["row"]["rr_stop_floor"]) - 1
                g2["row"]["rr_stop_cash_joker"] = int(g2["row"]["rr_stop_cash_joker"]) + 1
                for name, gm in (("original", g), ("step 172 / 22 blinds", g1), ("floor -> cash_joker", g2)):
                    gates = r28.new_gates()
                    r28.game_gates(gates, gm, "s1 964033", 1, 964033)
                    print(f"964033 {name}: trigger {r28.is_trigger(gm)}; failing gates "
                          f"{ {x: v for x, v in gates.items() if v} }")
    print(p.parent.name, "done", flush=True)
    del doc, jobs
    gc.collect()
print("TOTALS", dict(tot))
print("FAILURES", {k: len(v) for k, v in fails.items()})
for k, v in fails.items():
    for x in v[:3]:
        print("  ", k, x)
