"""shop26 Stage B checks (notes/decisions/rust_port/shop26/stageB_prereg.md section 9; shop19_check / shop25_check's
pattern). Each command prints PASS or FAIL lines and exits 1 on any FAIL. Every command first checks that each cell it
reads is present once, with each listed deal once (freeze council r2, Sol M4-M5): missing or duplicated evidence fails.

    shop26_check.py validity OUT --deal-list FILE          every cell of OUT/results.json(.gz)
    shop26_check.py pairs FAMILY BASE_OUT KK_OUT KF_OUT --base-list FILE --k-list FILE --partition LO-HI [LO-HI...]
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
#: the streams every control comparison requires on both sides (Sol r3 3): shop and hand events, the blind recorder,
#: AF's streams, AO's log and the shop26 streams
CONTROL_STREAMS = ("events", "hand_events", "blinds", "hands", "game_end", "af_changes", "af_sales", "ao_log",
                   "s26_exits", "ao2_log", "k_log")


def load(out: str) -> dict:
    from raw_files import read_bytes
    p = Path(out) / "results.json"
    return json.loads(read_bytes(str(p if p.exists() else Path(str(p) + ".gz"))))


class Report:
    def __init__(self, quiet: bool = False) -> None:
        self.fails = 0
        self.quiet = quiet                              # the readout keeps its stdout for JSON (Sol r5)

    def check(self, ok: bool, what: str) -> None:
        if not self.quiet or not ok:
            print(("PASS " if ok else "FAIL ") + what, file=sys.stderr if self.quiet else sys.stdout)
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


#: the Stage B game-summary and recorder fields every s26 cell must carry (Sol r5 3)
S26_ROW_FIELDS = ("s26_exits_n", "s26_first_eligible_step", "s26_stratum", "s26_copier_held_any", "s26_final_hash",
                  "s26_chain_end")
S26_EXIT_FIELDS = ("seed", "step", "first_eligible", "k_eligible", "eligible_keys", "held_copiers")


def reconcile_cell(r: dict) -> list:
    """Problems between an s26 cell's game summaries and its recorder stream (council 19 Nov, Sol r4 2, r5 3): every
    summary and recorder field present; per game the recorder rows number `s26_exits_n`; the first eligible row is the
    earliest `k_eligible` row, once, at `s26_first_eligible_step`; the stratum is the one its eligible keys give; the
    held flag is set exactly when a recorder row holds a copier; every stream row belongs to a game of the cell, an
    empty cell included."""
    import shop26_stage_b as s26
    rows: dict[int, dict] = {}
    bad: list = []
    for x in r["rows"]:
        if int(x["seed"]) in rows:
            bad.append((int(x["seed"]), "game twice"))
        rows[int(x["seed"])] = x
    for name, lst in r.items():
        if name == "rows" or not isinstance(lst, list):
            continue
        stray = sorted({int(e["seed"]) for e in lst if isinstance(e, dict) and "seed" in e} - set(rows))
        if stray:
            bad.append((stray[:3], f"{name} rows for games outside the cell"))
    import rust_scripted_shop as rss
    if not rss.ARMS.get(r.get("arm", ""), {}).get("s26"):
        return bad
    if not isinstance(r.get("s26_exits"), list):
        return bad + [("s26_exits", "stream missing")]
    for d, x in rows.items():
        miss = [f for f in S26_ROW_FIELDS if f not in x or x[f] is None]
        if miss:
            bad.append((d, f"summary fields missing {miss}"))
    by: dict[int, list] = {}
    for e in r["s26_exits"]:
        miss = [f for f in S26_EXIT_FIELDS if f not in e]
        if miss:
            bad.append((e.get("seed"), f"recorder fields missing {miss}"))
            continue
        by.setdefault(int(e["seed"]), []).append(e)
    if bad:
        return bad
    for d, x in rows.items():
        ex = sorted(by.get(d, []), key=lambda e: int(e["step"]))
        if len(ex) != int(x["s26_exits_n"]):
            bad.append((d, "recorder rows != s26_exits_n"))
        firsts = [e for e in ex if int(e["first_eligible"]) == 1]
        elig = [e for e in ex if int(e["k_eligible"]) == 1]
        step = int(x["s26_first_eligible_step"])
        if [int(e["step"]) for e in firsts] != ([step] if step >= 0 else []) or \
                (elig and (not firsts or firsts[0] is not elig[0])) or (firsts and not elig):
            bad.append((d, "first eligible row != the earliest eligible exit or the summary"))
        want = s26.stratum_of(str(elig[0]["eligible_keys"]).split()) if elig else ""
        if x["s26_stratum"] != want:
            bad.append((d, f"stratum {x['s26_stratum']!r} != {want!r} from the eligible keys"))
        if int(x["s26_copier_held_any"]) != int(any(e["held_copiers"] for e in ex)):
            bad.append((d, "held flag != the recorder rows"))
    return bad


def compared_streams(a: dict, b: dict) -> tuple[list[str], list[str]]:
    """(streams to compare, problems) for two cells of one game: every `CONTROL_STREAMS` stream must be a list on both
    sides; every other list stream present on both (`offers` included) is compared too; a list stream on one side only
    is a problem."""
    problems = [f"{s} absent" for s in CONTROL_STREAMS if not isinstance(a.get(s), list) or not isinstance(b.get(s), list)]
    one = sorted(s for s in set(a) | set(b) if s != "rows" and isinstance(a.get(s), list) != isinstance(b.get(s), list))
    problems += [f"{s} on one side only" for s in one]
    both = sorted(s for s in set(a) & set(b) if s != "rows" and isinstance(a[s], list) and isinstance(b[s], list))
    return both, problems


def game_diff(a: dict, b: dict, ra: dict, rb: dict, d: int, streams: list[str]) -> str | None:
    """The first difference between one game in two cells (row fields, final state hash, action chain, every compared
    stream), leaving out timings, arm labels and the new diagnostics; None when equal."""
    x, y = ra[d], rb[d]
    if _strip(x) != _strip(y):
        diff = sorted(k for k in set(_strip(x)) | set(_strip(y)) if _strip(x).get(k) != _strip(y).get(k))
        return f"row {diff[:4]}"
    if not x.get("s26_final_hash") or not x.get("s26_chain_end") or x["s26_final_hash"] != y.get("s26_final_hash") \
            or x["s26_chain_end"] != y.get("s26_chain_end"):
        return "final state or action chain (missing or different)"
    for s in streams:
        if [_strip(e) for e in stream_of(a, s, d)] != [_strip(e) for e in stream_of(b, s, d)]:
            return s
    return None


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
        if r.get("s26_exits"):
            odd = [(x["seed"], x["step"]) for x in r["s26_exits"] if int(x["blinds_done"]) != int(x["round"])]
            print(f"INFO {cell}: recorder exits with game.round != blinds_done: {len(odd)} {odd[:5]}")
        bad = reconcile_cell(r)
        rep.check(not bad, f"{cell}: game summaries agree with the recorder stream (bad {bad[:3]})")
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
def parse_partition(ranges: list[str]) -> list[tuple[int, int]]:
    out = []
    for r in ranges:
        lo, hi = (int(x) for x in r.split("-"))
        out.append((lo, hi))
    return out


def in_partition(deal: int, part: list[tuple[int, int]]) -> bool:
    return any(lo <= deal <= hi for lo, hi in part)


def pairs(family: str, base_out: str, kk_out: str, kf_out: str, base_list: dict[str, list[int]],
          k_list: dict[str, list[int]], part: list[tuple[int, int]]) -> Report:
    """Prefix identity and the same trade for one K family on one declared partition (prereg sections 5 and 9;
    Sol r3 2). The baseline is checked against its own list; on the partition the K list equals the baseline's
    eligible games; Kk and Kf each hold exactly the K list."""
    rep = Report()
    arms = FAMILY[family]
    empty = not any(k_list.values())
    if empty:                                          # an empty partition: no K game to check (Sol r4 3)
        print(f"NOT EXERCISED {family} pairs: the K list is empty on {part}")
    rep.check(empty or (kk_out != "-" and kf_out != "-"), "K outs given for a non-empty K list ('-' only when empty)")
    srcs = [cells(load(o), rep, o) if o != "-" else {} for o in (base_out, kk_out, kf_out)]   # given paths are read
    for src, arm, o in zip(srcs, arms, (base_out, kk_out, kf_out)):
        other = sorted(k for k in src if k[1] != arm or k[0] not in base_list)
        rep.check(not other, f"{o}: only {arm} cells of the listed lineages (other {other[:3]})")
        for key, c in src.items():
            bad = reconcile_cell(c)
            rep.check(not bad, f"{o} {key}: game summaries agree with the recorder stream (bad {bad[:3]})")
    rep.check(set(k_list) <= set(base_list), f"K list lineages {sorted(k_list)} are baseline lineages")
    for agent in sorted(base_list):
        cs = [s.get((agent, arm)) for s, arm in zip(srcs, arms)]
        want_k = sorted(k_list.get(agent, []))
        b = cs[0]
        rep.check(b is not None, f"{agent}: baseline cell {arms[0]} present")
        if b is None:
            continue
        rows_b = by_deal(b["rows"], rep, f"{agent} {arms[0]}")
        rep.check(sorted(rows_b) == sorted(base_list[agent]), f"{agent} {arms[0]}: {len(rows_b)} deals = the baseline "
                                                             f"list's {len(base_list[agent])}")
        fe_b = first_eligible(b, rep, f"{agent} {arms[0]}")
        bad = [d for d, x in rows_b.items() if (int(x["s26_first_eligible_step"]) >= 0) != (d in fe_b)
               or (d in fe_b and int(fe_b[d]["step"]) != int(x["s26_first_eligible_step"]))]
        rep.check(not bad, f"{agent} {arms[0]}: game summary agrees with the first eligible row (bad {bad[:5]})")
        elig = sorted(d for d in fe_b if in_partition(d, part))
        rep.check(want_k == elig, f"{agent}: K list on the partition = the baseline's {len(elig)} eligible games "
                                  f"(K list {len(want_k)})")
        rep.check(all(in_partition(d, part) for d in want_k), f"{agent}: K list inside the partition")
        if not want_k and not elig:
            rep.check(all(c is None or not c["rows"] for c in cs[1:]), f"{agent}: no K games where none are eligible")
            continue
        rep.check(cs[1] is not None and cs[2] is not None, f"{agent}: cells {arms[1:]} present")
        if cs[1] is None or cs[2] is None:
            continue
        kk, kf = cs[1], cs[2]
        rows = [rows_b, by_deal(kk["rows"], rep, f"{agent} {arms[1]}"), by_deal(kf["rows"], rep, f"{agent} {arms[2]}")]
        rep.check(sorted(rows[1]) == want_k and sorted(rows[2]) == want_k,
                  f"{agent}: {arms[1]} and {arms[2]} each hold exactly the K list's {len(want_k)} games")
        fe = [fe_b, first_eligible(kk, rep, f"{agent} {arms[1]}"), first_eligible(kf, rep, f"{agent} {arms[2]}")]
        stray = sorted(d for i in (1, 2) for d in fe[i] if d not in rows[i])
        rep.check(not stray, f"{agent}: no first eligible row outside its cell's games (stray {stray[:3]})")
        ks = [None, by_deal(kk["k_log"], rep, f"{agent} {arms[1]} k_log"),
              by_deal(kf["k_log"], rep, f"{agent} {arms[2]} k_log")]
        bad = []
        for i in (1, 2):
            extra = sorted((set(fe[i]) | set(ks[i])) - set(want_k))
            if extra:
                bad.append((arms[i], "eligible or fired outside the K list", extra[:3]))
        for d in want_k:
            x0 = fe_b.get(d)
            if x0 is None or d not in rows_b:
                bad.append((d, "not an eligible baseline game"))
                continue
            if rows_b[d]["s26_stratum"] == "":
                bad.append((d, "no stratum"))
            for i in (1, 2):
                x = fe[i].get(d)
                if x is None:
                    bad.append((d, arms[i], "no first eligible exit"))
                    continue
                diff = [f for f in PREFIX if str(x0[f]) != str(x[f])]
                if diff:
                    bad.append((d, arms[i], diff))
                if rows[i].get(d, {}).get("s26_stratum") != rows_b[d]["s26_stratum"]:
                    bad.append((d, arms[i], "stratum"))
                k = ks[i].get(d)
                if k is None or int(k["step"]) != int(x["step"]):
                    bad.append((d, arms[i], "K did not fire at the first eligible exit"))
        rep.check(not bad, f"{agent} {family}: prefix identity and one K firing on {len(want_k)} eligible games "
                           f"(bad {bad[:3]})")
        diff = [d for d in want_k if d not in ks[1] or d not in ks[2]
                or [str(ks[1][d].get(f)) for f in TRADE] != [str(ks[2][d].get(f)) for f in TRADE]]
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
            if not str(x.get("exit_order") or "").strip():         # "-" is a recorded empty board
                bad.append((int(x["seed"]), "no exit order"))
                continue
            if x["outcome"] == "trade" and x.get("n_trades") in ("", None):
                bad.append((int(x["seed"]), "traded row without n_trades"))
                continue
            ranked = x["outcome"] == "trade" and int(x["n_trades"]) > 1     # several feasible trades scored
            if ranked:
                n += 1
                if x.get("rank_order", "") in ("", None) or x["rank_order"] != x["exit_order"]:
                    bad.append(int(x["seed"]))
        if n == 0 and not bad:
            print(f"NOT EXERCISED {agent} {arm}: no ranked trade (fewer than two feasible trades at every K firing)")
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
        streams, problems = compared_streams(a, b)
        rep.check(not problems, f"{agent}: control streams present on both sides ({problems})")
        bad = [(d, w) for d in want if d not in miss and (w := game_diff(a, b, ra, rb, d, streams))]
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
    q.add_argument("kk_out", help="'-' when the partition's K list is empty")
    q.add_argument("kf_out", help="'-' when the partition's K list is empty")
    q.add_argument("--base-list", required=True, help="the baseline cell's committed list")
    q.add_argument("--k-list", required=True, help="the K cells' committed list (one partition)")
    q.add_argument("--partition", nargs="+", required=True, help="the K list's deal ranges, LO-HI")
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
        pairs(a.family, a.base_out, a.kk_out, a.kf_out, deal_list(a.base_list), deal_list(a.k_list),
              parse_partition(a.partition)).done()
    elif a.cmd == "rank-order":
        rank_order(a.out).done()
    else:
        control(a.ao26_out, a.ao2_out, deal_list(a.controls)).done()


if __name__ == "__main__":
    main()
