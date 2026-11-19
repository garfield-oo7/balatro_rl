"""shop26 Stage B checks (notes/decisions/rust_port/shop26/stageB_prereg.md section 9; shop19_check / shop25_check's
pattern). Each command prints PASS or FAIL lines and exits 1 on any FAIL.

    shop26_check.py validity OUT [--deal-list FILE]       every cell of OUT/results.json(.gz)
    shop26_check.py prefix BASE_OUT K_OUT                 every K game equals its baseline through the pre-trade state
    shop26_check.py control AO_OUT AO2_OUT --deal-list F   control games: AO2 equals AO on deals outside the union
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

#: shop13c finals, sha256 (stageB_prereg.md; plan section 4)
MODEL_SHA256 = {"shop13c_s1+ov2": "164f0d2cc0358cbb461d181a39eacd54ff9136a05db58c9041a531fd376eaa20",
                "shop13c_s2+ov2": "e0a25f7e0112ce558d0700d635a9a056391ad1c06aceb923a2cbbd2e1e174d02",
                "shop13c_s3+ov2": "68de30e4347998cc0929ccb4fe9cd1202d3e400f49612e49aae8fd640087e7ce"}
PREFIX = ("step", "agent_steps", "obs_sha", "mask_sha", "table_sha", "state_hash", "table_rng_sha", "prefix_chain")


def load(out: str) -> dict:
    from raw_files import read_bytes
    p = Path(out) / "results.json"
    return json.loads(read_bytes(str(p if p.exists() else Path(str(p) + ".gz"))))


class Report:
    def __init__(self) -> None:
        self.fails = 0

    def check(self, ok: bool, what: str) -> None:
        print(("PASS " if ok else "FAIL ") + what)
        self.fails += int(not ok)

    def done(self) -> None:
        print(f"{'FAIL' if self.fails else 'PASS'}: {self.fails} failing checks")
        sys.exit(1 if self.fails else 0)


def deal_list(path: str | None) -> dict[str, list[int]] | None:
    if not path:
        return None
    from rust_shop_panel import read_deal_list
    agents = sorted({ln.split()[0] for ln in open(path) if ln.split("#", 1)[0].strip()})
    return read_deal_list(path, agents)


def validity(out: str, lists: dict | None) -> Report:
    import rust_scripted_shop as rss
    rep = Report()
    data = load(out)
    for r in data["results"]:
        cell = f"{r['agent']} {r['arm']}"
        rows = r["rows"]
        deals = [int(x["seed"]) for x in rows]
        want = sorted(lists[r["agent"]]) if lists else list(range(data["seed_offset"], data["seed_offset"] + data["n"]))
        rep.check(sorted(deals) == sorted(want) and len(set(deals)) == len(deals), f"{cell}: {len(deals)} deals, each once")
        rep.check(r["identity"]["model_sha256"] == MODEL_SHA256.get(r["agent"]), f"{cell}: model sha256 pinned")
        rep.check(sum(x["masked_taken"] for x in rows) == 0, f"{cell}: no masked action taken")
        rep.check(sum(x["dead_end"] for x in rows) == 0, f"{cell}: no dead end")
        trunc = sum(1 for g in r.get("game_end", []) if g.get("outcome") == "truncated")
        rep.check(trunc == 0, f"{cell}: no truncation ({trunc})")
        rep.check(all(x["blinds"] <= 24 and (not x["won"] or x["blinds"] == 24) for x in rows),
                  f"{cell}: blinds <= 24, every win has 24")
        beaten: dict[int, int] = {}
        for b in r.get("blinds", []):
            beaten[int(b["seed"])] = beaten.get(int(b["seed"]), 0) + int(b["outcome"] == "beaten")
        bad = [x["seed"] for x in rows if beaten.get(int(x["seed"]), 0) != int(x["blinds"])]
        rep.check(not bad, f"{cell}: beaten blind rows = the row's blinds (bad {bad[:5]})")
        if r.get("s26_exits"):
            bad = [(x["seed"], x["step"]) for x in r["s26_exits"] if int(x["blinds_done"]) != int(x["round"])]
            print(f"INFO {cell}: recorder exits with game.round != blinds_done: {len(bad)} {bad[:5]}")
        arm = rss.ARMS[r["arm"]]
        if arm.get("ao") or arm.get("ao2"):
            bad = [x["seed"] for x in rows if x["engine_steps"] != x["agent_steps"] + x["rule_swaps"] + x.get("k_rule_steps", 0)]
            rep.check(not bad, f"{cell}: engine_steps = agent_steps + rule swaps + K steps (bad {bad[:5]})")
        if arm.get("s26"):
            side = Path(out) / "side" / f"{r['agent']}_{r['arm']}"
            miss = [x["seed"] for x in rows if x.get("s26_exits_n", 0) and not (side / f"{x['seed']}.json.gz").exists()]
            rep.check(not miss, f"{cell}: side record for every game with recorder rows (missing {miss[:5]})")
        if arm.get("k"):
            k = [x for x in r["k_log"] if x["outcome"] == "trade"]
            bad = [x["seed"] for x in k if int(x["dollars_after"]) != int(x["dollars"]) + int(x["sell_value"] or 0) - int(x["cost"])]
            rep.check(not bad, f"{cell}: K's trades leave dollars as computed (bad {bad[:5]})")
            fired = {int(x["seed"]) for x in r["k_log"]}
            rep.check(len(fired) == len(r["k_log"]), f"{cell}: K fired at most once per game")
    return rep


def _first_eligible(r: dict) -> dict[int, dict]:
    return {int(x["seed"]): x for x in r["s26_exits"] if int(x["first_eligible"]) == 1}


def prefix(base_out: str, k_out: str) -> Report:
    rep = Report()
    base = {r["agent"]: r for r in load(base_out)["results"]}
    for r in load(k_out)["results"]:
        b = base.get(r["agent"])
        cell = f"{r['agent']} {r['arm']}"
        if b is None:
            rep.check(False, f"{cell}: no baseline cell")
            continue
        fb, fk = _first_eligible(b), _first_eligible(r)
        k_steps = {int(x["seed"]): int(x["step"]) for x in r["k_log"]}
        bad, n = [], 0
        for deal in sorted({int(x["seed"]) for x in r["rows"]}):
            if deal not in fb:
                if deal in fk or deal in k_steps:
                    bad.append((deal, "K game eligible where the baseline was not"))
                continue
            n += 1
            if deal not in fk:
                bad.append((deal, "no eligible exit in the K game"))
                continue
            diff = [f for f in PREFIX if str(fb[deal][f]) != str(fk[deal][f])]
            if diff:
                bad.append((deal, diff))
            if k_steps.get(deal) != int(fk[deal]["step"]):
                bad.append((deal, "K did not fire at the first eligible exit"))
        rep.check(not bad, f"{cell}: prefix identity at the first eligible exit, {n} games (bad {bad[:3]})")
    return rep


def same_trade(kk_out: str, kf_out: str) -> Report:
    """Kk and Kf execute the same index trade (sold and bought sort ids, post-trade state hash) on every game."""
    rep = Report()
    kf = {r["agent"]: r for r in load(kf_out)["results"]}
    for r in load(kk_out)["results"]:
        f = kf.get(r["agent"])
        key = lambda x: (x["step"], x["outcome"], x["sell_sid"], x["buy_sid"], x["hash_after"])   # noqa: E731
        a = {int(x["seed"]): key(x) for x in r["k_log"]}
        b = {int(x["seed"]): key(x) for x in (f or {}).get("k_log", [])}
        diff = sorted(d for d in set(a) | set(b) if a.get(d) != b.get(d))
        rep.check(f is not None and not diff, f"{r['agent']}: Kk and Kf trades identical on {len(a)} games (differ {diff[:5]})")
    return rep


def rank_order(out: str) -> Report:
    """The post-trade order K ranked with is the order the reorder plays at the same exit."""
    rep = Report()
    for r in load(out)["results"]:
        played = {(int(x["seed"]), int(x["step"])): x["sids_chosen"] for x in r.get("ao2_log", [])}
        played.update({(int(x["seed"]), int(x["step"])): x["sids_after"] for x in r.get("ao_log", [])})
        bad = []
        for x in r["k_log"]:
            if x.get("rank_order"):                     # the reorder fires after K's 1 (direct) or 2 (sale) steps
                n = 1 if x["path"] == "direct" else 2
                k = (int(x["seed"]), int(x["step"]) + n)
                if k not in played and int(x["ante"]) < 3 and r["arm"].endswith("AO"):
                    continue                            # AO family, Antes 1-2: AO does not fire (the live order)
                if played.get(k) != x["rank_order"]:
                    bad.append(int(x["seed"]))
        rep.check(not bad, f"{r['agent']} {r['arm']}: K's ranked order = the reorder's order (bad {bad[:5]})")
    return rep


def control(ao_out: str, ao2_out: str, lists: dict[str, list[int]]) -> Report:
    rep = Report()
    ao = {r["agent"]: r for r in load(ao_out)["results"]}
    for r in load(ao2_out)["results"]:
        a = ao.get(r["agent"])
        deals = set(lists.get(r["agent"], []))
        rows_a = {int(x["seed"]): x for x in a["rows"]}
        ev = lambda res, d: [e for e in res["events"] if int(e["seed"]) == d]   # noqa: E731
        bad = []
        for x in r["rows"]:
            d = int(x["seed"])
            if d not in deals:
                continue
            y = rows_a[d]
            if (x["blinds"], x["steps"], x["won"]) != (y["blinds"], y["steps"], y["won"]) or ev(r, d) != ev(a, d):
                bad.append(d)
        rep.check(not bad, f"{r['agent']}: AO2 equals AO on {len(deals)} control deals (differ {bad[:5]})")
    return rep


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validity")
    v.add_argument("out")
    v.add_argument("--deal-list")
    q = sub.add_parser("prefix")
    q.add_argument("base_out")
    q.add_argument("k_out")
    t = sub.add_parser("same-trade")
    t.add_argument("kk_out")
    t.add_argument("kf_out")
    o = sub.add_parser("rank-order")
    o.add_argument("out")
    c = sub.add_parser("control")
    c.add_argument("ao_out")
    c.add_argument("ao2_out")
    c.add_argument("--deal-list", required=True)
    a = p.parse_args()
    if a.cmd == "validity":
        validity(a.out, deal_list(a.deal_list)).done()
    elif a.cmd == "prefix":
        prefix(a.base_out, a.k_out).done()
    elif a.cmd == "same-trade":
        same_trade(a.kk_out, a.kf_out).done()
    elif a.cmd == "rank-order":
        rank_order(a.out).done()
    else:
        control(a.ao_out, a.ao2_out, deal_list(a.deal_list)).done()


if __name__ == "__main__":
    main()
