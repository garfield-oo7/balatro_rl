"""Stage 2 step 9, the 42404f6 side (py-42404f6, one core): transferred-state reproducers for the rule-fix candidates.

Each record is a 42404f6 state built on a fresh run of the run10 recipe env (fixtures_py.Fx on this build's seed block
759001-759999; edits as fixtures_py documents), converted by the Stage 2 converter with the run history (`pre`), and the
engine actions that follow, played by 42404f6's own engine step (`actions`, tape form). After each action the record
holds 42404f6's values (`py`: money, hand size, the last ScoreResult's total / chips / mult / dollars, every joker's
center, raw edition dict, cost and sell cost, every hand card's edition) and the converted state (`after`). The Rust
tests (tests/test_rs_rulefix_*.py) load `pre`, play the same actions natively and compare.

Families:
  g26          The Wheel of Fortune (normal 1, a seed where 42404f6's roll hits), Aura, Ectoplasm, Hex used through the
               engine step, then one play that scores the editioned card or joker (blind raised, so the round goes on).
               Swashbuckler (an editioned one, not eligible) reads the jokers' sell costs: the repricing.
  g23          The Wheel of Fortune with two Oops! All 6s (normal 4), a seed where 42404f6's roll misses (found here:
               42404f6's Wheel ignores Oops, upstream G23).
  dna          DNA, the round's first hand is one Steel King, another Steel card held (dna_held_copy).
  red_seal     Reserved Parking, one held King with a Red seal (red_seal_held), every other held card a Stone card; seeds
               searched so that 42404f6's two `parking` rolls are miss then hit (`rolls`).
  mime         Mime, Reserved Parking, one held King without a seal, the same roll condition (the Mime sibling).
  ox           The Ox, the played hand is the most played one; Matador, Bull, Bootstraps (two joker orders), $20.
  g12          The Manacle beaten with Luchador held, cashed out to the shop; Luchador sold there (G12 rule part).
               `pre_off_B`: the same state converted with mapping B off (42404f6's stale blind kept).
Usage: rulefix_py.py OUT.jsonl.gz"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[4] / "tests" / "parity"), str(HERE)]
import exporter as X  # noqa: E402
import fixtures_py as F  # noqa: E402
from jackdaw.engine import actions as A  # noqa: E402
from jackdaw.engine import card as card_module  # noqa: E402
from jackdaw.engine.data.enums import Rank  # noqa: E402

LO, HI = 759001, 759999
SEEDS = iter(range(LO, HI + 1))


class Fx9(F.Fx):
    """fixtures_py.Fx on this build's seed block."""

    def __init__(self, seed):
        assert LO <= seed <= HI and not X.forbidden(seed)
        card_module.reset_sort_id_counter()
        self.env = F.make_env(discard_menu=True, actions=F.SIZE)
        self.tracker = X.Tracker()
        self.original = X.hook_wrapper_step(type(self.env), lambda e: self.tracker)
        self.env.reset(seed=seed)
        self.tracker.observe(self.raw)
        self.seed, self.notes = seed, []

    def unhook(self):
        type(self.env).step = self.original


def set_rank(c, rank):
    """42404f6's own set_base with the card's suit and a new rank (export54_py._set_rank)."""
    from jackdaw.engine.card_factory import _card_key
    c.set_base(_card_key(c.base.suit, rank), c.base.suit, rank)


def values(gs) -> dict:
    r = gs.get("last_score_result")
    return {"phase": X.phase(gs), "dollars": gs.get("dollars"), "hand_size": gs.get("hand_size"),
            "joker_slots": gs.get("joker_slots"),
            "score": None if r is None else {"total": r.total, "chips": r.chips, "mult": r.mult,
                                             "dollars_earned": r.dollars_earned, "hand_type": str(r.hand_type)},
            "jokers": [{"center": j.center_key, "edition": copy.deepcopy(j.edition), "cost": j.cost,
                        "sell_cost": j.sell_cost, "debuff": bool(j.debuff)} for j in gs.get("jokers") or []],
            "hand": [{"front": c.card_key, "center": c.center_key, "edition": copy.deepcopy(c.edition), "seal": c.seal}
                     for c in gs.get("hand") or []],
            "blind": getattr(gs.get("blind"), "key", None)}


def play_out(f: Fx9, fid, family, note, actions, extra=None) -> dict:
    """Snapshot the live state (pre), then play `actions` on a deep copy with a copy of the history."""
    f.unhook()
    gs0 = f.raw
    pre = X.snap(gs0, f.tracker.hist)
    rec = {"id": fid, "family": family, "seed": f.seed, "notes": "; ".join([note, *f.notes]).strip("; "),
           "pre": pre, "pre_py": values(gs0), "actions": [], "py": [], "after": []}
    tr = X.Tracker(f.tracker.hist.copy())
    g = copy.deepcopy(gs0)
    for a in actions:
        g = tr.step(g, a)
        tr.observe(g)
        rec["actions"].append(X.tape(a))
        rec["py"].append(values(g))
        rec["after"].append(X.snap(g, tr.hist))
    if extra:
        rec.update(extra)
    print(fid, json.dumps({k: v for k, v in rec["py"][-1].items() if k in ("dollars", "hand_size", "score")}), flush=True)
    return rec


def high_blind(f):
    f.raw["blind"].chips = 10 ** 9
    return f


# ---------------------------------------------------------------------------------------------------- G26
def wheel_roll(gs) -> float:
    rng = copy.deepcopy(gs["rng"])
    return rng.random("wheel_of_fortune")


def joker_board(tarot, oops=0):
    """Swashbuckler (Foil, so not eligible; eternal, so Hex keeps it) + Joker (the only editionless joker: the
    target), `oops` Oops! All 6s, the Tarot or Spectral held; blind raised."""
    f = high_blind(Fx9(next(SEEDS)).select())
    f.joker("j_swashbuckler", edition="foil", eternal=True)
    for _ in range(oops):
        f.joker("j_oops", edition="foil")          # editioned: never the Wheel's target
    f.joker("j_joker")
    return f.consumable(tarot)


def g26():
    out = []
    # Aura on the first hand card (no edition), then that card played alone.
    f = high_blind(Fx9(next(SEEDS)).select()).consumable("c_aura")
    k = len(f.raw["consumables"]) - 1
    out.append(play_out(f, "g26_aura", "g26", "Aura on hand card 0, then card 0 played",
                        [A.UseConsumable(card_index=k, target_indices=(0,)), A.PlayHand(card_indices=(0,))]))
    # The Wheel of Fortune at normal 1: seeds searched for a hit on 42404f6's own roll (< 1/4).
    tried = []
    for _ in range(60):
        f = joker_board("c_wheel_of_fortune")
        r = wheel_roll(f.raw)
        tried.append([f.seed, r])
        if r < 0.25:
            break
        f.unhook()
    else:
        raise RuntimeError(f"no Wheel hit: {tried}")
    k = len(f.raw["consumables"]) - 1
    out.append(play_out(f, "g26_wheel", "g26", f"The Wheel of Fortune (roll {r:.4f} < 1/4): Swashbuckler (Foil) + Joker "
                        "(the target), then a play of 5 cards",
                        [A.UseConsumable(card_index=k, target_indices=None), A.PlayHand(card_indices=(0, 1, 2, 3, 4))],
                        {"wheel_roll": r, "seeds_tried": tried}))
    for fid, tarot in (("g26_ectoplasm", "c_ectoplasm"), ("g26_hex", "c_hex")):
        f = joker_board(tarot)
        k = len(f.raw["consumables"]) - 1
        out.append(play_out(f, fid, "g26", f"{tarot}: Swashbuckler (Foil) + Joker (the target), then a play of 5 cards",
                            [A.UseConsumable(card_index=k, target_indices=None), A.PlayHand(card_indices=(0, 1, 2, 3, 4))]))
    return out


def g23():
    """Found in step 9: 42404f6's Wheel reads gs["probabilities_normal"] (consumables.py:737), a key its state does
    not hold (the live value is gs["probabilities"]["normal"]), so Oops! All 6s never helps the Wheel (upstream G23).
    Two Oops (normal 4): Rust's roll always hits; seeds searched for a 42404f6 miss (roll >= 1/4)."""
    tried = []
    for _ in range(60):
        f = joker_board("c_wheel_of_fortune", oops=2)
        r = wheel_roll(f.raw)
        tried.append([f.seed, r, f.raw["probabilities"]["normal"]])
        if r >= 0.25:
            break
        f.unhook()
    else:
        raise RuntimeError(f"no Wheel miss: {tried}")
    k = len(f.raw["consumables"]) - 1
    return [play_out(f, "g23_wheel_two_oops", "g23", f"The Wheel of Fortune with two Oops (normal "
                     f"{f.raw['probabilities']['normal']}), roll {r:.4f}", [A.UseConsumable(card_index=k, target_indices=None)],
                     {"wheel_roll": r, "seeds_tried": tried})]


# ---------------------------------------------------------------------------------------------------- DNA
def dna():
    def prep(i, c):
        if i == 0:
            set_rank(c, Rank.KING)
            c.set_ability("m_steel")
        elif i == 1:
            c.set_ability("m_steel")
    f = high_blind(Fx9(next(SEEDS)).select().joker("j_dna").hand(prep))
    return [play_out(f, "dna_steel_king", "dna", "DNA, first hand one Steel King, a Steel card held",
                     [A.PlayHand(card_indices=(0,))])]


# ---------------------------------------------------------------------------------------------------- Red seal, Mime
def parking_rolls(gs, n=2) -> list[float]:
    rng = copy.deepcopy(gs["rng"])
    return [rng.random("parking") for _ in range(n)]


def held_king(f, seal):
    """Hand card 1 a King (Red seal or none), cards 2.. Stone (not face); card 0 is played."""
    def prep(i, c):
        if i == 1:
            set_rank(c, Rank.KING)
            c.set_seal(seal)
        elif i >= 2:
            c.set_ability("m_stone")
    return f.hand(prep)


def parking(kind):
    tried = []
    for _ in range(80):
        seed = next(SEEDS)
        f = high_blind(Fx9(seed).select())
        f.joker("j_mime") if kind == "mime" else None
        f.joker("j_reserved_parking")
        held_king(f, "Red" if kind == "red_seal" else None)
        r = parking_rolls(f.raw)
        tried.append([seed, r])
        if r[0] >= 0.5 > r[1]:          # odds 2 at normal 1: hit iff roll < 0.5; miss then hit
            return [play_out(f, f"{kind}_parking", kind, f"Reserved Parking, held King ({kind}); parking rolls {r}",
                             [A.PlayHand(card_indices=(0,))], {"rolls": r, "seeds_tried": tried})]
        f.unhook()
    raise RuntimeError(f"no seed with a miss-then-hit parking pair: {tried}")


# ---------------------------------------------------------------------------------------------------- The Ox
def ox():
    out = []
    for fid, order in (("ox_bull_bootstraps_matador", ("j_bull", "j_bootstraps", "j_matador")),
                       ("ox_matador_bull_bootstraps", ("j_matador", "j_bull", "j_bootstraps"))):
        f = Fx9(next(SEEDS)).boss("bl_ox").select()
        high_blind(f)
        for k in order:
            f.joker(k)
        f.set(dollars=20)
        mp = f.raw["hand_levels"].most_played()
        f.notes.append(f"42404f6 most_played before the play: {mp}")
        out.append(play_out(f, fid, "ox", f"The Ox, one card played (High Card), jokers {list(order)}, $20",
                            [A.PlayHand(card_indices=(0,))]))
    return out


# ---------------------------------------------------------------------------------------------------- G12
def g12():
    f = Fx9(next(SEEDS)).boss("bl_manacle").select().joker("j_luchador")
    f.raw["blind"].chips = 1
    f.unhook()
    gs = f.raw
    hs_fight = gs["hand_size"]
    gs = f.tracker.step(gs, A.PlayHand(card_indices=(0,)))
    f.tracker.observe(gs)
    assert X.phase(gs) == "round_eval", X.phase(gs)
    gs = f.tracker.step(gs, A.CashOut())
    f.tracker.observe(gs)
    assert X.phase(gs) == "shop", X.phase(gs)
    f.env.unwrapped._inner._adapter._gs = gs  # noqa: SLF001   (f.raw reads the live state)
    j = [x.center_key for x in gs["jokers"]].index("j_luchador")
    rec = play_out(f, "g12_manacle_luchador_shop", "g12",
                   f"The Manacle beaten (hand size {hs_fight} in the fight), cashed out; Luchador sold in the shop",
                   [A.SellCard(area="jokers", card_index=j)])
    rec["pre_off_B"] = X.snap(gs, f.tracker.hist, off={"B"})
    rec["stale_blind"] = {"key": getattr(gs["blind"], "key", None), "disabled": bool(getattr(gs["blind"], "disabled", False))}
    return [rec]


# ---------------------------------------------------------------------------------------------------- G40 (probe)
def g40():
    """The Orbital Tag on the Small blind at Ante 2, the Small blind skipped (the tag is immediate). 42404f6 rolls the
    hand at tag use from every hand (tags.py:231-240); Lua and Rust roll it when the blind-select screen is built
    (UI_definitions.lua:1506-1516, select.rs:53-71). A probe of what a transferred state can show."""
    f = Fx9(next(SEEDS))
    rr = f.raw["round_resets"]
    rr["ante"] = 2
    rr["blind_ante"] = 2
    rr["blind_tags"]["Small"] = "tag_orbital"
    return [play_out(f, "g40_orbital_skip_small", "g40", "Orbital Tag on Small at Ante 2, Small skipped",
                     [A.SkipBlind()])]


# ---------------------------------------------------------------------------------------------------- follow-up 1
def g27():
    """Two Ectoplasm uses on one state (decision 9): two editionless jokers, so both uses have a target."""
    f = high_blind(Fx9(next(SEEDS)).select()).joker("j_joker").joker("j_greedy_joker")
    f.consumable("c_ectoplasm").consumable("c_ectoplasm")
    return [play_out(f, "g27_two_ectoplasm", "g27", "two Ectoplasm uses, Joker and Greedy Joker editionless",
                     [A.UseConsumable(card_index=0, target_indices=None), A.UseConsumable(card_index=0, target_indices=None)])]


def crimson_board(key):
    """A real Crimson Heart state: Ante 8, three editionless jokers before the select, the engine debuffs one at
    SelectBlind; then the two it spared get a Foil edition (set_edition, as fixtures_py edits), so the debuffed joker is
    the only editionless one; `key` held."""
    f = Fx9(next(SEEDS)).boss("bl_final_heart", ante=8).joker("j_joker").joker("j_greedy_joker").joker("j_lusty_joker")
    f.select()
    high_blind(f)
    deb = [j.center_key for j in f.raw["jokers"] if j.debuff]
    assert len(deb) == 1, deb
    for j in f.raw["jokers"]:
        if not j.debuff:
            j.set_edition({"foil": True})
    f.notes.append(f"engine-debuffed joker: {deb[0]}")
    return f.consumable(key), deb[0]


def debuffed_targets():
    """Decision 9: Wheel of Fortune, Ectoplasm and Hex on a Crimson Heart state whose only editionless joker is the
    debuffed one. Wheel: seeds searched for a hit on the board's own roll (< 1/4)."""
    out = []
    for key in ("c_ectoplasm", "c_hex", "c_wheel_of_fortune"):
        tried = []
        for _ in range(60):
            f, deb = crimson_board(key)
            r = wheel_roll(f.raw) if key == "c_wheel_of_fortune" else None
            tried.append([f.seed, r])
            if r is None or r < 0.25:
                break
            f.unhook()
        else:
            raise RuntimeError(f"no Wheel hit: {tried}")
        k = len(f.raw["consumables"]) - 1
        try:
            rec = play_out(f, f"dbt_{key[2:]}", "debuffed_target", f"{key} on Crimson Heart, debuffed {deb} the only "
                           "editionless joker", [A.UseConsumable(card_index=k, target_indices=None)],
                           {"debuffed": deb, "wheel_roll": r, "seeds_tried": tried})
        except Exception as e:  # noqa: BLE001  42404f6 may refuse the use: recorded
            rec = {"id": f"dbt_{key[2:]}", "family": "debuffed_target", "seed": f.seed, "pre": X.snap(f.raw, f.tracker.hist),
                   "pre_py": values(f.raw), "actions": [X.tape(A.UseConsumable(card_index=k, target_indices=None))],
                   "py": [], "after": [], "py_error": f"{type(e).__name__}: {e}", "debuffed": deb, "wheel_roll": r,
                   "seeds_tried": tried}
            print(rec["id"], "42404f6 refused:", rec["py_error"], flush=True)
        out.append(rec)
    return out


def main():
    out_path = sys.argv[1]
    recs = []
    for fam in (g26, g23, g40, dna, lambda: parking("red_seal"), lambda: parking("mime"), ox, g12, g27, debuffed_targets):
        recs.extend(fam())
    with X.gz_writer(out_path) as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")
    print("DONE", len(recs), "records", flush=True)


if __name__ == "__main__":
    main()
