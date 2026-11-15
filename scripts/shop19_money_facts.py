"""shop19 facts: what the fixed agents' late surplus money could buy (notes/decisions/rust_port/shop19/facts/money.md).
Facts only: plays the fixed checkpoints with a passive probe, trains nothing, tunes no rule, never calls git.

    shop19_money_facts.py play --agents shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2 --arm AO \
                               --first 932000 --n 300 --chunk 25 --workers 6 --out DIR
    shop19_money_facts.py check --dir DIR --panel-out REF_DIR     (probe on vs off: same games)
    shop19_money_facts.py summarize --dir DIR [--out money.txt]

play: each job is (agent, deal block of --chunk deals) through `rust_shop_panel.run_job` itself (the production
driver, arm AO, the same env, wrappers, thresholds and identity), with the outermost `HandEventWrapper` replaced by
`MoneyProbe`, a subclass that reads the decision's snapshot (`rust_shop_state.snapshot_of`, the memo every wrapper
shares) before passing each step through unchanged. One gzip JSON per job in DIR/games/; a finished job is skipped on a
rerun (resume). Deals are refused unless they lie in 932000-932999 (the panel 100000-100299 and the reserved blocks
900000-931999, 941000-943599, 950000+ are never played).

Probe rows (one per step, `i` = steps taken before it, so a blind row's `entry_step` e means the blind was entered by
the step with i = e - 1):
- every step in `shop` and `pack_opening`, and in any phase a step that sells a joker or a consumable or uses one:
  phase, ante (`round_resets.ante`), dollars, interest cap, action type and its target (key, set, cost, sort_id,
  Planet hand type), jokers held / slots, consumables held / slots, reroll cost (0 if free), visit number (a visit
  starts when `shop` follows a phase outside shop / pack_opening, as `ShopController.observe` counts it);
- shop steps: every offer (area, key, set, cost, sort_id, edition, Planet hand type); a visit's first shop step also
  the hand levels and play counts, the redeemed vouchers and the joker board (key, sort_id, edition);
- pack steps: the pack key and its cards;
- one `end` row after the last step: hand levels, consumable usage totals, vouchers, consumables and jokers held.

check: the probe must not change a game. Compares DIR's games with a plain `rust_shop_panel.py --arms AO` run over the
same agents and deals (REF_DIR/results.json): rows (without `seconds`), events, hand events, recorder streams, ao_log.

summarize: the four sections of the shop19 money brief (surplus and unbought affordable offers per late visit; buys
that need no joker slot, Planet levels, consumable fates; late joker buys held vs sold; exposure of candidate spends).
Deterministic (sorted iteration, no clock).
"""
from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

ALLOWED = (932_000, 932_999)
RESERVED = ((100_000, 100_299), (900_000, 931_999), (941_000, 943_599), (950_000, 10 ** 9))
COPIES = (1, 2, 3)
# jackdaw.env.ActionType
PLAY, REROLL, SKIP_PACK, BUY, SELL_J, SELL_C, USE_C, REDEEM, OPEN, PICK, SWL, SWR, BUY_USE = 0, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 22
TARGET_AREA = {BUY: "shop_jokers", BUY_USE: "shop_jokers", REDEEM: "shop_vouchers", OPEN: "shop_booster",
               SELL_J: "jokers", SELL_C: "consumables", USE_C: "consumables", PICK: "pack_cards"}
ALWAYS = {SELL_J, SELL_C, USE_C}
LEGAL_TYPES = {REROLL, BUY, BUY_USE, REDEEM, OPEN, SELL_J}
OFFER_AREAS = ("shop_jokers", "shop_booster", "shop_vouchers")


def guard(first: int, n: int) -> None:
    lo, hi = first, first + n - 1
    if lo < ALLOWED[0] or hi > ALLOWED[1]:
        raise SystemExit(f"deals {lo}-{hi} outside {ALLOWED[0]}-{ALLOWED[1]}")
    for a, b in RESERVED:
        if not (hi < a or lo > b):
            raise SystemExit(f"deals {lo}-{hi} overlap the reserved block {a}-{b}")


# ------------------------------------------------------------------------------------------------ the probe
def _centers() -> dict:
    import rust_shop_state as rs3
    return rs3._table("centers")  # noqa: SLF001


def _card(c: dict, centers: dict) -> dict:
    key = c.get("center") or ""
    cen = centers.get(key) or {}
    cfg = cen.get("config") or {}
    ed = c.get("edition")
    return {"k": key, "s": cen.get("set", ""), "c": int((c.get("costs") or {}).get("cost") or 0), "id": c.get("sort_id"),
            "e": (ed.get("type", "") if isinstance(ed, dict) else str(ed)) if ed else "",
            "ht": cfg.get("hand_type", "") if cen.get("set") == "Planet" else ""}


def _levels(d: dict) -> dict:
    return {ht: [int(v.get("level", 1)), int(v.get("played", 0))] for ht, v in sorted(d["hands"].items())
            if int(v.get("played", 0)) or int(v.get("level", 1)) != 1}


def _cons(d: dict, centers: dict) -> list:
    return [_card(c, centers) for c in d["areas"]["consumables"]]


def _jokers(d: dict, centers: dict) -> list:
    return [{"k": c.get("center"), "id": c.get("sort_id"),
             "e": ((c.get("edition") or {}).get("type", "") if isinstance(c.get("edition"), dict) else str(c.get("edition") or ""))}
            for c in d["areas"]["jokers"]]


PROBE: dict[int, list] = {}          # seed -> probe rows of the game (per worker process)


FAILS: list = []                     # summarize: failed checks (exit 1 after writing)
_BASE: list = []                     # the original rsp.HandEventWrapper (patched once per process; never nested)


def make_probe_class():
    import rust_shop_panel as rsp

    if not _BASE:
        _BASE.append(rsp.HandEventWrapper)
    base = _BASE[0]
    assert base.__name__ == "HandEventWrapper", base

    class MoneyProbe(base):
        """rsp.HandEventWrapper plus the passive money probe (module docstring)."""

        def reset(self, **kw):
            out = super().reset(**kw)
            self._i, self._visit, self._last, self._inshop = 0, 0, None, False
            self._rows = PROBE.setdefault(int(kw.get("seed")), [])
            self._rows.clear()
            return out

        def _snap(self):
            from balatro_wrappers import run_wrapper_of
            import rust_shop_state as rs3
            return rs3.snapshot_of(run_wrapper_of(self.env).cache).d

        def step(self, action):
            from balatro_wrappers import run_wrapper_of
            rw = run_wrapper_of(self.env)
            phase = rw._phase()  # noqa: SLF001
            table = rw.action_table
            fa = table[int(action)] if int(action) < len(table) else None
            t = int(fa.action_type) if fa is not None else -1
            first = phase == "shop" and self._last not in ("shop", "pack_opening")
            if first:
                self._visit += 1
            if phase == "shop":
                self._inshop = True
            elif phase != "pack_opening":
                self._inshop = False
            if phase in ("shop", "pack_opening") or t in ALWAYS:
                C = _centers()
                d = self._snap()
                g, cr = d["game"], d["current_round"]
                r = {"i": self._i, "ph": phase, "v": self._visit if self._inshop else 0, "ante": int(d["round_resets"]["ante"]),
                     "$": int(g["dollars"]), "cap": int(g.get("interest_cap", 25)), "a": t,
                     "nj": len(d["areas"]["jokers"]), "js": int(g.get("joker_slots", 5)),
                     "cons": _cons(d, C), "cs": int(g.get("consumable_slots", 2)),
                     "rc": 0 if int(cr.get("free_rerolls", 0) or 0) > 0 else int(cr.get("reroll_cost", 5))}
                area = TARGET_AREA.get(t)
                tgt = fa.entity_target if fa is not None else None
                if area and tgt is not None and tgt < len(d["areas"][area]):
                    r["tg"] = _card(d["areas"][area][tgt], C)
                if phase == "shop":
                    r["off"] = [dict(_card(c, C), ar=a) for a in OFFER_AREAS for c in d["areas"][a]]
                    mask = np.asarray(self.env.action_masks(), dtype=bool)       # the agent's mask (pure read)
                    lg, tb = {}, collections.Counter()
                    for j, x in enumerate(table):
                        xt = int(x.action_type)
                        if xt in LEGAL_TYPES:
                            tb[xt] += 1
                            if j < len(mask) and mask[j]:
                                lg.setdefault(str(xt), []).append(x.entity_target)
                    r["lg"] = lg
                    if first:
                        r["tb"] = {str(k): v for k, v in sorted(tb.items())}
                    if first:
                        r["lv"] = _levels(d)
                        r["uv"] = sorted(d["sets"].get("used_vouchers") or [])
                        r["jk"] = _jokers(d, C)
                        r["cu"] = (d.get("consumeable_usage") or {}).get("by_key") or {}
                if phase == "pack_opening":
                    r["pack"] = (d.get("pack") or {}).get("key", "") if isinstance(d.get("pack"), dict) else str(d.get("pack") or "")
                    r["pk"] = [_card(c, C) for c in d["areas"]["pack_cards"]]
                self._rows.append(r)
            self._last = phase
            out = super().step(action)
            self._i += 1
            if out[2] or out[3]:
                C = _centers()
                d = self._snap()
                self._rows.append({"i": self._i, "ph": "end", "ante": int(d["round_resets"]["ante"]),
                                   "$": int(d["game"]["dollars"]), "lv": _levels(d),
                                   "cu": d.get("consumeable_usage") or {}, "uv": sorted(d["sets"].get("used_vouchers") or []),
                                   "cons": _cons(d, C), "jk": _jokers(d, C)})
            return out

    return MoneyProbe


def _job(args: tuple) -> str:
    agent, arm, lo, n, th, out = args
    path = Path(out) / "games" / f"{agent}_{arm}_{lo}.json.gz"
    if path.exists():
        return f"skip {path.name}"
    import rust_shop_panel as rsp
    rsp.HandEventWrapper = make_probe_class()
    PROBE.clear()
    res = rsp.run_job((agent, arm, n, lo, th), None, "", False)
    res["probe"] = {str(k): v for k, v in sorted(PROBE.items())}
    tmp = path.with_suffix(".tmp")
    with gzip.open(tmp, "wt") as f:
        json.dump(res, f, separators=(",", ":"))
    tmp.rename(path)
    return f"done {path.name} {res['seconds']:.0f}s"


def cmd_play(a) -> None:
    guard(a.first, a.n)
    from concurrent.futures import ProcessPoolExecutor
    from dataclasses import asdict

    import rust_scripted_shop as rss
    from machine import cap_torch_threads
    if rss.ARMS[a.arm]["scripted"]:
        raise SystemExit("a scripted arm: not this probe's job")
    th = asdict(rss.THRESHOLDS)                        # rust_shop_panel.main's choice for unscripted arms
    (Path(a.out) / "games").mkdir(parents=True, exist_ok=True)
    jobs = [(ag, a.arm, lo, min(a.chunk, a.first + a.n - lo), th, a.out)
            for ag in a.agents for lo in range(a.first, a.first + a.n, a.chunk)]
    with ProcessPoolExecutor(a.workers, initializer=cap_torch_threads, initargs=(1,)) as pool:
        for msg in pool.map(_job, jobs):
            print(msg, flush=True)
    print("ALLDONE", flush=True)


# ------------------------------------------------------------------------------------------------ loading
def load(d: str) -> list[dict]:
    """Every game of DIR/games as one dict: agent, copy, arm, seed, row, streams split per game, probe rows."""
    games = []
    for p in sorted((Path(d) / "games").glob("*.json.gz")):
        res = json.load(gzip.open(p, "rt"))
        per = collections.defaultdict(lambda: collections.defaultdict(list))
        for k in ("events", "hand_events", "blinds", "hands", "game_end", "ao_log"):
            for x in res.get(k, []):
                per[int(x["seed"])][k].append(x)
        for row in res["rows"]:
            s = int(row["seed"])
            games.append({"agent": res["agent"], "copy": int(res["agent"].split("_s")[1].split("+")[0]), "arm": res["arm"],
                          "seed": s, "row": row, **{k: per[s][k] for k in ("events", "hand_events", "blinds", "hands",
                                                                           "game_end", "ao_log")},
                          "probe": res["probe"][str(s)], "identity": res["identity"]})
    games.sort(key=lambda g: (g["copy"], g["seed"]))
    return games


def strip_time(x):
    """x without wall-clock fields (any key containing 'seconds'), which differ between two plays of one game."""
    if isinstance(x, dict):
        return {k: strip_time(v) for k, v in x.items() if "seconds" not in k}
    if isinstance(x, list):
        return [strip_time(v) for v in x]
    return x


def cmd_check(a) -> None:
    games = {(g["agent"], g["seed"]): g for g in load(a.dir)}
    ref = json.load(open(Path(a.panel_out) / "results.json"))
    n, bad = 0, []
    for res in ref["results"]:
        per = collections.defaultdict(lambda: collections.defaultdict(list))
        for k in ("events", "hand_events", "blinds", "hands", "game_end", "ao_log"):
            for x in res.get(k, []):
                per[int(x["seed"])][k].append(x)
        for row in res["rows"]:
            s = int(row["seed"])
            g = games.get((res["agent"], s))
            if g is None:
                bad.append(f"{res['agent']} {s}: not in the probe games")
                continue
            n += 1
            if strip_time(row) != strip_time(g["row"]):
                bad.append(f"{res['agent']} {s}: row differs")
            for k in ("events", "hand_events", "blinds", "hands", "game_end", "ao_log"):
                if per[s][k] != g[k]:
                    bad.append(f"{res['agent']} {s}: {k} differs")
            if res["identity"] != g["identity"]:
                bad.append(f"{res['agent']} {s}: identity differs")
    print(f"probe on vs off: {n} games compared, {len(bad)} differences")
    for b in bad[:20]:
        print("  " + b)
    sys.exit(1 if bad or not n else 0)


# ------------------------------------------------------------------------------------------------ analysis
def med(xs) -> str:
    xs = [float(x) for x in xs]
    if not xs:
        return "-"
    return f"{np.median(xs):g}"


def qs(xs) -> str:
    xs = [float(x) for x in xs]
    if not xs:
        return "n 0"
    p = np.percentile(xs, [25, 50, 75])
    return f"n {len(xs)} med {p[1]:g} (q25 {p[0]:g}, q75 {p[2]:g}) mean {np.mean(xs):.2f}"


def pct(n: int, d: int) -> str:
    return f"{n}/{d} ({100 * n / d:.0f}%)" if d else f"{n}/0"


def kind(c: dict) -> str:
    """Offer kind: Joker, Planet, Tarot, Spectral, playing card, Voucher, or the booster family."""
    k, s = c["k"], c["s"]
    if s == "Booster" or k.startswith("p_"):
        for fam in ("celestial", "arcana", "buffoon", "spectral", "standard"):
            if fam in k:
                return f"pack_{fam}"
        return "pack_other"
    if s == "Voucher" or k.startswith("v_"):
        return "Voucher"
    if s in ("Joker", "Planet", "Tarot", "Spectral"):
        return s
    return "card"


KINDS = ("Joker", "Planet", "Tarot", "Spectral", "card", "Voucher", "pack_celestial", "pack_arcana", "pack_buffoon",
         "pack_spectral", "pack_standard")


def most_played(lv: dict) -> str:
    """The most played hand type at the visit's first shop step (most plays; ties: higher level, then name)."""
    if not lv:
        return ""
    best = max(lv.items(), key=lambda kv: (kv[1][1], kv[1][0], kv[0]))
    return best[0] if best[1][1] > 0 else ""


def visits_of(g: dict) -> list[dict]:
    """The game's shop visits from the probe rows (shop and pack steps grouped by visit number)."""
    by = collections.OrderedDict()
    for r in g["probe"]:
        if r["ph"] in ("shop", "pack_opening") and r.get("v", 0) > 0:
            by.setdefault(r["v"], []).append(r)
    out = []
    for v, rows in by.items():
        first = next((r for r in rows if r["ph"] == "shop" and "lv" in r), None)
        if first is None:
            continue
        out.append({"v": v, "rows": rows, "first": first, "ante": first["ante"], "in": first["$"], "cap": first["cap"],
                    "mp": most_played(first["lv"]), "lv": first["lv"], "uv": first["uv"], "nj": first["nj"],
                    "js": first["js"], "jk": first["jk"]})
    return out


def analyse_visit(vis: dict) -> dict:
    """Per visit: unbought offers by kind (distinct sort_ids), affordable at some shop step from all the money and from
    the money above the interest cap; the agent's own buys by kind; rerolls; Planet match to the most played hand."""
    shop_rows = [r for r in vis["rows"] if r["ph"] == "shop"]
    bought_ids, buys = set(), collections.Counter()
    for r in vis["rows"]:
        if r["a"] in (BUY, BUY_USE, REDEEM, OPEN) and "tg" in r:
            bought_ids.add(r["tg"]["id"])
            buys[kind(r["tg"])] += 1
    rerolls = sum(1 for r in shop_rows if r["a"] == REROLL)
    reroll_spend = sum(r["rc"] for r in shop_rows if r["a"] == REROLL)
    seen = {}
    for n, r in enumerate(shop_rows):
        surplus = r["$"] - r["cap"]
        slot_free = r["nj"] < r["js"]
        cons_free = len(r["cons"]) < r["cs"]
        when = ["any"] + (["first"] if n == 0 else []) + (["last"] if n == len(shop_rows) - 1 else [])
        pos = collections.Counter()
        lg = r.get("lg") or {}
        for c in r["off"]:
            ix = pos[c["ar"]]
            pos[c["ar"]] += 1
            types = {"shop_jokers": (BUY, BUY_USE), "shop_vouchers": (REDEEM,), "shop_booster": (OPEN,)}[c["ar"]]
            legal = any(ix in (lg.get(str(t)) or []) for t in types)
            o = seen.setdefault(c["id"], {"c": c, "aff": False, "aff_s": False, "aff_s_slot": False,
                                          "aff_s_cslot": False, "ok": set(), "legal_s": False, "shown_s": 0})
            if c["c"] <= r["$"]:
                o["aff"] = True
            if c["c"] <= surplus:
                o["aff_s"] = True
                o["shown_s"] += 1
                o["legal_s"] |= legal
                o["aff_s_slot"] |= slot_free or c["e"] == "negative"
                o["aff_s_cslot"] |= cons_free
                for t in when:
                    o["ok"].add(t)
                    if slot_free or c["e"] == "negative":
                        o["ok"].add(t + "_slot")
                    if cons_free:
                        o["ok"].add(t + "_cslot")
    unb = {k: [] for k in KINDS}
    for sid, o in sorted(seen.items()):
        if sid in bought_ids:
            continue
        unb.setdefault(kind(o["c"]), []).append(o)
    exit_dollars = vis["rows"][-1]["$"]
    return {"buys": buys, "unb": unb, "rerolls": rerolls, "reroll_spend": reroll_spend, "seen": seen, "bought": bought_ids,
            "surplus_in": vis["in"] - vis["cap"], "max_surplus": max((r["$"] - r["cap"] for r in shop_rows), default=0),
            "exit_last_row": exit_dollars}


def blind_entries(g: dict) -> list[int]:
    return [int(b["entry_step"]) for b in g["blinds"]]


def fate(g: dict, sid: int, i_buy: int, end_ids: set) -> tuple[str, int]:
    """(fate, blinds on the board before leaving): sold (agent SellJoker of that sort_id), gone (not on the end board,
    no sale), held (on the end board)."""
    for r in g["probe"]:
        if r["ph"] != "end" and r["i"] > i_buy and r["a"] == SELL_J and r.get("tg", {}).get("id") == sid:
            nb = sum(1 for e in blind_entries(g) if i_buy < e <= r["i"])
            return "sold", nb
    nb = sum(1 for e in blind_entries(g) if e > i_buy)
    return ("held" if sid in end_ids else "gone"), nb


def summarize(games: list[dict]) -> list[str]:
    out = []
    w = out.append
    w(f"shop19 money facts: {len(games)} games; copies {sorted({g['copy'] for g in games})}; arm(s) "
      f"{sorted({g['arm'] for g in games})}; deals {min(g['seed'] for g in games)}-{max(g['seed'] for g in games)}")
    eng = {json.dumps(g['identity']['engine'], sort_keys=True) for g in games}
    w(f"engine identities: {len(eng)}  {sorted(eng)[0] if eng else ''}")
    models = sorted({(g['copy'], g['identity']['model_sha256'][:8]) for g in games})
    w(f"models (copy, sha256 prefix): {models}")
    outc = collections.Counter(g["game_end"][0]["outcome"] if g["game_end"] else "?" for g in games)
    w(f"outcomes: {dict(sorted(outc.items()))}; mean blinds beaten "
      f"{np.mean([sum(1 for b in g['blinds'] if b['outcome'] == 'beaten') for g in games]):.3f}")
    for k in COPIES:
        gs = [g for g in games if g["copy"] == k]
        if gs:
            w(f"  s{k}: games {len(gs)}, mean blinds beaten {np.mean([sum(1 for b in g['blinds'] if b['outcome'] == 'beaten') for g in gs]):.3f}, "
              f"won {sum(1 for g in gs if g['game_end'] and g['game_end'][0]['outcome'] == 'won')}")
    # probe vs controller visit count
    mism = sum(1 for g in games if len(visits_of(g)) != len(g["row"]["visits"]))
    w(f"check: probe visits == ShopController visits in {len(games) - mism}/{len(games)} games")
    if mism:
        FAILS.append("visit count")
    mism_d = sum(1 for g in games for v, cv in zip(visits_of(g), g["row"]["visits"]) if v["in"] != cv["dollars_in"] or v["ante"] != cv["ante"])
    w(f"check: probe visit (ante, entry dollars) == ShopController's: mismatches {mism_d}")
    if mism_d:
        FAILS.append("visit ante or dollars")
    names = {BUY: "BuyCard", BUY_USE: "BuyAndUse", REDEEM: "RedeemVoucher", OPEN: "OpenBooster", PICK: "PickPackCard",
             SELL_J: "SellJoker", SELL_C: "SellConsumable", USE_C: "UseConsumable"}
    n_cmp = n_bad = n_len = 0
    for g in games:
        ev = [(e["action"], e["key"]) for e in g["events"] if e["phase"] in ("shop", "pack_opening") and e["action"] in names.values()]
        pr = [(names[r["a"]], r.get("tg", {}).get("k", "")) for r in g["probe"]
              if r["ph"] in ("shop", "pack_opening") and r["a"] in names]
        if len(ev) != len(pr):
            n_len += 1
        for (ea, ek), (pa, pk) in zip(ev, pr):
            if ek:
                n_cmp += 1
                n_bad += (ea, ek) != (pa, pk)
    w(f"check: probe target (action, key) == events stream (shop / pack phases, events with a key): {n_cmp - n_bad}/{n_cmp} "
      f"agree; games with a different count of such actions: {n_len}")
    if n_bad or n_len:
        FAILS.append("probe targets vs events")
    n_cmp = n_bad = 0
    bad_ex = []
    for g in games:
        pr = g["probe"]
        for r, nx in zip(pr, pr[1:]):
            if r["ph"] == "shop" and nx["i"] == r["i"] + 1 and nx["ph"] in ("shop", "pack_opening") and (
                    (r["a"] in (BUY, BUY_USE, REDEEM, OPEN) and "tg" in r) or r["a"] == REROLL):
                cost = r["rc"] if r["a"] == REROLL else r["tg"]["c"]
                n_cmp += 1
                if nx["$"] != r["$"] - cost:
                    n_bad += 1
                    if len(bad_ex) < 5:
                        bad_ex.append((g["copy"], g["seed"], r["i"], names.get(r["a"], r["a"]), r.get("tg", {}).get("k"), r["$"], cost, nx["$"]))
    w(f"check: dollars after a shop buy / redeem / open / reroll == before - recorded cost: {n_cmp - n_bad}/{n_cmp}; "
      f"examples of the others (copy, deal, step, action, key, $ before, cost, $ after): {bad_ex}")
    if n_bad:
        FAILS.append("dollars after a buy")
    n_tag = sum(1 for g in games for r in g["probe"] if r["ph"] == "pack_opening" and r.get("v", 0) == 0)
    w(f"   pack steps outside a shop visit (tag packs, visit 0, left out of the visit tables): {n_tag}")

    V = []                      # (game, visit, analysis)
    for g in games:
        for v in visits_of(g):
            V.append((g, v, analyse_visit(v)))
    late = [(g, v, a) for g, v, a in V if v["ante"] >= 4]
    antes = sorted({v["ante"] for _, v, _ in late})

    # ---------------------------------------------------------------- 0. sanity: visits by ante (shop17 6.5 shape)
    w("")
    w("0. Shop visits by ante (visit ante = round_resets.ante at the visit's first shop step, as ShopController counts)")
    w("   ante | visits | med $ in | med cap | med surplus in ($ in - cap) | share surplus > 0 | rerolls/visit | "
      "joker buys/visit | other buys/visit | med $ last shop step | full board at entry")
    for an in sorted({v["ante"] for _, v, _ in V}):
        xs = [(g, v, a) for g, v, a in V if v["ante"] == an]
        w(f"   {an} | {len(xs)} | {med([v['in'] for _, v, _ in xs])} | {med([v['cap'] for _, v, _ in xs])} | "
          f"{med([a['surplus_in'] for _, _, a in xs])} | {pct(sum(1 for _, _, a in xs if a['surplus_in'] > 0), len(xs))} | "
          f"{np.mean([a['rerolls'] for _, _, a in xs]):.2f} | {np.mean([a['buys']['Joker'] for _, _, a in xs]):.2f} | "
          f"{np.mean([sum(a['buys'].values()) - a['buys']['Joker'] for _, _, a in xs]):.2f} | "
          f"{med([a['exit_last_row'] for _, _, a in xs])} | {pct(sum(1 for _, v, _ in xs if v['nj'] >= v['js']), len(xs))}")
    caps = collections.Counter(v["cap"] for _, v, _ in late)
    w(f"   interest caps seen at Ante 4+ visits: {dict(sorted(caps.items()))}")

    # ---------------------------------------------------------------- 1. surplus and unbought offers
    w("")
    w("1. What the surplus could buy (Ante 4+ visits). An offer = one sort_id shown at any shop step of the visit "
      "(rerolls show new ones). 'aff' = cost <= dollars at some shop step; 'surplus-aff' = cost <= dollars - interest "
      "cap at some shop step. Unbought = the agent never bought / opened / redeemed it.")
    w("1a. Per visit, share of visits with at least one unbought surplus-affordable offer of the kind, and mean count per "
      "visit (pooled over copies)")
    hdr = "   ante | visits | " + " | ".join(KINDS)
    w(hdr)
    for an in antes:
        xs = [a for _, v, a in late if v["ante"] == an]
        cells = []
        for k in KINDS:
            n_any = sum(1 for a in xs if any(o["aff_s"] for o in a["unb"].get(k, [])))
            mean_n = np.mean([sum(1 for o in a["unb"].get(k, []) if o["aff_s"]) for a in xs])
            cells.append(f"{100 * n_any / len(xs):.0f}% ({mean_n:.2f})")
        w(f"   {an} | {len(xs)} | " + " | ".join(cells))
    xs = [a for _, _, a in late]
    w("   all 4+ | " + str(len(xs)) + " | " + " | ".join(
        f"{100 * sum(1 for a in xs if any(o['aff_s'] for o in a['unb'].get(k, []))) / len(xs):.0f}%" for k in KINDS))
    w("1b. Per copy and ante (any shop step): visits; median surplus at entry; share with unbought surplus-affordable "
      "Joker (with a free slot or negative) / Planet / Planet of the most played hand / Voucher / Celestial pack / any Tarot or Spectral")
    for k, an in [(k, an) for k in COPIES for an in (*antes, "4+")]:
        ys = [(v, a) for g, v, a in late if g["copy"] == k and (an == "4+" or v["ante"] == an)]
        if not ys:
            continue
        f = lambda pred: pct(sum(1 for v, a in ys if pred(v, a)), len(ys))  # noqa: E731
        w(f"   s{k} ante {an}: visits {len(ys)}; med surplus {med([a['surplus_in'] for _, a in ys])}; "
          f"joker+slot {f(lambda v, a: any(o['aff_s'] and o['aff_s_slot'] for o in a['unb']['Joker']))}; "
          f"joker any {f(lambda v, a: any(o['aff_s'] for o in a['unb']['Joker']))}; "
          f"planet {f(lambda v, a: any(o['aff_s'] for o in a['unb']['Planet']))}; "
          f"planet=mp {f(lambda v, a: any(o['aff_s'] and o['c']['ht'] == v['mp'] for o in a['unb']['Planet']))}; "
          f"voucher {f(lambda v, a: any(o['aff_s'] for o in a['unb']['Voucher']))}; "
          f"celestial {f(lambda v, a: any(o['aff_s'] for o in a['unb']['pack_celestial']))}; "
          f"tarot/spectral {f(lambda v, a: any(o['aff_s'] for o in a['unb']['Tarot'] + a['unb']['Spectral']))}")
    w("1c. Jokers: unbought surplus-affordable joker offers at Ante 4+ visits, and whether a slot was free when it was "
      "surplus-affordable")
    j_all = [o for _, _, a in late for o in a["unb"]["Joker"] if o["aff_s"]]
    w(f"   offers {len(j_all)}; with a free slot (or negative) at a surplus-affordable step {pct(sum(1 for o in j_all if o['aff_s_slot']), len(j_all))}")
    w(f"   board at visit entry, Ante 4+: full (jokers >= slots) {pct(sum(1 for _, v, _ in late if v['nj'] >= v['js']), len(late))}; "
      f"jokers held {qs([v['nj'] for _, v, _ in late])}")
    w(f"   joker offer prices (unbought, surplus-affordable): {qs([o['c']['c'] for o in j_all])}")
    w("1d. Planets: unbought surplus-affordable Planet offers at Ante 4+ visits")
    p_all = [(v, o) for _, v, a in late for o in a["unb"]["Planet"] if o["aff_s"]]
    w(f"   offers {len(p_all)}; matching the visit's most played hand {pct(sum(1 for v, o in p_all if o['c']['ht'] == v['mp']), len(p_all))}; "
      f"consumable slot free at a surplus-affordable step {pct(sum(1 for v, o in p_all if o['aff_s_cslot']), len(p_all))}")
    w(f"   price {qs([o['c']['c'] for _, o in p_all])}")
    mp_c = collections.Counter(v["mp"] for _, v, _ in late)
    w(f"   most played hand at Ante 4+ visits: {dict(mp_c.most_common())}")
    ht_c = collections.Counter(o["c"]["ht"] for _, o in p_all)
    w(f"   unbought surplus-affordable Planets by hand type: {dict(ht_c.most_common())}")
    w("1e. Vouchers: unbought surplus-affordable voucher offers at Ante 4+ visits, by key")
    vo = [o for _, _, a in late for o in a["unb"]["Voucher"] if o["aff_s"]]
    w(f"   offers {len(vo)} (a voucher stays in the shop for the whole ante, so it repeats across that ante's visits): "
      f"{dict(collections.Counter(o['c']['k'] for o in vo).most_common())}")
    w(f"   price {qs([o['c']['c'] for o in vo])}")
    w("1f. Booster packs: unbought surplus-affordable packs at Ante 4+ visits, by family; price")
    for fam in ("pack_celestial", "pack_arcana", "pack_buffoon", "pack_spectral", "pack_standard"):
        ps = [o for _, _, a in late for o in a["unb"][fam] if o["aff_s"]]
        w(f"   {fam}: {len(ps)} offers; price {qs([o['c']['c'] for o in ps])}; keys {dict(collections.Counter(o['c']['k'] for o in ps).most_common(4))}")
    w("1g. Rerolls at Ante 4+ visits")
    w(f"   rerolls per visit {qs([a['rerolls'] for _, _, a in late])}; reroll spend per visit {qs([a['reroll_spend'] for _, _, a in late])}")
    w(f"   visits with no reroll although surplus at entry >= the first reroll cost: "
      f"{pct(sum(1 for _, v, a in late if a['rerolls'] == 0 and a['surplus_in'] >= v['first']['rc']), len(late))}")
    w(f"   rerolls the surplus at entry could pay at the first reroll cost, before reaching the cap (floor(surplus / "
      f"cost), cost rising $1 per reroll): {qs([n_rerolls(a['surplus_in'], v['first']['rc']) for _, v, a in late])}")
    w("1i. Was the action legal for the agent? Unbought surplus-affordable offers at Ante 4+ visits whose buy / redeem / "
      "open action was in the agent's mask at a surplus-affordable shop step; and the action table's entries per type at "
      "the visits' first shop step")
    for k in KINDS:
        os_ = [o for _, _, a in late for o in a["unb"].get(k, []) if o["aff_s"]]
        if os_:
            w(f"   {k}: legal {pct(sum(1 for o in os_ if o['legal_s']), len(os_))}")
    tbs = collections.Counter()
    for _, v, _ in late:
        for t, n in (v["first"].get("tb") or {}).items():
            tbs[(int(t), n)] += 1
    w(f"   (type, entries in the table): visits {dict(sorted(tbs.items()))}  [types: 5 Reroll, 8 BuyCard, 9 SellJoker, "
      f"12 RedeemVoucher, 13 OpenBooster, 22 BuyAndUse]")
    lgc = collections.Counter()
    nrows = 0
    for _, v, _ in late:
        for r in v["rows"]:
            if r["ph"] == "shop":
                nrows += 1
                for t in (r.get("lg") or {}):
                    lgc[int(t)] += 1
    w(f"   Ante 4+ shop steps {nrows}; steps with at least one legal entry of type: {dict(sorted(lgc.items()))}")
    w("1h. Unbought offers affordable from all money (not only the surplus), Ante 4+, share of visits")
    w("   " + " | ".join(f"{k} {100 * sum(1 for _, _, a in late if any(o['aff'] for o in a['unb'].get(k, []))) / len(late):.0f}%" for k in KINDS))

    # ---------------------------------------------------------------- 2. no-slot purchases, levels, consumables
    w("")
    w("2. Purchases that need no joker slot")
    w("2a. Agent buys per visit by kind and ante (shop BuyCard / BuyAndUse / RedeemVoucher / OpenBooster)")
    w("   ante | visits | " + " | ".join(KINDS))
    for an in sorted({v["ante"] for _, v, _ in V}):
        xs = [a for _, v, a in V if v["ante"] == an]
        w(f"   {an} | {len(xs)} | " + " | ".join(f"{np.mean([a['buys'][k] for a in xs]):.3f}" for k in KINDS))
    for k in COPIES:
        ys = [a for g, v, a in late if g["copy"] == k]
        if ys:
            w(f"   s{k} Ante 4+: " + " | ".join(f"{kk} {np.mean([a['buys'][kk] for a in ys]):.3f}" for kk in KINDS))
    w("   Planet buys: with BuyAndUse (used at once) vs BuyCard (into a slot): " + str(dict(collections.Counter(
        ("BuyAndUse" if r["a"] == BUY_USE else "BuyCard") for g in games for r in g["probe"]
        if r["ph"] == "shop" and r["a"] in (BUY, BUY_USE) and r.get("tg", {}).get("s") == "Planet"))))
    w("   Planet offers seen at Ante 4+ visits (any price), bought share: " + pct(
        sum(1 for _, _, a in late for sid, o in a["seen"].items() if kind(o["c"]) == "Planet" and sid in
            a["bought"]), sum(1 for _, _, a in late for o in a["seen"].values() if kind(o["c"]) == "Planet")))
    for lab, sel in (("matching the visit's most played hand", lambda v, o: o["c"]["ht"] == v["mp"]),
                     ("other hand types", lambda v, o: o["c"]["ht"] != v["mp"])):
        sh = [(a, sid) for _, v, a in late for sid, o in a["seen"].items() if kind(o["c"]) == "Planet" and sel(v, o)]
        w(f"   Planet offers at Ante 4+ visits {lab} (any price): bought {pct(sum(1 for a, sid in sh if sid in a['bought']), len(sh))}")
    bought_ht = collections.Counter("most played" if r["tg"]["ht"] == v["mp"] else "other" for _, v, a in late
                                    for r in v["rows"] if r["ph"] == "shop" and r["a"] in (BUY, BUY_USE) and r.get("tg", {}).get("s") == "Planet")
    w(f"   Planets the agent bought at Ante 4+ visits, by match to the most played hand: {dict(sorted(bought_ht.items()))}")
    bu_full = sum(1 for g in games for r in g["probe"] if r["ph"] == "shop" and r["a"] == BUY_USE
                  and r.get("tg", {}).get("s") == "Planet" and len(r["cons"]) >= r["cs"])
    w(f"   BuyAndUse of a Planet needs no consumable slot; taken with both slots full: {bu_full} times")
    w("2b. Level of the most played hand (at the visit's first shop step), by ante; and Planets used before the visit")
    w("   ante | visits | most played level: med, share level 1, share >= 3, max | Planets used in the game before this "
      "visit (consumeable_usage): med, share 0")
    for an in sorted({v["ante"] for _, v, _ in V}):
        xs = [v for _, v, _ in V if v["ante"] == an and v["mp"]]
        lvls = [v["lv"][v["mp"]][0] for v in xs]
        pu = [planets_used(v["first"].get("cu") or {}) for v in xs]
        w(f"   {an} | {len(xs)} | med {med(lvls)}, L1 {pct(sum(1 for x in lvls if x == 1), len(lvls))}, "
          f">=3 {pct(sum(1 for x in lvls if x >= 3), len(lvls))}, max {max(lvls) if lvls else '-'} | "
          f"{med(pu)}, {pct(sum(1 for x in pu if x == 0), len(pu))}")
    for k in COPIES:
        xs = [v for g, v, _ in V if g["copy"] == k and v["ante"] >= 6 and v["mp"]]
        lv = [v["lv"][v["mp"]][0] for v in xs]
        w(f"   s{k} Ante 6+: most played level {qs(lv)}; L1 {pct(sum(1 for x in lv if x == 1), len(lv))}")
    ends = [(g, next(r for r in g["probe"] if r["ph"] == "end")) for g in games if any(r["ph"] == "end" for r in g["probe"])]
    w("2c. Game end (all games): consumables used, by set (consumeable_usage totals), vouchers redeemed, consumables held")
    pl_used = [used_of_set((e["cu"] or {}).get("by_key") or {}, "Planet") for g, e in ends]
    w(f"   Planets used per game {qs(pl_used)}; games with 0 Planets used {pct(sum(1 for x in pl_used if x == 0), len(pl_used))}")
    tar = [used_of_set((e["cu"] or {}).get("by_key") or {}, "Tarot") for g, e in ends]
    spc = [used_of_set((e["cu"] or {}).get("by_key") or {}, "Spectral") for g, e in ends]
    w(f"   Tarots used per game {qs(tar)}; Spectrals used {qs(spc)}")
    w(f"   vouchers redeemed per game {qs([len(e['uv']) for g, e in ends])}; keys {dict(collections.Counter(k for g, e in ends for k in e['uv']).most_common(8))}")
    w(f"   consumables held at game end {qs([len(e['cons']) for g, e in ends])}; keys {dict(collections.Counter(c['k'] for g, e in ends for c in e['cons']).most_common(8))}")
    w("   final level of the game's most played hand (end row): " + qs([e["lv"][most_played(e["lv"])][0] for g, e in ends if most_played(e["lv"])]))
    late_end = [(g, e) for g, e in ends if e["ante"] >= 6]
    w("   same, games ending at Ante 6+: " + qs([e["lv"][most_played(e["lv"])][0] for g, e in late_end if most_played(e["lv"])]))
    w("2d. Fate of bought consumables (shop BuyCard of a Planet / Tarot / Spectral into a slot; any ante, then Ante 4+)")
    for lab, amin in (("any ante", 0), ("Ante 4+", 4)):
        fates = collections.Counter()
        waits = []
        for g in games:
            for r in g["probe"]:
                if r["ph"] == "shop" and r["a"] == BUY and r.get("tg", {}).get("s") in ("Planet", "Tarot", "Spectral") and r["ante"] >= amin:
                    sid, f_, wt = r["tg"]["id"], None, None
                    for r2 in g["probe"]:
                        if r2["ph"] != "end" and r2["i"] > r["i"] and r2.get("tg", {}).get("id") == sid and r2["a"] in (USE_C, SELL_C):
                            f_ = "used" if r2["a"] == USE_C else "sold"
                            wt = sum(1 for e in blind_entries(g) if r["i"] < e <= r2["i"])
                            break
                    if f_ is None:
                        endr = next((x for x in g["probe"] if x["ph"] == "end"), None)
                        f_ = "held at end" if endr and any(c["id"] == sid for c in endr["cons"]) else "gone"
                    fates[(r["tg"]["s"], f_)] += 1
                    if wt is not None and f_ == "used":
                        waits.append(wt)
        w(f"   {lab}: {dict(sorted(fates.items()))}; blinds between buy and use {qs(waits)}")
    w("2e. Consumable slots at Ante 4+ visit entry: full (held >= slots) " + pct(
        sum(1 for _, v, _ in late if len(v["first"]["cons"]) >= v["first"]["cs"]), len(late)) +
        "; held keys " + str(dict(collections.Counter(c["k"] for _, v, _ in late for c in v["first"]["cons"]).most_common(8))))

    # ---------------------------------------------------------------- 3. late joker buys: kept or sold
    w("")
    w("3. Joker buys (the agent's shop BuyCard of a Joker; and Buffoon-pack picks): fate and blinds on the board before a "
      "sale. 'within k' = sold after at most k blinds entered since the buy. 'cond within k' = the same share among buys "
      "followed by at least k blind entries (late buys have few blinds left, so 'held to end' is censored).")
    for amin, alab in ((1, "all antes"), (4, "Ante 4+")):
        for lab, acts, ph in (("shop buys", (BUY, BUY_USE), "shop"), ("pack picks", (PICK,), "pack_opening")):
            for k in (*COPIES, None):
                rows = []
                for g in games:
                    if k is not None and g["copy"] != k:
                        continue
                    endr = next((x for x in g["probe"] if x["ph"] == "end"), None)
                    end_ids = {j["id"] for j in (endr or {}).get("jk", [])}
                    for r in g["probe"]:
                        if r["ph"] == ph and r["a"] in acts and r.get("tg", {}).get("s") == "Joker" and r["ante"] >= amin:
                            f_, nb = fate(g, r["tg"]["id"], r["i"], end_ids)
                            later = sum(1 for e in blind_entries(g) if e > r["i"])
                            rows.append((f_, nb, later))
                n = len(rows)
                if not n:
                    continue
                sold = [nb for f_, nb, _ in rows if f_ == "sold"]
                cond = []
                for kk in (1, 3):
                    elig = [(f_, nb) for f_, nb, later in rows if later >= kk]
                    cond.append(f"cond within {kk} {pct(sum(1 for f_, nb in elig if f_ == 'sold' and nb <= kk), len(elig))}")
                w(f"   {alab} {lab} {'s' + str(k) if k else 'pooled'}: n {n}; sold within 1 {pct(sum(1 for x in sold if x <= 1), n)}; "
                  f"within 3 {pct(sum(1 for x in sold if x <= 3), n)}; ever sold {pct(len(sold), n)}; gone without sale "
                  f"{pct(sum(1 for f_, _, _ in rows if f_ == 'gone'), n)}; held to end {pct(sum(1 for f_, _, _ in rows if f_ == 'held'), n)}; "
                  + "; ".join(cond) + f"; blind entries after the buy {qs([later for _, _, later in rows])}")
    w("   shop17 comparison (diagnosis.md follow-up 3, deals 900000-900399, all antes): OSAO rule buys n 939: within 1 30%, "
      "within 3 52%, ever sold 67%, held 33%; AO agent shop buys (other keys) n 7,262: 4% / 11% / 32% / 60%.")

    # ---------------------------------------------------------------- 4. exposure of candidate spends
    w("")
    w("4. Exposure: Ante 4+ visits and games where a candidate spend was available from the surplus (cost <= $ - interest "
      "cap) and not taken by the agent in that visit. Three timings: at the visit's first shop step (what a rule acting "
      "on entry would see), at its last shop step (a rule acting at exit, after the agent's own actions), at any shop step.")
    cands = {
        "Planet of the most played hand": ("Planet", "", lambda v, o: o["c"]["ht"] == v["mp"]),
        "  same, consumable slot free": ("Planet", "_cslot", lambda v, o: o["c"]["ht"] == v["mp"]),
        "any Planet": ("Planet", "", None),
        "Celestial pack": ("pack_celestial", "", None),
        "any booster pack": ("pack_", "", None),
        "Voucher": ("Voucher", "", None),
        "Joker into a free slot (or negative)": ("Joker", "_slot", None),
        "Tarot or Spectral": ("TS", "", None),
    }

    def offers_of(a, kd):
        if kd == "TS":
            return a["unb"]["Tarot"] + a["unb"]["Spectral"]
        if kd == "pack_":
            return [o for kk in KINDS if kk.startswith("pack_") for o in a["unb"][kk]]
        return a["unb"][kd]

    for name, (kd, cond, extra) in cands.items():
        for when in ("first", "last", "any"):
            def pred(v, a, kd=kd, cond=cond, extra=extra, when=when):
                return any((when + cond) in o["ok"] and (extra is None or extra(v, o)) for o in offers_of(a, kd))
            cells = []
            for k in COPIES:
                ys = [(g, v, a) for g, v, a in late if g["copy"] == k]
                gids = {g["seed"] for g, v, a in ys if pred(v, a)}
                cells.append(f"s{k} {sum(1 for g, v, a in ys if pred(v, a))}/{len(ys)} v, {len(gids)} g")
            nv = sum(1 for g, v, a in late if pred(v, a))
            ng = len({(g["copy"], g["seed"]) for g, v, a in late if pred(v, a)})
            first_ante = collections.Counter()
            seen_g = set()
            for g, v, a in late:
                if pred(v, a) and (g["copy"], g["seed"]) not in seen_g:
                    seen_g.add((g["copy"], g["seed"]))
                    first_ante[v["ante"]] += 1
            w(f"   {name} [{when}]: {pct(nv, len(late))} visits; {ng}/{len(games)} games; first such visit by ante "
              f"{dict(sorted(first_ante.items()))}; " + "; ".join(cells))
    games_late = len({(g["copy"], g["seed"]) for g, v, a in late})
    w(f"   games with any Ante 4+ visit: {games_late}/{len(games)}")
    return out


_CC: dict = {}


def _centers_cache() -> dict:
    if not _CC:
        _CC.update(_centers())
    return _CC


def used_of_set(by_key: dict, s: str) -> int:
    """Consumables of set s used, from consumeable_usage.by_key (values may be counts or {count: n} dicts)."""
    C = _centers_cache()
    tot = 0
    for k, n in by_key.items():
        if (C.get(k) or {}).get("set") == s:
            tot += int(n.get("count", 0)) if isinstance(n, dict) else int(n)
    return tot


def planets_used(by_key: dict) -> int:
    return used_of_set(by_key, "Planet")


def n_rerolls(surplus: int, cost: int) -> int:
    n, c, s = 0, max(cost, 1), surplus
    while s >= c and n < 100:
        s -= c
        c += 1
        n += 1
    return n


def cmd_summarize(a) -> None:
    games = load(a.dir)
    for g in games:
        if not (ALLOWED[0] <= g["seed"] <= ALLOWED[1]):
            raise SystemExit(f"game on deal {g['seed']} outside the allowed block")
    lines = summarize(games)
    me = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:8]
    text = f"[shop19_money_facts.py sha256 {me}]\n" + "\n".join(lines) + "\n"
    if a.out:
        Path(a.out).write_text(text)
    print(text, end="")
    if FAILS:
        sys.exit("checks failed: " + ", ".join(FAILS))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("play")
    q.add_argument("--agents", nargs="+", required=True)
    q.add_argument("--arm", default="AO")
    q.add_argument("--first", type=int, required=True)
    q.add_argument("--n", type=int, required=True)
    q.add_argument("--chunk", type=int, default=25)
    q.add_argument("--workers", type=int, default=6)
    q.add_argument("--out", required=True)
    c = sub.add_parser("check")
    c.add_argument("--dir", required=True)
    c.add_argument("--panel-out", required=True)
    s = sub.add_parser("summarize")
    s.add_argument("--dir", required=True)
    s.add_argument("--out", default=None)
    a = p.parse_args()
    {"play": cmd_play, "check": cmd_check, "summarize": cmd_summarize}[a.cmd](a)


if __name__ == "__main__":
    main()
