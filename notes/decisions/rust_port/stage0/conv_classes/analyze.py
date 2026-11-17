"""PROTOTYPE (Rust 0.2.3 venv, 1 core): classify every XFER difference of the converter walks, then re-run the
walks with the candidate converter mappings applied to both sides and report what is left.

Usage: analyze.py WALKDIR [--mapped] [--seeds a-b] [--show CLASS]
  Cards are matched by sort_id rank (not by index), so a reordered area shows as one ":order" difference
  instead of one difference per field and position.
  --mapped applies MAPPINGS (below) to conv(S_t) before loading it and to conv(S_{t+1}) before comparing.
  Some mappings need the tape (look-ahead to the state after the next CashOut, look-back to the last
  selecting_hand state); those stand in for running 42404f6's own functions on a copy and are marked TAPE.
Writes nothing."""
import collections, copy, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "upstream_0ca1802"))
import canon
from jackdaw.core import Game

IGNORE = [r"areas\.(deck|hand|discard|play)\{\}\.costs\.(cost|sell_cost)",  # A6 (known)
          r"game\.orbital_choices.*", r"rng\.streams\.orbital"]               # A4 (known, G40)
TARGET_STREAMS = re.compile(r"^(idol|mail|anc|cas)\d+$")
BOSS_STREAMS = re.compile(r"^(boss|Tag\d+)$")

# ---------------------------------------------------------------- normalised, position-insensitive diff
def cards_of(d):
    return [c for a in d["areas"].values() for c in a] + list(d.get("sim", {}).get("pending_deck_bottom", []))

def norm(d):
    d = copy.deepcopy(d)
    order = {s: i for i, s in enumerate(sorted({c["sort_id"] for c in cards_of(d)}))}
    for c in cards_of(d): c["sort_id"] = order[c["sort_id"]]
    d["sim"].pop("next_sort_id", None)
    return d

def sdiff(ra, py):
    """Grouped differences: {pattern: [example]}; areas compared by sort_id rank, plus :order / :members."""
    ra, py = norm(ra), norm(py)
    out = collections.OrderedDict()
    def add(k, v):
        if not any(re.fullmatch(p, k) for p in IGNORE): out.setdefault(k, []).append(v)
    for name in sorted(set(ra["areas"]) | set(py["areas"])):
        a, b = ra["areas"].get(name, []), py["areas"].get(name, [])
        ia, ib = [c["sort_id"] for c in a], [c["sort_id"] for c in b]
        if sorted(ia) != sorted(ib): add(f"areas.{name}:members", f"{len(a)} vs {len(b)}")
        elif ia != ib: add(f"areas.{name}:order", f"{ia[:6]} vs {ib[:6]}")
        bm = {c["sort_id"]: c for c in b}
        for c in a:
            if c["sort_id"] in bm:
                for ln in canon.diff(c, bm[c["sort_id"]], limit=1000):
                    p, _, v = ln.partition(": ")
                    add(f"areas.{name}{{}}" + p[1:], v)
    ra2, py2 = dict(ra), dict(py); ra2.pop("areas"); py2.pop("areas")
    for ln in canon.diff(ra2, py2, limit=100000):
        p, _, v = ln.partition(": ")
        add(re.sub(r"\[\d+\]", "[*]", p[2:]), v)
    return out

# ---------------------------------------------------------------- classes
def classify(k, phase, act):
    if re.match(r"current_round\.(idol|mail|ancient|castle)_card|rng\.streams\.(idol|mail|anc|cas)\d", k):
        return "T round targets re-rolled at round end (Rust) vs at cash out (Py)"
    if re.match(r"round_resets\.(blind_ante|blind_choices|blind_states|blind_tags)|sets\.bosses_used|rng\.streams\.(boss|Tag\d+)$", k):
        return "A next ante's blinds rolled at cash out (Rust) vs at round end (Py)"
    if k == "game.blind_on_deck": return "D blind_on_deck advanced at blind-select open (Rust) vs at round end (Py)"
    if k == "blind.triggered" and act == "Discard": return "BT blind.triggered reset by debuff_hand check at highlight (Rust)"
    if re.match(r"blind\.", k): return "B blind emptied at defeat (Rust, G12) vs kept until select (Py)"
    if k == "game.chips": return "C chips reset at cash out (Rust) vs at select (Py)"
    if k in ("current_round.hands_left", "current_round.discards_left"): return "H hands_left/discards_left reset at cash out (Rust) vs at select (Py)"
    if k == "current_round.jokers_purchased": return "J jokers_purchased"
    if k == "sim.last_blind_was_boss": return "L last_blind_was_boss set at set_blind (Rust) vs at round end (Py)"
    if k == "sets.used_jokers": return "U used_jokers: shop voucher marked (Rust)"
    if k.endswith("hands_played_at_create"): return "P hands_played_at_create on non-joker cards"
    if re.match(r"areas\.pack_cards\{\}\.costs", k): return "K pack playing cards' cost"
    if k == "game.pack_size": return "S pack_size"
    if re.match(r"rng\.streams\.(pack)?ssjr\d+", k): return "R ssjr/packssjr rental roll"
    if k.endswith("to_do_poker_hand"): return "O To Do List hand roll"
    if k == "current_round.most_played_poker_hand": return "M most_played_poker_hand"
    if k == "round_resets.boss_rerolled": return "X boss_rerolled on SkipBlind"
    if k.endswith(":order") and act == "SortHand": return "Q SortHand order"
    if k.endswith(":order") and act == "PlayHand": return "W pile order after a play"
    if k.endswith(":order") and act == "PickPackCard": return "G deck position of a picked pack card"
    if k.endswith(".debuff"): return "Z debuff flags on playing cards"
    if k in ("game.dollars", "tags", "sim.pending_cashout") or k.startswith("tags"): return "I Investment Tag paid at evaluate_round (Rust) vs cash out (Py)"
    return "OTHER " + k

# ---------------------------------------------------------------- candidate converter mappings
def in_round(s):
    return "Current" in s["round_resets"]["blind_states"].values()

EMPTY_BLIND = {"key": "", "chips": 0, "mult": 0, "dollars": 0, "boss": False, "disabled": False, "triggered": False,
               "prepped": True, "eye_hands": [], "mouth_hand": None, "discards_sub": None, "hands_sub": None}
BACK = {"Big": "Small", "Boss": "Big", "Small": "Boss"}

def mapped(rows, j):
    """conv(S_j) with the candidate mappings. rows = whole tape (for the TAPE mappings)."""
    s = copy.deepcopy(canon.from_json_compatible(rows[j]["snap"]))
    ph = s["phase"]
    # L: Rust's flag is G.GAME.last_blind.boss, set at set_blind (blind.rs:111); false once the blind is reset.
    s["sim"]["last_blind_was_boss"] = bool(s["blind"]["boss"]) if in_round(s) else False
    if not in_round(s):
        s["blind"] = dict(EMPTY_BLIND)                                            # B
    if ph in ("shop", "blind_select") or (ph == "pack_opening" and not in_round(s)):
        s["game"]["chips"] = 0                                                    # C
        rr, rb = s["round_resets"], s["round_bonus"]
        s["current_round"]["hands_left"] = max(1, rr["hands"] + rb.get("next_hands", 0))      # H
        s["current_round"]["discards_left"] = max(0, rr["discards"] + rb.get("discards", 0))
    if ph in ("shop", "pack_opening"):                                            # U, P
        for c in s["areas"]["shop_vouchers"]:
            if c["center"] not in s["sets"]["used_jokers"]:
                s["sets"]["used_jokers"] = sorted(s["sets"]["used_jokers"] + [c["center"]])
        for a in ("shop_vouchers", "shop_booster", "pack_cards"):
            for c in s["areas"][a]:
                c["ability"]["hands_played_at_create"] = s["game"]["hands_played"]
    if ph == "shop" or (ph == "pack_opening" and not in_round(s) and s["pack"]["return_phase"] == "shop"):
        # D: Rust moves blind_on_deck when the blind-select screen opens (select.rs:41-52); after a boss
        # its cash_out sets Small and every blind "Upcoming" (select.rs:147-152).
        rr, bod = s["round_resets"], s["game"]["blind_on_deck"]
        if bod in ("Big", "Boss") and rr["blind_states"].get(BACK[bod]) == "Defeated":
            s["game"]["blind_on_deck"] = BACK[bod]
        rr["blind_states"] = {k2: ("Upcoming" if v == "Select" else v) for k2, v in rr["blind_states"].items()}
    if not s["modifiers"].get("enable_rentals_in_shop"):                          # R
        for k in [k for k in s["rng"]["streams"] if re.fullmatch(r"(pack)?ssjr\d+", k)]:
            del s["rng"]["streams"][k]
    if ph == "round_eval":
        s["game"]["blind_on_deck"] = BACK[s["game"]["blind_on_deck"]]           # D
        # T (TAPE): the targets Python will roll at cash out = 42404f6 reset_round_targets on a copy.
        k = next((i for i in range(j, len(rows) - 1) if rows[i]["action"] and rows[i]["action"][0] == "CashOut"), None)
        if k is not None:
            after = rows[k + 1]["snap"]
            for f in ("idol_card", "mail_card", "ancient_card", "castle_card"):
                s["current_round"][f] = copy.deepcopy(after["current_round"][f])
            for name in [n for n in s["rng"]["streams"] if TARGET_STREAMS.fullmatch(n)]: del s["rng"]["streams"][name]
            for name, v in after["rng"]["streams"].items():
                if TARGET_STREAMS.fullmatch(name): s["rng"]["streams"][name] = v
        # A (TAPE): after a boss Python already rolled the next ante's blinds; Rust rolls them at cash out.
        if s["game"]["blind_on_deck"] == "Boss":
            b = next(i for i in range(j, -1, -1) if rows[i]["snap"]["phase"] == "selecting_hand")
            before = rows[b]["snap"]
            rr = s["round_resets"]
            for f in ("blind_ante", "blind_choices", "blind_tags", "boss_rerolled"):
                rr[f] = copy.deepcopy(before["round_resets"][f])
            rr["blind_states"] = {k2: ("Defeated" if v == "Current" else v) for k2, v in before["round_resets"]["blind_states"].items()}
            s["sets"]["bosses_used"] = copy.deepcopy(before["sets"]["bosses_used"])
            for name in [n for n in s["rng"]["streams"] if BOSS_STREAMS.fullmatch(n)]: del s["rng"]["streams"][name]
            for name, v in before["rng"]["streams"].items():
                if BOSS_STREAMS.fullmatch(name): s["rng"]["streams"][name] = v
            # I: Rust pays the Investment Tag inside evaluate_round (round.rs:349) into pending_cashout.
            keep = []
            for t in s["tags"]:
                if t["key"] == "tag_investment": s["sim"]["pending_cashout"] += 25
                else: keep.append(t)
            s["tags"] = keep
    return s

# ---------------------------------------------------------------- run
def main():
    wdir = sys.argv[1]; use_map = "--mapped" in sys.argv
    lo, hi = 700101, 700143
    if "--seeds" in sys.argv: lo, hi = map(int, sys.argv[sys.argv.index("--seeds") + 1].split("-"))
    show = sys.argv[sys.argv.index("--show") + 1] if "--show" in sys.argv else None
    steps = collections.Counter(); walks = collections.defaultdict(set); ctx = collections.defaultdict(collections.Counter)
    ex = {}; tot = collections.Counter()
    for seed in range(lo, hi + 1):
        rows = [json.loads(l) for l in open(f"{wdir}/w{seed}.jsonl")]
        for i, r in enumerate(rows[:-1]):
            src = mapped(rows, i) if use_map else canon.from_json_compatible(r["snap"])
            dst = mapped(rows, i + 1) if use_map else canon.from_json_compatible(rows[i + 1]["snap"])
            g = Game.from_dict(src)
            try:
                g.step(r["action"]); ra = canon.from_json_compatible(canon.to_json_compatible(g.to_dict()))
                d = sdiff(ra, dst)
            except Exception as e:
                d = {"STEP-ERROR": [str(e)[:160]]}
            tot["steps"] += 1
            if d: tot["diff_steps"] += 1
            classes = collections.defaultdict(list)
            for k, v in d.items():
                classes[classify(k, r["snap"]["phase"], r["action"][0])].append((k, v[0]))
            for c, kv in classes.items():
                steps[c] += 1; walks[c].add(seed); ctx[c][(r["snap"]["phase"], r["action"][0])] += 1
                ex.setdefault(c, (seed, r["t"], kv[:4]))
                if show and c.startswith(show):
                    print(f"[{c[:2]}] {seed} t={r['t']} {r['snap']['phase']} {r['action']}: {kv[:6]}")
    print(f"mapped={use_map} {dict(tot)}")
    for c in sorted(steps):
        cx = ", ".join(f"{p}/{a} {n}" for (p, a), n in ctx[c].most_common())
        print(f"{c:<84} steps={steps[c]:3d} walks={len(walks[c]):2d} | {cx}\n      e.g. {ex[c]}")

if __name__ == "__main__":
    main()
