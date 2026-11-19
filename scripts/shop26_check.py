"""shop26 Stage B checks (notes/decisions/rust_port/shop26/stageB_prereg.md section 9; shop19_check / shop25_check's
pattern). Each command prints PASS or FAIL lines and exits 1 on any FAIL. Every command first checks that each cell it
reads is present once, with each listed deal once (freeze council r2, Sol M4-M5): missing or duplicated evidence fails.

    shop26_check.py validity OUT --deal-list FILE          every cell of OUT/results.json(.gz)
    shop26_check.py pairs FAMILY BASE_OUT KK_OUT KF_OUT --deal-list FILE
                                                           prefix identity and the same trade on every eligible game
    shop26_check.py rank-order OUT                         K's ranked order = the order played at the exit
    shop26_check.py control AO26_OUT AO2_OUT --controls FILE
                                                           each control game: AO2's game equals AO26's
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

#: shop13c finals, sha256 (stageB_prereg.md; plan section 4)
MODEL_SHA256 = {"shop13c_s1+ov2": "164f0d2cc0358cbb461d181a39eacd54ff9136a05db58c9041a531fd376eaa20",
                "shop13c_s2+ov2": "e0a25f7e0112ce558d0700d635a9a056391ad1c06aceb923a2cbbd2e1e174d02",
                "shop13c_s3+ov2": "68de30e4347998cc0929ccb4fe9cd1202d3e400f49612e49aae8fd640087e7ce"}
#: the recorder fields a K game must share with its baseline at the first eligible exit (prereg section 5)
PREFIX = ("step", "agent_steps", "obs_sha", "mask_sha", "table_sha", "state_hash", "table_rng_sha", "prefix_chain",
          "blinds_done", "budget", "ante", "round", "dollars", "eligible_keys")
#: baseline and K arms of each family (prereg section 7)
FAMILY = {"AO2": ("AO2", "KkAO2", "KfAO2"), "AO": ("AO26", "KkAO", "KfAO")}
#: the same-trade key: Kk and Kf execute the same index trade
TRADE = ("step", "outcome", "path", "sell_sid", "buy_sid", "hash_after")
#: row and stream fields a control comparison leaves out: timings, arm labels and the new diagnostics (prereg 7.3)
CONTROL_SKIP = ("seconds", "arm", "lineage")
CONTROL_SKIP_PREFIX = ("ao2_", "k_", "kk_")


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


def deal_list(path: str) -> dict[str, list[int]]:
    from rust_shop_panel import read_deal_list
    agents = sorted({ln.split()[0] for ln in open(path) if ln.split("#", 1)[0].strip()})
    return read_deal_list(path, agents)


def cells(data: dict, rep: Report, src: str) -> dict[tuple[str, str], dict]:
    """(agent, arm) -> result; a cell twice fails."""
    out: dict[tuple[str, str], dict] = {}
    for r in data["results"]:
        key = (r["agent"], r["arm"])
        rep.check(key not in out, f"{src}: cell {key} once")
        out[key] = r
    return out


def by_deal(rows: list[dict], rep: Report, what: str) -> dict[int, dict]:
    """deal -> row; a deal twice fails."""
    out: dict[int, dict] = {}
    dup = []
    for x in rows:
        d = int(x["seed"])
        if d in out:
            dup.append(d)
        out[d] = x
    rep.check(not dup, f"{what}: one row per deal (twice: {dup[:5]})")
    return out


def stream_of(r: dict, name: str, deal: int) -> list[dict]:
    return [x for x in r.get(name, []) if int(x["seed"]) == deal]


def first_eligible(r: dict, rep: Report, what: str) -> dict[int, dict]:
    """deal -> its unique first-eligible recorder row; a second one fails."""
    out: dict[int, dict] = {}
    dup = []
    for x in r.get("s26_exits", []):
        if int(x["first_eligible"]) == 1:
            if int(x["seed"]) in out:
                dup.append(int(x["seed"]))
            out[int(x["seed"])] = x
    rep.check(not dup, f"{what}: one first eligible exit per game (twice: {dup[:5]})")
    return out


# ------------------------------------------------------------------------------------------------ validity
def validity(out: str, lists: dict[str, list[int]]) -> Report:
    import rust_scripted_shop as rss
    rep = Report()
    data = load(out)
    got = cells(data, rep, out)
    rep.check({a for a, _ in got} == set(lists), f"{out}: the cells' lineages are the list's {sorted(lists)}")
    for (agent, arm), r in sorted(got.items()):
        cell = f"{agent} {arm}"
        rows = by_deal(r["rows"], rep, cell)
        want = lists.get(agent, [])
        rep.check(sorted(rows) == sorted(want) and len(want) == len(set(want)),
                  f"{cell}: {len(rows)} deals = the list's {len(want)}")
        rep.check(r["identity"]["model_sha256"] == MODEL_SHA256.get(agent), f"{cell}: model sha256 pinned")
        rep.check(sum(x["masked_taken"] for x in rows.values()) == 0, f"{cell}: no masked action taken")
        rep.check(sum(x["dead_end"] for x in rows.values()) == 0, f"{cell}: no dead end")
        ends: dict[int, int] = {}
        for g in r.get("game_end", []):
            ends[int(g["seed"])] = ends.get(int(g["seed"]), 0) + 1
        bad = [d for d in rows if ends.get(d) != 1]
        rep.check(not bad, f"{cell}: one game-end row per game (bad {bad[:5]})")
        trunc = [int(g["seed"]) for g in r.get("game_end", []) if g.get("outcome") == "truncated"]
        rep.check(not trunc, f"{cell}: no truncated game-end row (bad {trunc[:5]})")
        over = [d for d, x in rows.items() if x["blinds"] > 24]
        rep.check(not over, f"{cell}: no game above 24 blinds (bad {over[:5]})")
        short = [d for d, x in rows.items() if x["won"] and x["blinds"] != 24]
        rep.check(not short, f"{cell}: every win has 24 blinds (bad {short[:5]}; keep their traces for diagnosis)")
        beaten: dict[int, int] = {}
        for b in r.get("blinds", []):
            beaten[int(b["seed"])] = beaten.get(int(b["seed"]), 0) + int(b["outcome"] == "beaten")
        bad = [d for d, x in rows.items() if beaten.get(d, 0) != int(x["blinds"])]
        rep.check(not bad, f"{cell}: beaten blind rows = the row's blinds (bad {bad[:5]})")
        flags = rss.ARMS[arm]
        if flags.get("ao") or flags.get("ao2"):
            bad = [d for d, x in rows.items()
                   if x["engine_steps"] != x["agent_steps"] + x["rule_swaps"] + x.get("k_rule_steps", 0)]
            rep.check(not bad, f"{cell}: engine_steps = agent_steps + rule swaps + K steps (bad {bad[:5]})")
        if flags.get("s26"):
            bad = [d for d, x in rows.items() if not (x.get("s26_terminated") == 1 and x.get("s26_truncated") == 0)]
            rep.check(not bad, f"{cell}: every game terminated, none truncated (engine flags; bad {bad[:5]})")
            bad = [d for d, x in rows.items() if x.get("s26_inner_steps") != x["engine_steps"]]
            rep.check(not bad, f"{cell}: the engine's step counter = engine_steps (bad {bad[:5]})")
            bad = [d for d, x in rows.items() if not x.get("s26_final_hash") or not x.get("s26_chain_end")]
            rep.check(not bad, f"{cell}: final state hash and action chain recorded (bad {bad[:5]})")
            ex: dict[int, int] = {}
            for x in r.get("s26_exits", []):
                ex[int(x["seed"])] = ex.get(int(x["seed"]), 0) + 1
            bad = [d for d, x in rows.items() if ex.get(d, 0) != int(x["s26_exits_n"])]
            rep.check(not bad, f"{cell}: recorder rows = the game's s26_exits_n (bad {bad[:5]})")
            side = Path(out) / "side" / f"{agent}_{arm}"
            bad = []
            for d, x in rows.items():
                if not x["s26_exits_n"]:
                    continue
                f = side / f"{d}.json.gz"
                try:
                    s = json.loads(gzip.open(f, "rt").read())
                    ok = (s["deal"], s["arm"], len(s["snapshots"]), len(s["labels"])) == \
                        (d, arm, x["s26_exits_n"], x.get("k_labels", 0))
                except (OSError, EOFError, ValueError, KeyError):
                    ok = False
                if not ok:
                    bad.append(d)
            rep.check(not bad, f"{cell}: a readable, matching side record per recorded game (bad {bad[:5]})")
        if flags.get("k"):
            k = by_deal(r["k_log"], rep, f"{cell} k_log")             # K fires at most once per game
            tr = [x for x in k.values() if x["outcome"] == "trade"]
            bad = [int(x["seed"]) for x in tr
                   if int(x["dollars_after"]) != int(x["dollars"]) + int(x["sell_value"] or 0) - int(x["cost"])]
            rep.check(not bad, f"{cell}: K's trades leave dollars as computed (bad {bad[:5]})")
            bad = [d for d in k if d not in rows]
            rep.check(not bad, f"{cell}: every K row belongs to a listed game (bad {bad[:5]})")
    return rep


# ------------------------------------------------------------------------------------------------ pairs
def pairs(family: str, base_out: str, kk_out: str, kf_out: str, lists: dict[str, list[int]]) -> Report:
    """Prefix identity and the same trade on the complete eligible set of one K family (prereg sections 5 and 9)."""
    rep = Report()
    arms = FAMILY[family]
    srcs = [cells(load(o), rep, o) for o in (base_out, kk_out, kf_out)]
    for agent in sorted(lists):
        cs = [s.get((agent, arm)) for s, arm in zip(srcs, arms)]
        rep.check(all(c is not None for c in cs), f"{agent}: cells {arms} present")
        if not all(cs):
            continue
        base, kk, kf = cs
        rows = [by_deal(c["rows"], rep, f"{agent} {c['arm']}") for c in cs]
        fe = [first_eligible(c, rep, f"{agent} {c['arm']}") for c in cs]
        ks = [None, by_deal(kk["k_log"], rep, f"{agent} {kk['arm']} k_log"),
              by_deal(kf["k_log"], rep, f"{agent} {kf['arm']} k_log")]
        elig = sorted(fe[0])
        want = set(lists[agent])
        rep.check(all(set(r) == want for r in rows), f"{agent}: all three cells hold the list's {len(want)} deals")
        rep.check(set(elig) <= want, f"{agent}: eligible games are listed deals")
        bad = []
        for i in (1, 2):
            extra = sorted((set(fe[i]) | set(ks[i])) - set(elig))
            if extra:
                bad.append((arms[i], "eligible or fired where the baseline is not", extra[:3]))
        for d in elig:
            b = fe[0][d]
            if rows[0][d]["s26_stratum"] == "":
                bad.append((d, "no stratum"))
            for i in (1, 2):
                x = fe[i].get(d)
                if x is None:
                    bad.append((d, arms[i], "no first eligible exit"))
                    continue
                diff = [f for f in PREFIX if str(b[f]) != str(x[f])]
                if diff:
                    bad.append((d, arms[i], diff))
                if rows[i][d]["s26_stratum"] != rows[0][d]["s26_stratum"]:
                    bad.append((d, arms[i], "stratum"))
                k = ks[i].get(d)
                if k is None or int(k["step"]) != int(x["step"]):
                    bad.append((d, arms[i], "K did not fire at the first eligible exit"))
        rep.check(not bad, f"{agent} {family}: prefix identity and one K firing on {len(elig)} eligible games "
                           f"(bad {bad[:3]})")
        diff = [d for d in elig if d in ks[1] and d in ks[2]
                and [str(ks[1][d].get(f)) for f in TRADE] != [str(ks[2][d].get(f)) for f in TRADE]]
        rep.check(not diff, f"{agent} {family}: Kk and Kf execute the same trade on every eligible game "
                            f"(differ {diff[:5]})")
    return rep


# ------------------------------------------------------------------------------------------------ rank order
def rank_order(out: str) -> Report:
    """The post-trade order K ranked with is the order on the board when the agent's NextRound is played (after the
    reorder, a no-swap exit included)."""
    rep = Report()
    for (agent, arm), r in sorted(cells(load(out), rep, out).items()):
        bad, n = [], 0
        for x in r.get("k_log", []):
            if not x.get("exit_order"):
                bad.append((int(x["seed"]), "no exit order"))
                continue
            if x["outcome"] == "trade" and x.get("rank_order"):    # ranked: several feasible trades were scored
                n += 1
                if x["rank_order"] != x["exit_order"]:
                    bad.append(int(x["seed"]))
        rep.check(not bad, f"{agent} {arm}: K's ranked order = the order played, {n} ranked trades (bad {bad[:5]})")
    return rep


# ------------------------------------------------------------------------------------------------ control
def _strip(x: dict) -> dict:
    return {k: v for k, v in x.items() if k not in CONTROL_SKIP and not k.startswith(CONTROL_SKIP_PREFIX)}


def control(ao_out: str, ao2_out: str, controls: dict[str, list[int]]) -> Report:
    """Each requested control (lineage, deal): one AO26 and one AO2 game, equal in every row field, stream row, event
    and final state, apart from timings, arm labels and the new diagnostics (prereg 7.3)."""
    rep = Report()
    a_cells = cells(load(ao_out), rep, ao_out)
    b_cells = cells(load(ao2_out), rep, ao2_out)
    for agent in sorted(controls):
        a, b = a_cells.get((agent, "AO26")), b_cells.get((agent, "AO2"))
        rep.check(a is not None and b is not None, f"{agent}: an AO26 cell and an AO2 cell")
        if a is None or b is None:
            continue
        ra, rb = by_deal(a["rows"], rep, f"{agent} AO26"), by_deal(b["rows"], rep, f"{agent} AO2")
        want = controls[agent]
        miss = [d for d in want if d not in ra or d not in rb]
        rep.check(not miss and len(want) == len(set(want)), f"{agent}: every one of {len(want)} controls played on "
                                                            f"both sides (missing {miss[:5]})")
        streams = sorted((set(a) & set(b)) - {"rows", "identity", "agent", "arm", "model", "seconds", "offer_log"})
        streams = [s for s in streams if isinstance(a[s], list)]
        bad = []
        for d in want:
            if d in miss:
                continue
            x, y = ra[d], rb[d]
            if _strip(x) != _strip(y):
                diff = sorted(k for k in set(_strip(x)) | set(_strip(y)) if _strip(x).get(k) != _strip(y).get(k))
                bad.append((d, "row", diff[:4]))
                continue
            if not x.get("s26_final_hash") or x["s26_final_hash"] != y.get("s26_final_hash") \
                    or x["s26_chain_end"] != y.get("s26_chain_end"):
                bad.append((d, "final state or action chain"))
                continue
            for s in streams:
                if [_strip(e) for e in stream_of(a, s, d)] != [_strip(e) for e in stream_of(b, s, d)]:
                    bad.append((d, s))
                    break
        rep.check(not bad, f"{agent}: AO2 equals AO26 on {len(want) - len(miss)} control games (differ {bad[:3]})")
    return rep


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validity")
    v.add_argument("out")
    v.add_argument("--deal-list", required=True)
    q = sub.add_parser("pairs")
    q.add_argument("family", choices=sorted(FAMILY))
    q.add_argument("base_out")
    q.add_argument("kk_out")
    q.add_argument("kf_out")
    q.add_argument("--deal-list", required=True)
    o = sub.add_parser("rank-order")
    o.add_argument("out")
    c = sub.add_parser("control")
    c.add_argument("ao26_out")
    c.add_argument("ao2_out")
    c.add_argument("--controls", required=True, help="the committed control list ('agent deal' lines)")
    a = p.parse_args()
    if a.cmd == "validity":
        validity(a.out, deal_list(a.deal_list)).done()
    elif a.cmd == "pairs":
        pairs(a.family, a.base_out, a.kk_out, a.kf_out, deal_list(a.deal_list)).done()
    elif a.cmd == "rank-order":
        rank_order(a.out).done()
    else:
        control(a.ao26_out, a.ao2_out, deal_list(a.controls)).done()


if __name__ == "__main__":
    main()
