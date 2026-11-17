"""shop17 facts stage: failure diagnosis of the fixed agents shop13c_s1-s3 (+ov2) under AO and OSAO on NON-PANEL deals
(notes/decisions/handoff.md, shop16 close "Next"). Reads finished results.json files only; plays nothing, trains
nothing, never calls git. Deterministic (sorted iteration, no clock).

    shop17_diagnose.py --results R1.json [R2.json ...] [--deals 900000 900399] [--arms AO OSAO]
                       [--compare-obelisk CAL.txt] [--out diagnosis.txt]

Inputs: shop16's calibration results (deals 900000-900099, arms AO FSAO OSAO; only AO and OSAO are read) and shop17's
step A results (900100-900399, arms OSAO AO). Refused: a file with seed_offset below 900000, any game on a panel deal
(100000-100299) or at or above 910000 (kept unseen). Each (copy, arm) must hold every deal of --deals exactly once.

Sections (numbers as in the shop17 brief):
1. Where games end: final blind (ante x slot), boss key at the lost blind with loss rate per boss faced against the
   base rate of boss blinds at the same ante (observed / expected), shortfall chips / target, hands and discards left,
   jokers on the lost blind's entry board, dollars at the last shop and at the lost blind; paired OSAO vs AO:
   earlier / same / later, the first rule action (oh_log row 1) of the changed games, the first differing blind row
   checked against that action's blinds_done.
2. Rule-bought xMult jokers (OSAO oh_log buy_xmult rows): blinds held, fate (agent shop sale, in-blind sale, gone with
   no sale event, held to the end), and per key the condition where the recorded data allows it (hand-type jokers from
   hand_type containment, Obelisk grow / reset, Acrobat last hand of the blind, Card Sharp repeated hand type in the
   blind, Baseball Uncommon jokers on the entry board, scaling jokers from board x_mult with event cross-checks).
3. Sales (oh_log sell rows): sold key, class, ability at sale (end board of blind blinds_done), the deal's blinds
   OSAO - AO by class, and score per hand in the 3 blinds after the swap against AO on the same deal and blind_no.
4. Obelisk: per game the lead sequence, resets, board x_mult reached, reconstructed x_mult checked against the board;
   the shop16 tracking lines reproduced on 900000-900099 when --compare-obelisk is given.
5. Other: hand types at Ante 6+ on lost vs beaten blinds, chips and mult per hand on lost vs beaten blinds at the same
   ante, shop activity in the last three shops.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import owner_habits_rule as ohr  # noqa: E402
import shop16_check as s16  # noqa: E402

COPIES = (1, 2, 3)
PANEL_LO, PANEL_HI, UNSEEN_FROM, NONPANEL_FROM = 100_000, 100_299, 910_000, 900_000
SLOTS = ("Small", "Big", "Boss")
HAND_JOKERS = ohr.HAND_TRIGGER
UNOBSERVABLE = {
    "j_photograph": "first face card scored: the hand rows carry no cards",
    "j_idol": "a card of the round's rank and suit scored: no cards in the hand rows",
    "j_bloodstone": "Hearts scored and a 1-in-2 roll: no cards, no roll in the records",
    "j_blackboard": "every held card a Spade or Club: held cards not recorded",
    "j_ancient": "a card of the round's suit scored: no cards in the hand rows",
    "j_seeing_double": "a Club and another suit scored: no cards in the hand rows",
    "j_cavendish": "always on while held (no condition); its 1-in-1000 extinction shows as 'gone, no sale event'",
    "j_flower_pot": "all four suits scored: no cards in the hand rows",
    "j_baron": "Kings held in hand: held cards not recorded",
    "j_hit_the_road": "Jacks discarded this round: x_mult resets at round end before the end board is read (all readings 1)",
    "j_loyalty_card": "mechanical: x4 on every 6th hand held (engine joker/mod.rs loyalty_card); not a play condition",
}


# ------------------------------------------------------------------------------------------------ helpers
def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def board(x) -> list[dict]:
    return s16._board(x)


def keys(x) -> list[str]:
    return [j.get("key") for j in board(x)]


def q(xs, fmt="{:.2f}") -> str:
    xs = [float(x) for x in xs]
    if not xs:
        return "n 0"
    p = np.percentile(xs, [25, 50, 75])
    return (f"n {len(xs)} mean {fmt.format(sum(xs) / len(xs))} q25 {fmt.format(p[0])} med {fmt.format(p[1])} "
            f"q75 {fmt.format(p[2])}")


def sh(n, d) -> str:
    return f"{n}/{d} ({n / d:.2f})" if d else f"{n}/0"


def copy_of(agent: str) -> int:
    return int(agent.split("_s")[1].split("+")[0])


def lost_blind(g: dict) -> dict | None:
    b = g["blinds"]
    return b[-1] if b and b[-1]["outcome"] == "lost" else None


def held_hands_of_blind(g: dict, bno: int) -> list[dict]:
    return [h for h in g["hands_by_blind"].get(bno, []) if not int(h["null"])]


def ability(j: dict) -> dict:
    return j.get("ability") or {}


def ability_text(j: dict) -> str:
    a = ability(j)
    parts = []
    for k in ("x_mult", "mult", "t_mult", "t_chips", "extra"):
        v = a.get(k)
        if k == "x_mult" and v in (1, 1.0, None):
            continue
        if v in (0, None, "", 0.0):
            continue
        parts.append(f"{k}={json.dumps(v, sort_keys=True) if isinstance(v, dict) else v}")
    return " ".join(parts) or "-"


def rarity_table() -> dict[str, int]:
    try:
        import rust_shop_state as rss
        return {k: int(v["rarity"]) for k, v in rss._centers().items() if isinstance(v, dict) and "rarity" in v}
    except Exception as e:  # pragma: no cover - reported in the output
        print(f"(rarity table unavailable: {e!r})", file=sys.stderr)
        return {}


# ------------------------------------------------------------------------------------------------ loading
def load(paths: list[Path], arms: tuple[str, ...], lo: int, hi: int) -> tuple[dict, list[str]]:
    """{(copy, arm): {seed: game}} over deals lo..hi, plus header lines (inputs, identities)."""
    games: dict = collections.defaultdict(dict)
    ident: dict = collections.defaultdict(dict)
    head = []
    for p in paths:
        data = json.loads(p.read_text())
        off, n = int(data["seed_offset"]), int(data["n"])
        if off < NONPANEL_FROM or off + n - 1 >= UNSEEN_FROM:
            raise SystemExit(f"REFUSED {p}: deals {off}..{off + n - 1} are not inside {NONPANEL_FROM}..{UNSEEN_FROM - 1}")
        head.append(f"input {p} sha256 {sha256(p)} deals {off}..{off + n - 1} thresholds "
                    f"{json.dumps(data.get('thresholds'), sort_keys=True)}")
        for job in data["results"]:
            if job["arm"] not in arms:
                continue
            k, arm = copy_of(job["agent"]), job["arm"]
            ident[(k, arm)][str(p)] = json.dumps({"identity": job.get("identity"), "th": data.get("thresholds")},
                                                 sort_keys=True)
            bs = {}
            for name in ("rows", "blinds", "hands", "oh_log", "events", "hand_events", "game_end"):
                for r in job.get(name) or []:
                    s = int(r["seed"])
                    if PANEL_LO <= s <= PANEL_HI or s >= UNSEEN_FROM or s < NONPANEL_FROM:
                        raise SystemExit(f"REFUSED {p}: {job['agent']} {arm} {name} holds deal {s}")
                    bs.setdefault(s, collections.defaultdict(list))[name].append(r)
            for s, d in bs.items():
                if not lo <= s <= hi:
                    continue
                if s in games[(k, arm)]:
                    raise SystemExit(f"deal {s} twice for copy {k} arm {arm}")
                if len(d["rows"]) != 1:
                    raise SystemExit(f"deal {s} copy {k} arm {arm}: {len(d['rows'])} game rows")
                g = {"seed": s, "row": d["rows"][0], "blinds": sorted(d["blinds"], key=lambda b: int(b["blind_no"])),
                     "hands": d["hands"], "oh_log": sorted(d["oh_log"], key=lambda e: int(e["step"])),
                     "events": d["events"], "hand_events": d["hand_events"], "game_end": d["game_end"]}
                g["hands_by_blind"] = collections.defaultdict(list)
                for h in g["hands"]:
                    g["hands_by_blind"][int(h["blind_no"])].append(h)
                games[(k, arm)][s] = g
    for k in COPIES:
        for arm in arms:
            have = sorted(games[(k, arm)])
            if have != list(range(lo, hi + 1)):
                raise SystemExit(f"copy {k} arm {arm}: deals {have[:1]}..{have[-1:]} ({len(have)}), expected {lo}..{hi}")
            ids = ident[(k, arm)]
            same = len(set(ids.values())) == 1
            head.append(f"identity+thresholds copy {k} {arm} across {len(ids)} input file(s): "
                        f"{'EQUAL' if same else 'NOT EQUAL'}")
            if not same:
                a = [json.loads(v) for v in ids.values()]
                diff = sorted(x for x in set(a[0]["identity"]) | set(a[1]["identity"])
                              if a[0]["identity"].get(x) != a[1]["identity"].get(x))
                head.append(f"   differing identity keys: {diff}")
    return games, head


# ------------------------------------------------------------------------------------------------ 1. where games end
def section1(G: dict, arms, out: list[str]) -> None:
    out.append("=" * 100)
    out.append("1. WHERE GAMES END")
    for arm in arms:
        out.append(f"--- arm {arm}")
        # validity of the 'lost blind' reading
        bad = collections.Counter()
        for k in COPIES:
            for s, g in sorted(G[(k, arm)].items()):
                ge = g["game_end"][0]["outcome"] if g["game_end"] else "none"
                lb = lost_blind(g)
                won = int(g["row"]["won"])
                bad[(ge, "lost_blind" if lb else "no_lost_blind", f"won={won}", f"dead_end={g['row']['dead_end']}")] += 1
        out.append(f"   game_end outcome x lost-blind reading x won x dead_end (pooled): "
                   f"{dict(sorted((' '.join(k), v) for k, v in bad.items()))}")
        # final blind distribution
        dist = {k: collections.Counter() for k in COPIES}
        for k in COPIES:
            for s, g in G[(k, arm)].items():
                lb = lost_blind(g)
                dist[k]["WIN" if lb is None else f"A{lb['ante']} {lb['slot']}"] += 1
        labels = [f"A{a} {sl}" for a in range(1, 9) for sl in SLOTS] + ["WIN"]
        out.append(f"   final blind (lost blind, or WIN), per copy s1/s2/s3 | pooled | pooled share")
        tot = sum(sum(d.values()) for d in dist.values())
        for lab in labels:
            c = [dist[k][lab] for k in COPIES]
            if sum(c):
                out.append(f"      {lab:10s} {c[0]:4d} {c[1]:4d} {c[2]:4d} | {sum(c):4d} | {sum(c) / tot:.3f}")
        other = sorted(set().union(*dist.values()) - set(labels))
        if other:
            out.append(f"      other labels: {other}")
        bl = [np.mean([float(g["row"]["blinds"]) for g in G[(k, arm)].values()]) for k in COPIES]
        out.append(f"   mean blinds beaten per copy {[round(float(x), 3) for x in bl]}; pooled {float(np.mean(bl)):.3f}; "
                   f"n deals per copy {len(G[(1, arm)])}")
        # by ante, slot share of losses
        by_slot = collections.Counter()
        for k in COPIES:
            for g in G[(k, arm)].values():
                lb = lost_blind(g)
                if lb:
                    by_slot[lb["slot"]] += 1
        out.append(f"   losses by slot (pooled): {dict(sorted(by_slot.items()))}")
        # boss table
        faced, lost_at = collections.Counter(), collections.Counter()
        ante_faced, ante_lost = collections.Counter(), collections.Counter()
        faced_ante = collections.defaultdict(collections.Counter)
        per_copy_lost = collections.defaultdict(collections.Counter)
        for k in COPIES:
            for g in G[(k, arm)].values():
                for b in g["blinds"]:
                    if not b["boss"]:
                        continue
                    key, a = b["blind_key"], int(b["ante"])
                    faced[key] += 1
                    ante_faced[a] += 1
                    faced_ante[key][a] += 1
                    if b["outcome"] == "lost":
                        lost_at[key] += 1
                        ante_lost[a] += 1
                        per_copy_lost[key][k] += 1
        out.append("   boss-blind base loss rate by ante (pooled): " + "; ".join(
            f"A{a} {sh(ante_lost[a], ante_faced[a])}" for a in sorted(ante_faced)))
        rows = []
        for key in faced:
            exp = sum(n * ante_lost[a] / ante_faced[a] for a, n in faced_ante[key].items())
            rows.append((lost_at[key], key, faced[key], exp))
        out.append("   bosses by losses (pooled; loss rate per face; expected = sum of the ante base rates at the antes "
                   "faced; O/E; losses per copy):")
        for lost, key, f, exp in sorted(rows, key=lambda r: (-r[0], r[1]))[:16]:
            out.append(f"      {key:18s} lost {lost:3d} faced {f:4d} rate {lost / f:.2f} expected {exp:6.1f} "
                       f"O/E {lost / exp if exp else float('nan'):.2f} per copy {[per_copy_lost[key][k] for k in COPIES]}")
        # shortfall, hands/discards left, jokers, dollars
        ratio, dleft, hleft, nj, dol_shop, dol_blind = [], collections.Counter(), collections.Counter(), \
            collections.Counter(), [], collections.defaultdict(list)
        lt5 = collections.Counter()
        nlost = collections.Counter()
        pc = collections.defaultdict(lambda: collections.defaultdict(list))
        for k in COPIES:
            for g in G[(k, arm)].values():
                lb = lost_blind(g)
                if not lb:
                    continue
                nlost[k] += 1
                pc[k]["ratio"].append(float(lb["chips"]) / float(lb["target"]))
                pc[k]["disc"].append(int(lb["discards_left"]) > 0)
                if int(lb["ante"]) >= 6:
                    pc[k]["dol68"].append(float(lb["entry_dollars"]))
                ratio.append(float(lb["chips"]) / float(lb["target"]))
                dleft[int(lb["discards_left"])] += 1
                hleft[int(lb["hands_left"])] += 1
                n = int(lb["n_jokers_entry"])
                nj[n] += 1
                if n < 5:
                    lt5[k] += 1
                shops = str(g["row"].get("dollars_at_shops") or "").split()
                if shops:
                    dol_shop.append(float(shops[-1]))
                a = int(lb["ante"])
                band = "A1-3" if a <= 3 else "A4-5" if a <= 5 else "A6-8"
                dol_blind[band].append(float(lb["entry_dollars"]))
        out.append(f"   lost blind chips / target: {q(ratio, '{:.3f}')}; share >= 0.9 "
                   f"{sh(sum(r >= 0.9 for r in ratio), len(ratio))}, >= 0.75 {sh(sum(r >= 0.75 for r in ratio), len(ratio))}, "
                   f"< 0.5 {sh(sum(r < 0.5 for r in ratio), len(ratio))}")
        out.append(f"   hands left at loss: {dict(sorted(hleft.items()))}; discards left at loss: {dict(sorted(dleft.items()))}")
        out.append(f"   jokers on the lost blind's entry board: {dict(sorted(nj.items()))}; < 5 jokers per copy "
                   f"{[sh(lt5[k], nlost[k]) for k in COPIES]}")
        out.append("   per copy: " + "; ".join(
            f"s{k} losses {nlost[k]}, chips/target median {float(np.median(pc[k]['ratio'])):.3f}, "
            f"lost with >= 1 discard unused {sh(sum(pc[k]['disc']), len(pc[k]['disc']))}, "
            f"dollars at an Ante 6+ lost blind median {float(np.median(pc[k]['dol68'])) if pc[k]['dol68'] else float('nan'):.0f}"
            for k in COPIES))
        out.append(f"   dollars at the last shop (row dollars_at_shops, last value): {q(dol_shop, '{:.1f}')}")
        for band in sorted(dol_blind):
            xs = dol_blind[band]
            out.append(f"   dollars at the lost blind's entry, {band}: {q(xs, '{:.1f}')}; share >= 25 "
                       f"{sh(sum(x >= 25 for x in xs), len(xs))}, >= 50 {sh(sum(x >= 50 for x in xs), len(xs))}")


def first_diff_blind(a: list[dict], b: list[dict]) -> int | None:
    """blind_no of the first blind row that differs (or exists in one only); None when identical."""
    for i in range(max(len(a), len(b))):
        if i >= len(a) or i >= len(b) or s16.canonical(a[i]) != s16.canonical(b[i]):
            return int((a[i] if i < len(a) else b[i])["blind_no"])
    return None


def first_action(g: dict) -> dict:
    """The first rule visit's actions: the first oh_log row and, when it is a sale, the buy that follows."""
    log = g["oh_log"]
    e = log[0]
    buy = next((x for x in log if x["kind"] == "buy_xmult" and int(x["visit"]) == int(e["visit"])), None)
    return {"ante": int(e["ante"]), "blinds_done": int(e["blinds_done"]), "kind": e["kind"],
            "buy": buy["key"] if buy else "-", "sold": e["sold_key"] if e["kind"] == "sell" else "-",
            "how": e.get("how") or "free slot"}


def section1_paired(G: dict, out: list[str]) -> None:
    out.append("--- paired OSAO vs AO (same copy, same deal)")
    tally = {k: collections.Counter() for k in COPIES}
    viol = []
    groups = collections.defaultdict(list)
    for k in COPIES:
        for s in sorted(G[(k, "AO")]):
            ao, os_ = G[(k, "AO")][s], G[(k, "OSAO")][s]
            d = int(os_["row"]["blinds"]) - int(ao["row"]["blinds"])
            has = bool(os_["oh_log"])
            tally[k]["no rule action" if not has else "later" if d > 0 else "earlier" if d < 0 else "same"] += 1
            fd = first_diff_blind(ao["blinds"], os_["blinds"])
            if not has:
                if fd is not None or d != 0:
                    viol.append(f"copy {k} deal {s}: no rule action but blinds differ (first diff blind {fd})")
                continue
            fa = first_action(os_)
            if fd is not None and fd <= fa["blinds_done"]:
                viol.append(f"copy {k} deal {s}: first differing blind {fd} <= first action's blinds_done {fa['blinds_done']}")
            if d != 0:
                groups["later" if d > 0 else "earlier"].append((k, s, d, fa, fd))
            else:
                groups["same"].append((k, s, d, fa, fd))
    out.append("   per copy: " + "; ".join(f"s{k} {dict(sorted(tally[k].items()))}" for k in COPIES))
    out.append(f"   prefix check (first differing blind row after the first rule action's blinds_done; no difference "
               f"without a rule action): {'PASS' if not viol else 'FAIL'} ({len(viol)} violations)")
    out += [f"      {v}" for v in viol[:20]]
    for grp in ("earlier", "later", "same"):
        rows = groups[grp]
        if not rows:
            continue
        out.append(f"   {grp} (n {len(rows)}; OSAO - AO blinds {q([r[2] for r in rows])})")
        out.append(f"      ante of the first rule action: {dict(sorted(collections.Counter(r[3]['ante'] for r in rows).items()))}")
        out.append(f"      first action kind/class: {dict(sorted(collections.Counter(r[3]['how'] for r in rows).items()))}")
        out.append(f"      first key bought: {dict(collections.Counter(r[3]['buy'] for r in rows).most_common(12))}")
        out.append(f"      first key sold: {dict(collections.Counter(r[3]['sold'] for r in rows).most_common(12))}")
        lag = [r[4] - r[3]["blinds_done"] for r in rows if r[4] is not None]
        out.append(f"      blinds from the first action to the first differing blind row: {q(lag)}")
        if grp != "same":
            ends = [int(G[(r[0], 'AO')][r[1]]['row']['blinds']) - r[3]['blinds_done'] for r in rows]
            out.append(f"      blinds between the first action and AO's end: {q(ends)}")


# ------------------------------------------------------------------------------------------------ 2. bought jokers
def held_stretch(g: dict, key: str, n: int) -> list[dict]:
    """Blind rows after blinds_done n whose entry board holds `key`, contiguous from blind n+1."""
    out = []
    for b in g["blinds"]:
        if int(b["blind_no"]) <= n:
            continue
        if key not in keys(b["entry_board"]):
            break
        out.append(b)
    return out


def fate(g: dict, key: str, buy_ante: int, stretch: list[dict]) -> str:
    if not stretch:
        return "never on a later entry board"
    last = stretch[-1]
    if last is g["blinds"][-1] and key in keys(last["end_board"]):
        return "held to the end"
    ev = g["events"]
    i = next((i for i, e in enumerate(ev) if e["action"] == "BuyCard" and e.get("rule") == "OH" and e["key"] == key
              and int(e["ante"]) == buy_ante), None)
    last_ante = int(last["ante"])
    if i is not None and any(e["action"] == "SellJoker" and e["key"] == key and not e.get("rule")
                             and int(e["ante"]) <= last_ante + 1 for e in ev[i + 1:]):
        return "agent shop sale"
    if any(e["action"] == "SellJoker" and e["key"] == key and buy_ante <= int(e["ante"]) <= last_ante + 1
           for e in g["hand_events"]):
        return "agent in-blind sale"
    if key not in keys(last["end_board"]):
        return "gone during a blind, no sale event"
    return "gone in a shop, no sale event"


def events_after_buy(g: dict, key: str, buy_ante: int, last_ante: int):
    ev = g["events"]
    i = next((i for i, e in enumerate(ev) if e["action"] == "BuyCard" and e.get("rule") == "OH" and e["key"] == key
              and int(e["ante"]) == buy_ante), None)
    if i is None:
        return []
    return [e for e in ev[i + 1:] if int(e["ante"]) <= last_ante]


def hand_counts_before(g: dict) -> list[tuple[dict, bool, int]]:
    """Per non-null hand in order: (hand row, reset, lead) using shop16's Obelisk definition on the whole game."""
    c = collections.Counter()
    out = []
    for h in g["hands"]:
        if int(h["null"]):
            continue
        ht = str(h["hand_type"])
        counts = sorted(c.values(), reverse=True)
        top = counts[0] if counts else 0
        second = counts[1] if len(counts) > 1 else 0
        reset = not any(v >= c[ht] + 1 for kk, v in c.items() if kk != ht)
        out.append((h, reset, top - second))
        c[ht] += 1
    return out


def section2(G: dict, rar: dict, out: list[str]) -> None:
    out.append("=" * 100)
    out.append("2. RULE-BOUGHT xMULT JOKERS (OSAO oh_log buy_xmult rows)")
    per = collections.defaultdict(lambda: {"n": collections.Counter(), "held": [], "fate": collections.Counter(),
                                           "met": 0, "hands": 0, "xm": [], "xm_max": [], "notes": collections.Counter(),
                                           "dup": 0, "fate_seq": []})
    fate_pc = {k: collections.Counter() for k in COPIES}
    for k in COPIES:
        for s, g in sorted(G[(k, "OSAO")].items()):
            ho = None
            for e in g["oh_log"]:
                if e["kind"] != "buy_xmult":
                    continue
                key, n, ante = e["key"], int(e["blinds_done"]), int(e["ante"])
                P = per[key]
                P["n"][k] += 1
                prev = [b for b in g["blinds"] if int(b["blind_no"]) == n]
                if prev and key in keys(prev[0]["end_board"]):
                    P["dup"] += 1
                st = held_stretch(g, key, n)
                P["held"].append(len(st))
                f = fate(g, key, ante, st)
                P["fate"][f] += 1
                P["fate_seq"].append(f)
                fate_pc[k][f] += 1
                hands = [h for b in st for h in held_hands_of_blind(g, int(b["blind_no"]))]
                P["hands"] += len(hands)
                bl = {int(b["blind_no"]): b for b in st}
                if key in HAND_JOKERS:
                    trig = HAND_JOKERS[key]
                    P["met"] += sum(trig in ohr.CONTAINS.get(str(h["hand_type"]), ()) for h in hands)
                elif key == "j_obelisk":
                    if ho is None:
                        ho = {id(h): (r, ld) for h, r, ld in hand_counts_before(g)}
                    P["met"] += sum(not ho[id(h)][0] for h in hands if id(h) in ho)
                elif key == "j_acrobat":
                    P["met"] += sum(int(h["hand_no"]) == int(bl[int(h["blind_no"])]["entry_hands_left"]) for h in hands)
                elif key == "j_card_sharp":
                    for b in st:
                        seen = set()
                        for h in held_hands_of_blind(g, int(b["blind_no"])):
                            P["met"] += h["hand_type"] in seen
                            seen.add(h["hand_type"])
                elif key == "j_baseball":
                    for b in st:
                        u = sum(1 for kk in keys(b["entry_board"]) if rar.get(kk) == 2)
                        P["notes"][f"uncommon on entry board {u}"] += 1
                        P["met"] += (u > 0) * len(held_hands_of_blind(g, int(b["blind_no"])))
                elif key == "j_loyalty_card":
                    P["met"] += len(hands) // 6
                xs = [float(ability(j).get("x_mult", 1)) for b in st for side in ("entry_board", "end_board")
                      for j in board(b[side]) if j.get("key") == key]
                if xs:
                    P["xm"] += xs
                    P["xm_max"].append(max(xs))
                if st and key in ("j_constellation", "j_campfire"):
                    ev = events_after_buy(g, key, ante, int(st[-1]["ante"]))
                    planets = sum(1 for x in ev if x["action"] in ("UseConsumable", "PickPackCard") and x.get("set") == "Planet")
                    sells = sum(1 for x in ev if x["action"] == "SellJoker") + sum(
                        1 for x in g["hand_events"] if x["action"] == "SellJoker" and ante <= int(x["ante"]) <= int(st[-1]["ante"]))
                    P["notes"]["planets used while held (events)"] += planets
                    P["notes"]["jokers sold while held (events)"] += sells
                    P["notes"]["x_mult rise seen (max - first reading, x10)"] += round(10 * (max(xs) - xs[0])) if xs else 0
    tot = sum(sum(P["n"].values()) for P in per.values())
    out.append(f"   buys pooled {tot}; per copy {[sum(P['n'][k] for P in per.values()) for k in COPIES]}")
    allf = collections.Counter()
    for P in per.values():
        allf.update(P["fate"])
    out.append(f"   fate of every rule-bought joker (pooled): {dict(sorted(allf.items()))}")
    out.append("   fate per copy: " + "; ".join(f"s{k} {dict(sorted(fate_pc[k].items()))}" for k in COPIES))
    sold = [h for P in per.values() for h, f in zip(P["held"], P["fate_seq"]) if f == "agent shop sale"]
    out.append(f"   blinds held before the agent sold it (agent shop sales): {q(sold, '{:.1f}')}; held exactly 1 blind "
               f"{sh(sum(x == 1 for x in sold), len(sold))}")
    # base rate: how long any joker stays on the AO board (stretches of consecutive entry boards holding the key)
    stretches = {"listed xMult": [], "other": []}
    ended = {"listed xMult": [0, 0], "other": [0, 0]}
    for k in COPIES:
        for s, g in sorted(G[(k, "AO")].items()):
            run: dict[str, int] = {}
            bl = g["blinds"]
            for i, b in enumerate(bl):
                ks = set(keys(b["entry_board"]))
                for kk in sorted(set(run) - ks):
                    c = "listed xMult" if kk in ohr.XMULT else "other"
                    stretches[c].append(run.pop(kk))
                    ended[c][0] += 1
                for kk in ks:
                    run[kk] = run.get(kk, 0) + 1
            for kk, v in sorted(run.items()):
                c = "listed xMult" if kk in ohr.XMULT else "other"
                stretches[c].append(v)
                ended[c][1] += 1
    for c in ("listed xMult", "other"):
        out.append(f"   AO base rate, {c} jokers (any source): blinds on the board per stretch {q(stretches[c], '{:.1f}')}; "
                   f"stretches that end before the game ends {sh(ended[c][0], sum(ended[c]))}")
    for key in sorted(per, key=lambda x: (-sum(per[x]["n"].values()), x)):
        P = per[key]
        n = sum(P["n"].values())
        out.append(f"   {key}: buys {n} per copy {[P['n'][k] for k in COPIES]}; blinds held {q(P['held'], '{:.1f}')}; "
                   f"key already on the board at buy {P['dup']}")
        out.append(f"      fate: {dict(sorted(P['fate'].items()))}")
        out.append(f"      hands played while held {P['hands']}")
        if key in HAND_JOKERS:
            out.append(f"      condition ({HAND_JOKERS[key]} contained in the hand type): {sh(P['met'], P['hands'])} hands")
        elif key == "j_obelisk":
            out.append(f"      condition (hand not the most played -> grows): {sh(P['met'], P['hands'])} hands")
        elif key == "j_acrobat":
            out.append(f"      condition (hand_no == the blind's entry_hands_left, the last hand): {sh(P['met'], P['hands'])} hands")
        elif key == "j_card_sharp":
            out.append(f"      condition (hand type already played in this blind): {sh(P['met'], P['hands'])} hands")
        elif key == "j_baseball":
            out.append(f"      condition (>= 1 Uncommon joker on the entry board): {sh(P['met'], P['hands'])} hands; "
                       f"per blind {dict(sorted(P['notes'].items()))}")
        elif key == "j_loyalty_card":
            out.append(f"      mechanical x4 fires ~ hands//6 per stretch: {P['met']} of {P['hands']} hands")
        if key in UNOBSERVABLE:
            out.append(f"      not judged: {UNOBSERVABLE[key]}")
        if P["xm"]:
            out.append(f"      board x_mult readings (entry+end while held): {q(P['xm'])}; share > 1 "
                       f"{sh(sum(x > 1.0001 for x in P['xm']), len(P['xm']))}; max per buy {q(P['xm_max'])}")
        if key in ("j_constellation", "j_campfire"):
            out.append(f"      cross-check: {dict(sorted(P['notes'].items()))}")


# ------------------------------------------------------------------------------------------------ 3. sales
def sale_class(e: dict) -> str:
    return e.get("how") or "?"


def decay_left(j: dict) -> float | None:
    path, start = ohr.DECAYING.get(j.get("key"), (None, None))
    if path is None:
        return None
    v = ability(j)
    for p in path.split("."):
        v = v.get(p) if isinstance(v, dict) else None
    return float(v) / start if isinstance(v, (int, float)) else None


def mean_hand_total(g: dict, bno: int) -> float | None:
    hs = held_hands_of_blind(g, bno)
    return sum(float(h["total"]) for h in hs) / len(hs) if hs else None


def section3(G: dict, out: list[str]) -> None:
    out.append("=" * 100)
    out.append("3. WHAT THE SOLD JOKER WAS CONTRIBUTING (OSAO oh_log sell rows)")
    sales = []
    miss = collections.Counter()
    for k in COPIES:
        for s, g in sorted(G[(k, "OSAO")].items()):
            ao = G[(k, "AO")][s]
            d = int(g["row"]["blinds"]) - int(ao["row"]["blinds"])
            first_step = int(g["oh_log"][0]["step"]) if g["oh_log"] else None
            for e in g["oh_log"]:
                if e["kind"] != "sell":
                    continue
                n = int(e["blinds_done"])
                prev = [b for b in g["blinds"] if int(b["blind_no"]) == n]
                js = [j for j in board(prev[0]["end_board"]) if j.get("key") == e["sold_key"]] if prev else []
                if not js:
                    miss["not on blind blinds_done's end board (bought in this shop or no blind row)"] += 1
                elif len(js) > 1:
                    miss["key twice on the end board (first taken)"] += 1
                buy = next((x["key"] for x in g["oh_log"] if x["kind"] == "buy_xmult" and int(x["visit"]) == int(e["visit"])), "-")
                sales.append({"k": k, "s": s, "key": e["sold_key"], "how": sale_class(e), "j": js[0] if js else None,
                              "n": n, "d": d, "first": int(e["step"]) == first_step, "buy": buy, "ante": int(e["ante"]),
                              "g": g, "ao": ao})
    out.append(f"   sales pooled {len(sales)}; per copy {[sum(1 for x in sales if x['k'] == k) for k in COPIES]}; "
               f"ability source misses {dict(sorted(miss.items()))}")
    for how in sorted({x["how"] for x in sales}):
        xs = [x for x in sales if x["how"] == how]
        out.append(f"   class {how}: n {len(xs)} per copy {[sum(1 for x in xs if x['k'] == k) for k in COPIES]}; "
                   f"ante {dict(sorted(collections.Counter(x['ante'] for x in xs).items()))}")
        out.append(f"      sold keys: {dict(collections.Counter(x['key'] for x in xs).most_common(20))}")
        if how == "decaying":
            for key in sorted({x["key"] for x in xs}):
                left = [decay_left(x["j"]) for x in xs if x["key"] == key and x["j"] is not None]
                left = [v for v in left if v is not None]
                out.append(f"      {key}: remaining-life fraction at sale {q(left)}")
        else:
            nz = collections.Counter()
            for x in xs:
                if x["j"] is not None:
                    t = ability_text(x["j"])
                    nz["no scaling value" if t == "-" else "has a value"] += 1
            out.append(f"      sold jokers with a non-default ability value at sale: {dict(sorted(nz.items()))}")
            ex = [f"{x['key']}[{ability_text(x['j'])}]" for x in xs if x["j"] is not None and ability_text(x["j"]) != "-"]
            out.append(f"      examples (first 25, deal order): {'; '.join(ex[:25])}")
        out.append(f"      deal outcome OSAO - AO blinds per sale: {q([x['d'] for x in xs])}; earlier/same/later "
                   f"{sum(x['d'] < 0 for x in xs)}/{sum(x['d'] == 0 for x in xs)}/{sum(x['d'] > 0 for x in xs)}")
    # by game: first rule action class
    out.append("   per game, by the class of the game's first rule action (OSAO games with any rule action):")
    grp = collections.defaultdict(list)
    for k in COPIES:
        for s, g in sorted(G[(k, "OSAO")].items()):
            if g["oh_log"]:
                grp[first_action(g)["how"]].append(int(g["row"]["blinds"]) - int(G[(k, "AO")][s]["row"]["blinds"]))
    for how in sorted(grp):
        v = grp[how]
        out.append(f"      {how}: games {len(v)}; OSAO - AO blinds {q(v, '{:.3f}')}; earlier/same/later "
                   f"{sum(x < 0 for x in v)}/{sum(x == 0 for x in v)}/{sum(x > 0 for x in v)}")
    # score after the swap
    out.append("   score per hand in the 3 blinds after the swap vs AO on the same deal and blind_no (both reached the "
               "blind; log ratio = ln(OSAO mean hand total / AO mean hand total)):")
    for subset, sel in (("first rule action of the game (state identical to AO before it)", lambda x: x["first"]),
                        ("later sales (state already differs)", lambda x: not x["first"])):
        out.append(f"      {subset}:")
        for how in sorted({x["how"] for x in sales}):
            for off in (1, 2, 3):
                lr, avail, beaten = [], 0, [0, 0]
                for x in sales:
                    if x["how"] != how or not sel(x):
                        continue
                    bno = x["n"] + off
                    a, o = mean_hand_total(x["ao"], bno), mean_hand_total(x["g"], bno)
                    if a and o:
                        avail += 1
                        lr.append(math.log(o / a))
                        bo = {int(b["blind_no"]): b["outcome"] for b in x["g"]["blinds"]}.get(bno)
                        ba = {int(b["blind_no"]): b["outcome"] for b in x["ao"]["blinds"]}.get(bno)
                        beaten[0] += bo == "beaten"
                        beaten[1] += ba == "beaten"
                if lr:
                    out.append(f"         {how} +{off}: n {avail}; log ratio {q(lr, '{:+.3f}')}; OSAO higher "
                               f"{sh(sum(v > 1e-9 for v in lr), len(lr))}, equal {sum(abs(v) <= 1e-9 for v in lr)}; "
                               f"blind beaten OSAO {beaten[0]} AO {beaten[1]}")


# ------------------------------------------------------------------------------------------------ 4. Obelisk
def section4(G: dict, arms, compare: Path | None, out: list[str]) -> None:
    out.append("=" * 100)
    out.append("4. OBELISK PLAY PATTERN (shop16_check.obelisk_stats definitions)")
    for arm in arms:
        per = {k: s16.obelisk_stats([b for g in G[(k, arm)].values() for b in g["blinds"]],
                                    [h for s in sorted(G[(k, arm)]) for h in G[(k, arm)][s]["hands"]]) for k in COPIES}
        p, r = s16.obelisk_lines(arm, per)
        out += [f"   {x}" for x in p + r]
    if compare:
        want = [ln.strip() for ln in compare.read_text().splitlines() if ln.strip().startswith(("shopAO", "shopOSAO",
                "shop13c_s1+ov2+shopAO", "shop13c_s2+ov2+shopAO", "shop13c_s3+ov2+shopAO", "shop13c_s1+ov2+shopOSAO",
                "shop13c_s2+ov2+shopOSAO", "shop13c_s3+ov2+shopOSAO"))]
        got = []
        for arm in arms:
            per = {k: s16.obelisk_stats([b for s, g in G[(k, arm)].items() if s <= 900099 for b in g["blinds"]],
                                        [h for s in sorted(G[(k, arm)]) if s <= 900099 for h in G[(k, arm)][s]["hands"]])
                   for k in COPIES}
            p, r = s16.obelisk_lines(arm, per)
            got += p + r
        ok = sorted(want) == sorted(got)
        out.append(f"   reproduction of {compare.name} AO/OSAO Obelisk lines on 900000-900099: {'PASS' if ok else 'FAIL'} "
                   f"({len(got)} lines)")
        if not ok:
            out += [f"      want {w}" for w in sorted(set(want) - set(got))] + [f"      got  {x}" for x in sorted(set(got) - set(want))]
    out.append("   per game holding Obelisk (copy deal | how acquired | blinds held | hands held | resets | lead sequence "
               "over held hands | max board x_mult | reconstructed x_mult = board at held blinds' end)")
    for arm in arms:
        rows, match, total = [], 0, 0
        for k in COPIES:
            for s, g in sorted(G[(k, arm)].items()):
                held = [b for b in g["blinds"] if s16.OBELISK in keys(b["entry_board"])]
                if not held:
                    continue
                hb = {int(b["blind_no"]) for b in held}
                seq = hand_counts_before(g)
                hh = [(h, r, ld) for h, r, ld in seq if int(h["blind_no"]) in hb]
                how = ("rule" if any(e["kind"] == "buy_xmult" and e["key"] == s16.OBELISK for e in g["oh_log"])
                       else "agent")
                xs = [float(ability(j).get("x_mult", 1)) for b in held for side in ("entry_board", "end_board")
                      for j in board(b[side]) if j.get("key") == s16.OBELISK]
                # reconstruction: start from the first held blind's entry x_mult; +0.2 on a non-reset hand, 1 on a reset
                byb = collections.defaultdict(list)
                for h, r, ld in hh:
                    byb[int(h["blind_no"])].append(r)
                cur = None
                for b in held:
                    ent = [float(ability(j).get("x_mult", 1)) for j in board(b["entry_board"]) if j.get("key") == s16.OBELISK]
                    end = [float(ability(j).get("x_mult", 1)) for j in board(b["end_board"]) if j.get("key") == s16.OBELISK]
                    if cur is None or len(ent) != 1:
                        cur = ent[0] if ent else 1.0
                    for r in byb[int(b["blind_no"])]:
                        cur = 1.0 if r else cur + 0.2
                    if len(end) == 1:
                        total += 1
                        match += abs(end[0] - cur) < 1e-6
                        cur = end[0]
                lead = ",".join(str(ld) for _, _, ld in hh)
                rows.append(f"      {arm} s{k} {s} | {how} | {len(held)} | {len(hh)} | {sum(r for _, r, _ in hh)} | "
                            f"{lead} | {max(xs) if xs else float('nan'):.1f}")
        out.append(f"   {arm}: games {len(rows)}; reconstruction matches the end board at {sh(match, total)} held blinds")
        out += rows


# ------------------------------------------------------------------------------------------------ 5. other
def section5(G: dict, arms, out: list[str]) -> None:
    out.append("=" * 100)
    out.append("5. OTHER: hand play and shop activity around the loss")
    for arm in arms:
        out.append(f"--- arm {arm}")
        late = {"lost": collections.Counter(), "beaten": collections.Counter()}
        cm = collections.defaultdict(lambda: {"lost": [], "beaten": []})
        need = []
        for k in COPIES:
            for g in G[(k, arm)].values():
                for b in g["blinds"]:
                    a = int(b["ante"])
                    hs = held_hands_of_blind(g, int(b["blind_no"]))
                    o = "lost" if b["outcome"] == "lost" else "beaten"
                    if a >= 6:
                        for h in hs:
                            late[o][h["hand_type"]] += 1
                    for h in hs:
                        cm[a][o].append((float(h["chips"]), float(h["mult"]), float(h["total"])))
                    if o == "lost" and hs:
                        mean_total = sum(float(h["total"]) for h in hs) / len(hs)
                        if mean_total > 0:
                            need.append(float(b["target"]) / float(b["entry_hands_left"] or 4) / mean_total)
        for o in ("lost", "beaten"):
            t = sum(late[o].values())
            out.append(f"   hand types at Ante 6+ on {o} blinds (n hands {t}): " + ", ".join(
                f"{h} {c / t:.2f}" for h, c in late[o].most_common(8)))
        out.append("   per hand on lost vs beaten blinds, same ante (median chips | median mult | median total):")
        for a in sorted(cm):
            L, B = cm[a]["lost"], cm[a]["beaten"]
            if not L:
                continue
            md = lambda xs, i: float(np.median([x[i] for x in xs])) if xs else float("nan")  # noqa: E731
            out.append(f"      A{a}: lost n {len(L)} chips {md(L, 0):.0f} mult {md(L, 1):.1f} total {md(L, 2):.0f} | "
                       f"beaten n {len(B)} chips {md(B, 0):.0f} mult {md(B, 1):.1f} total {md(B, 2):.0f}")
        out.append(f"   lost blinds: (target / entry hands) / mean hand total = factor the per-hand score was short by: "
                   f"{q(need)}")
        # last three shops
        jb, rr, rs, din = [], [], [], []
        for k in COPIES:
            for g in G[(k, arm)].values():
                if lost_blind(g) is None:
                    continue
                v = g["row"].get("visits") or []
                last = v[-3:]
                jb.append(sum(int(x["joker_buys"]) for x in last))
                rr.append(sum(int(x["rerolls"]) for x in last))
                rs.append(sum(int(x["reroll_spend"]) for x in last))
                din += [float(x["dollars_in"]) for x in last]
        out.append(f"   last three shops of lost games: joker buys {q(jb)}; rerolls {q(rr)}; reroll spend {q(rs)}; "
                   f"dollars in {q(din, '{:.1f}')}")


# ------------------------------------------------------------------------------------------------ 6. follow-ups
def visit_of_events(g: dict) -> list[int]:
    """Per event, its shop visit index (0-based = NextRound events before it; visit v follows blind v+1)."""
    out, v = [], 0
    for e in g["events"]:
        out.append(v)
        if e["action"] == "NextRound":
            v += 1
    return out


def acquisitions(g: dict, who: str) -> list[dict]:
    """Jokers acquired in shops: who = 'agent' (BuyCard / PickPackCard of a Joker, rule '') or 'rule' (OH BuyCard)."""
    vis = visit_of_events(g)
    out = []
    for i, e in enumerate(g["events"]):
        if e.get("set") != "Joker" or e["action"] not in ("BuyCard", "PickPackCard"):
            continue
        rule = e.get("rule") or ""
        if (who == "rule") != (rule == "OH") or (who == "agent" and rule):
            continue
        out.append({"i": i, "key": e["key"], "visit": vis[i], "how": e["action"]})
    return out


def keep_fate(g: dict, a: dict) -> tuple[str, int] | None:
    """(fate, blinds held) of acquisition `a`; None when the key was already on the board (ambiguous)."""
    n = a["visit"] + 1                                   # blinds done when the shop opened
    prev = [b for b in g["blinds"] if int(b["blind_no"]) == n]
    if prev and a["key"] in keys(prev[0]["end_board"]):
        return None
    st = held_stretch(g, a["key"], n)
    if st and st[-1] is g["blinds"][-1] and a["key"] in keys(st[-1]["end_board"]):
        return "end", len(st)
    ev = g["events"]
    nxt = next((j for j in range(a["i"] + 1, len(ev)) if ev[j]["action"] in ("BuyCard", "PickPackCard")
                and ev[j].get("key") == a["key"]), len(ev))
    if any(ev[j]["action"] == "SellJoker" and ev[j]["key"] == a["key"] and not ev[j].get("rule")
           for j in range(a["i"] + 1, nxt)):
        return "sold", len(st)
    last_ante = int(st[-1]["ante"]) if st else int(ev[a["i"]]["ante"])
    if any(e["action"] == "SellJoker" and e["key"] == a["key"] and int(ev[a["i"]]["ante"]) <= int(e["ante"]) <= last_ante + 1
           for e in g["hand_events"]):
        return "sold", len(st)
    return "gone", len(st)


def keep_line(label: str, fs: list[tuple[str, int]], amb: int) -> str:
    n = len(fs)
    s1 = sum(1 for f, h in fs if f == "sold" and h <= 1)
    s3 = sum(1 for f, h in fs if f == "sold" and h <= 3)
    sa = sum(1 for f, _ in fs if f == "sold")
    end = sum(1 for f, _ in fs if f == "end")
    gone = sum(1 for f, _ in fs if f == "gone")
    return (f"      {label}: n {n} (key already on the board, skipped {amb}); sold by the agent within 1 blind "
            f"{sh(s1, n)}, within 3 {sh(s3, n)}, ever {sh(sa, n)}; held to the end {sh(end, n)}; gone otherwise {gone}")


def section6(G: dict, out: list[str]) -> None:
    out.append("=" * 100)
    out.append("6. FOLLOW-UP CHECKS (coordinator, after the first readout)")
    # 6.1 paired interval
    out.append("   6.1 OSAO - AO blinds beaten, deal-paired over the deals read (EXPLORATORY, NON-PANEL deals; not a "
               "result; 95% half-width = 1.96 sd / sqrt(n)):")
    deals = sorted(G[(1, "AO")])
    D = []
    for k in COPIES:
        d = np.array([float(G[(k, "OSAO")][s]["row"]["blinds"]) - float(G[(k, "AO")][s]["row"]["blinds"]) for s in deals])
        D.append(d)
        sd = float(d.std(ddof=1))
        out.append(f"      s{k}: n {len(d)} mean {d.mean():+.3f} sd {sd:.3f} hw {1.96 * sd / math.sqrt(len(d)):.3f} "
                   f"(CI {d.mean() - 1.96 * sd / math.sqrt(len(d)):+.3f} to {d.mean() + 1.96 * sd / math.sqrt(len(d)):+.3f}); "
                   f"better/worse/same {int((d > 0).sum())}/{int((d < 0).sum())}/{int((d == 0).sum())}")
    m = np.mean(np.asarray(D), 0)
    sd = float(m.std(ddof=1))
    hw = 1.96 * sd / math.sqrt(len(m))
    out.append(f"      copies-mean per deal: n {len(m)} mean {m.mean():+.3f} sd {sd:.3f} hw {hw:.3f} "
               f"(CI {m.mean() - hw:+.3f} to {m.mean() + hw:+.3f}); better/worse/same "
               f"{int((m > 0).sum())}/{int((m < 0).sum())}/{int((m == 0).sum())}")
    # 6.2 free-slot first actions
    out.append("   6.2 games whose first rule action is a buy into a free slot (no sale): per-hand score log ratio "
               "ln(OSAO / AO mean hand total) at the blinds after it, same deal and blind_no, both reached:")
    rows = []
    for k in COPIES:
        for s in deals:
            g = G[(k, "OSAO")][s]
            if g["oh_log"] and first_action(g)["how"] == "free slot":
                fa = first_action(g)
                rows.append((k, s, fa["buy"], fa["blinds_done"], g, G[(k, "AO")][s]))
    out.append(f"      games {len(rows)} per copy {[sum(1 for r in rows if r[0] == k) for k in COPIES]}; OSAO - AO blinds "
               f"{q([int(r[4]['row']['blinds']) - int(r[5]['row']['blinds']) for r in rows], '{:+.3f}')}")
    groups = [("all", rows)] + [(key, [r for r in rows if r[2] == key])
                                for key in sorted({r[2] for r in rows}, key=lambda x: (-sum(r[2] == x for r in rows), x))]
    for name, rs in groups:
        for off in (1, 2, 3):
            lr, beaten = [], [0, 0]
            for k, s, key, n, g, ao in rs:
                bno = n + off
                a, o = mean_hand_total(ao, bno), mean_hand_total(g, bno)
                if a and o:
                    lr.append(math.log(o / a))
                    beaten[0] += {int(b["blind_no"]): b["outcome"] for b in g["blinds"]}.get(bno) == "beaten"
                    beaten[1] += {int(b["blind_no"]): b["outcome"] for b in ao["blinds"]}.get(bno) == "beaten"
            if lr:
                out.append(f"      {name} +{off}: log ratio {q(lr, '{:+.3f}')}; OSAO higher {sh(sum(v > 1e-9 for v in lr), len(lr))}, "
                           f"equal {sum(abs(v) <= 1e-9 for v in lr)}; blind beaten OSAO {beaten[0]} AO {beaten[1]}")
    # 6.3 resale base rate
    out.append("   6.3 how long acquired jokers stay (blinds held = later entry boards holding the key; 'sold within k' = "
               "sold by the agent after at most k blinds held; acquisitions in shops: BuyCard and Buffoon-pack picks):")
    for arm, who in (("AO", "agent"), ("OSAO", "agent"), ("OSAO", "rule")):
        for how in ("BuyCard", "PickPackCard"):
            if who == "rule" and how == "PickPackCard":
                continue
            per = {"listed xMult": [], "other": []}
            amb = {"listed xMult": 0, "other": 0}
            per_copy = {k: [] for k in COPIES}
            for k in COPIES:
                for s in deals:
                    g = G[(k, arm)][s]
                    for a in acquisitions(g, who):
                        if a["how"] != how:
                            continue
                        c = "listed xMult" if a["key"] in ohr.XMULT else "other"
                        f = keep_fate(g, a)
                        if f is None:
                            amb[c] += 1
                            continue
                        per[c].append(f)
                        per_copy[k].append(f)
            out.append(f"   {arm} {who} {how}:")
            for c in ("listed xMult", "other"):
                if per[c] or amb[c]:
                    out.append(keep_line(c, per[c], amb[c]))
            out.append("      per copy (all keys): " + "; ".join(
                f"s{k} n {len(per_copy[k])} sold<=1 {sh(sum(1 for f, h in per_copy[k] if f == 'sold' and h <= 1), len(per_copy[k]))} "
                f"end {sh(sum(1 for f, _ in per_copy[k] if f == 'end'), len(per_copy[k]))}" for k in COPIES))
    # 6.4 paired dollars after the first rule action
    out.append("   6.4 dollars at shop entry after a game's first rule action, OSAO - AO, same deal and visit index "
               "(oh_log visit is 1-based: row.visits[visit-1] is the rule's shop):")
    for off in (0, 1, 2, 3):
        dd = []
        for k in COPIES:
            for s in deals:
                g, ao = G[(k, "OSAO")][s], G[(k, "AO")][s]
                if not g["oh_log"]:
                    continue
                v = int(g["oh_log"][0]["visit"]) - 1 + off
                vo, va = g["row"].get("visits") or [], ao["row"].get("visits") or []
                if v < len(vo) and v < len(va):
                    dd.append(float(vo[v]["dollars_in"]) - float(va[v]["dollars_in"]))
        lab = "the rule's shop (entry, before it acts)" if off == 0 else f"+{off} shop"
        out.append(f"      {lab}: {q(dd, '{:+.1f}')}; OSAO lower {sh(sum(x < 0 for x in dd), len(dd))}")
    # 6.5 AO late shops
    out.append("   6.5 AO shop visits by ante (per visit; exit dollars = the next blind's entry dollars; net out = in - exit):")
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for k in COPIES:
        for s in deals:
            g = G[(k, "AO")][s]
            vis = visit_of_events(g)
            ent = {int(b["blind_no"]): float(b["entry_dollars"]) for b in g["blinds"]}
            ev_by_v = collections.defaultdict(list)
            for i, e in enumerate(g["events"]):
                ev_by_v[vis[i]].append(e)
            for v, x in enumerate(g["row"].get("visits") or []):
                a = int(x["ante"])
                B = by[a]
                B["rerolls"].append(int(x["rerolls"]))
                B["reroll_spend"].append(int(x["reroll_spend"]))
                es = ev_by_v[v]
                B["joker_buys"].append(sum(1 for e in es if e["action"] == "BuyCard" and e.get("set") == "Joker"))
                B["other_buys"].append(sum(1 for e in es if e["action"] == "BuyCard" and e.get("set") != "Joker"))
                B["packs"].append(sum(1 for e in es if e["action"] == "OpenBooster"))
                B["sells"].append(sum(1 for e in es if e["action"] == "SellJoker"))
                B["in"].append(float(x["dollars_in"]))
                if v + 2 in ent:
                    B["exit"].append(ent[v + 2])
                    B["net_out"].append(float(x["dollars_in"]) - ent[v + 2])
    out.append("      ante | visits | mean rerolls | mean reroll $ | mean joker buys | mean other buys | mean packs | "
               "mean sells | median $ in | median $ exit | median net out | share of visits with no buy, pack or reroll")
    for a in sorted(by):
        B = by[a]
        idle = sum(1 for r, j, o, p in zip(B["rerolls"], B["joker_buys"], B["other_buys"], B["packs"]) if r + j + o + p == 0)
        md = lambda xs: float(np.median(xs)) if xs else float("nan")  # noqa: E731
        out.append(f"      A{a} | {len(B['in'])} | {np.mean(B['rerolls']):.2f} | {np.mean(B['reroll_spend']):.2f} | "
                   f"{np.mean(B['joker_buys']):.2f} | {np.mean(B['other_buys']):.2f} | {np.mean(B['packs']):.2f} | "
                   f"{np.mean(B['sells']):.2f} | {md(B['in']):.0f} | {md(B['exit']):.0f} | {md(B['net_out']):.0f} | "
                   f"{sh(idle, len(B['in']))}")


# ------------------------------------------------------------------------------------------------ main
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--results", nargs="+", required=True, type=Path)
    p.add_argument("--deals", nargs=2, type=int, default=[900000, 900399])
    p.add_argument("--arms", nargs="+", default=["AO", "OSAO"])
    p.add_argument("--compare-obelisk", type=Path, default=None)
    p.add_argument("--out", type=Path, default=None)
    a = p.parse_args(argv)
    lo, hi = a.deals
    if lo < NONPANEL_FROM or hi >= UNSEEN_FROM:
        raise SystemExit(f"REFUSED --deals {lo} {hi}: must lie inside {NONPANEL_FROM}..{UNSEEN_FROM - 1}")
    arms = tuple(a.arms)
    G, head = load(a.results, arms, lo, hi)
    out = [f"shop17_diagnose.py sha256 {sha256(Path(__file__))}; deals {lo}..{hi} ({hi - lo + 1} per copy and arm); "
           f"arms {' '.join(arms)}; copies shop13c_s1-s3+ov2"] + head
    rar = rarity_table()
    out.append(f"rarity table entries {len(rar)}")
    section1(G, arms, out)
    if "AO" in arms and "OSAO" in arms:
        section1_paired(G, out)
        section2(G, rar, out)
        section3(G, out)
    section4(G, arms, a.compare_obelisk, out)
    section5(G, arms, out)
    if "AO" in arms and "OSAO" in arms:
        section6(G, out)
    text = "\n".join(out) + "\n"
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text)
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
