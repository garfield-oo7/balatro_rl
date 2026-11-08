"""Stage 2 step 2.3: hand-built 42404f6 fixtures (plan_draft.md 2.3; G2, G4), 42404f6 side (py-42404f6, one core).

Each fixture starts a fresh run on its own Stage 2 seed (751501 upward) in the run10 recipe env, the frozen
`evaluate.make_env(discard_menu=True, actions=640)` (honest scored menu plus the discard menu). Edits made BEFORE the
blind is selected (a forced boss, an ante, jokers that the boss's set-up reads) are followed by SelectBlind through the
env (42404f6's engine sets the blind, its debuffs, its face-down cards, Cerulean Bell's forced card and Crimson Heart's
debuffed joker itself). Edits AFTER the select are written into the live state (jokers by create_joker + set_cost +
add_to_deck, enhancements by set_ability, seals, editions, facings, probabilities, counters); then the action table is
rebuilt by the env's own enumerator and the observation by the frozen test helper `_all_obs`.
Discard-menu fixtures set the stale top-level `discards_left` memo to the live counter (the value 42404f6 holds after a
play that used no discard) and raise the blind so that no play clears, so the menu is computed.

Per fixture: id, family, seed, notes, the converted state (Stage 2 converter with the run history), the action table,
the memo, last_score_result.total, every observation key, the legacy answers and the honest answers (golden_py.py),
and the discard menu's instrumented intermediates (discard_py.py).
Usage: fixtures_py.py OUT.jsonl.gz"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[4] / "tests" / "parity"), str(HERE)]
import exporter as X  # noqa: E402
import golden_py as G  # noqa: E402
import discard_py as D  # noqa: E402
from evaluate import make_env  # noqa: E402
from hand_features import PLAYING_PHASE  # noqa: E402
from test_honest_view import _all_obs  # noqa: E402
from jackdaw.engine import actions as A  # noqa: E402
from jackdaw.engine import card as card_module  # noqa: E402
from jackdaw.engine.card_factory import create_consumable, create_joker  # noqa: E402
from jackdaw.env.balatro_env import _action_mask_to_game  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402

SIZE = 640
EDITION = {"foil": {"foil": True}, "holo": {"holo": True}, "polychrome": {"polychrome": True},
           "negative": {"negative": True}}


class Fx:
    """One fixture under construction: a fresh run of the recipe env on `seed`."""

    def __init__(self, seed):
        assert 751501 <= seed <= 751999 and not X.forbidden(seed)
        card_module.reset_sort_id_counter()
        self.env = make_env(discard_menu=True, actions=SIZE)
        self.tracker = X.Tracker()
        self.original = X.hook_wrapper_step(type(self.env), lambda e: self.tracker)
        self.env.reset(seed=seed)
        self.tracker.observe(self.raw)
        self.seed, self.notes = seed, []

    @property
    def raw(self):
        return self.env.raw_state

    # ---- before the select
    def boss(self, key, ante=None):
        rr = self.raw["round_resets"]
        if ante is not None:
            rr["ante"] = ante
            rr["blind_ante"] = ante
        rr["blind_choices"]["Boss"] = key
        rr["blind_states"] = {"Small": "Defeated", "Big": "Defeated", "Boss": "Select"}
        self.raw["blind_on_deck"] = "Boss"
        return self

    def select(self):
        tab = self.env.action_table
        self.env.step(next(i for i, a in enumerate(tab) if a.action_type == ActionType.SelectBlind))
        assert X.phase(self.raw) == "selecting_hand", X.phase(self.raw)
        return self

    # ---- edits (before or after the select)
    def joker(self, key, edition=None, eternal=False, perishable=False, rental=False, debuff=False):
        gs = self.raw
        j = create_joker(key, EDITION.get(edition), eternal=eternal, perishable=perishable, rental=rental,
                         hands_played=gs.get("hands_played", 0))
        j.set_cost(inflation=gs.get("inflation", 0), discount_percent=gs.get("discount_percent", 0),
                   ante=gs["round_resets"]["ante"])
        gs["used_jokers"][key] = True
        gs["jokers"].append(j)
        j.add_to_deck(gs)
        if debuff:
            j.debuff = True
        return self

    def consumable(self, key):
        self.raw["consumables"].append(create_consumable(key, hands_played=self.raw.get("hands_played", 0)))
        return self

    def hand(self, fn):
        for i, c in enumerate(self.raw["hand"]):
            fn(i, c)
        return self

    def deck(self, fn):
        for i, c in enumerate(self.raw["deck"]):
            fn(i, c)
        return self

    def grow_hand(self, n):
        """Draw from the deck top into the hand until it holds n cards (an oversized hand)."""
        while len(self.raw["hand"]) < n and self.raw["deck"]:
            self.raw["hand"].append(self.raw["deck"].pop())
        return self

    def set(self, **kv):
        for k, v in kv.items():
            if k == "normal":
                self.raw.setdefault("probabilities", {})["normal"] = v
            elif k in ("hands_left", "discards_left"):
                self.raw["current_round"][k] = v
            elif k == "blind_chips":
                self.raw["blind"].chips = v
            else:
                self.raw[k] = v
        return self

    def discard_ready(self, chips=100000):
        """The discard menu's preconditions: the stale memo as after a play that used no discard, and no clearing play."""
        self.raw["discards_left"] = self.raw["current_round"]["discards_left"]
        self.raw["blind"].chips = chips
        self.notes.append(f"memo discards_left set to the live {self.raw['discards_left']}; blind chips {chips}")
        return self

    def play(self, idx=(0,)):
        """One real play through the env (blind raised first so the round goes on)."""
        self.raw["blind"].chips = max(self.raw["blind"].chips, 10 ** 6)
        tab = self.env.action_table
        self.env.step(next(i for i, a in enumerate(tab) if a.action_type == ActionType.PlayHand
                           and tuple(a.card_target) == tuple(idx)))
        assert X.phase(self.raw) == "selecting_hand"
        return self

    # ---- the record
    def record(self, fid, family, note=""):
        raw, env = self.raw, self.env
        base = env.unwrapped
        try:
            mask = base._inner._action_mask(raw)  # noqa: SLF001
            base._action_table = base._enumerate_actions(_action_mask_to_game(mask), {"raw_state": raw})  # noqa: SLF001
            obs = _all_obs(env)
            with X.Guard(raw) as g:
                legacy = G.legacy_answers(raw, PLAYING_PHASE)
                honest = G.honest_answers(raw, PLAYING_PHASE)
                p, r, log, bjson = D.instrumented(raw, env.action_table, SIZE)
                snap = X.snap(raw, self.tracker.hist)
            assert p.tobytes() == obs["menu_discard"].tobytes() and r.tobytes() == obs["menu_discard_ratio"].tobytes()
            debuffed = [j.center_key for j in raw["jokers"] if j.debuff]
            return {"id": fid, "family": family, "seed": self.seed, "notes": "; ".join([note, *self.notes]).strip("; "),
                    "phase": X.phase(raw), "snap": snap, "table": X.table(env), "memo_discards_left": X.memo(raw),
                    "last_score_total": X.last_total(raw),
                    "obs": {k: np.asarray(v, dtype=np.float32).ravel().tolist() for k, v in sorted(obs.items())},
                    "legacy": legacy, "honest": honest, "bounds": bjson, "menu_log": log,
                    "discard_nonzero": bool(p.any() or r.any()), "debuffed_jokers": debuffed,
                    "blind_prepped": getattr(raw.get("blind"), "prepped", None), "counter_moved": g.moved}
        finally:
            type(env).step = self.original


def lucky(i, c, every=2):
    if i % every == 0:
        c.set_ability("m_lucky")


def specs():
    """(id, family, note, builder): builder(fx) makes the state on a fresh Fx; everything after the select is an edit."""
    S = []
    add = lambda fid, fam, note, b: S.append((fid, fam, note, b))  # noqa: E731
    # ---- discard menu (G2)
    add("dm_blue", "discard", "Blue Joker (deck size)", lambda f: f.select().joker("j_blue_joker"))
    add("dm_steel_stone", "discard", "Steel Joker + Stone Joker, steel and stone cards", lambda f: f.select()
        .joker("j_steel_joker").joker("j_stone")
        .deck(lambda i, c: c.set_ability("m_steel") if i % 5 == 0 else (c.set_ability("m_stone") if i % 7 == 0 else None))
        .hand(lambda i, c: c.set_ability("m_steel") if i == 1 else None))
    add("dm_drivers_license", "discard", "17 enhanced deck cards", lambda f: f.select().joker("j_drivers_license")
        .deck(lambda i, c: c.set_ability("m_bonus") if i < 17 else None))
    add("dm_acrobat_dusk_last_hand", "discard", "Acrobat + Dusk, hands_left 1",
        lambda f: f.select().joker("j_acrobat").joker("j_dusk").set(hands_left=1))
    add("dm_enhanced_sealed_deck", "discard", "enhanced and sealed deck cards for the draws", lambda f: f.select().deck(
        lambda i, c: (c.set_ability(["m_glass", "m_mult", "m_wild", "m_lucky"][i % 4]) if i % 3 == 0 else None,
                      c.set_seal(["Red", "Gold", "Blue", "Purple"][i % 4]) if i % 4 == 1 else None)))
    add("dm_bootstraps_tooth", "discard", "Bootstraps under The Tooth",
        lambda f: f.boss("bl_tooth").select().joker("j_bootstraps").set(dollars=30))
    add("dm_hiker_deck", "discard", "Hiker-touched deck (perma_bonus)", lambda f: f.select().joker("j_hiker")
        .deck(lambda i, c: c.ability.__setitem__("perma_bonus", c.ability.get("perma_bonus", 0) + 5 * (i % 3)))
        .hand(lambda i, c: c.ability.__setitem__("perma_bonus", 10) if i < 3 else None))
    # ---- bounds (Lucky, Oops, retriggers, money, random jokers)
    for n_oops in (0, 2, 3, 4):
        def b(f, n=n_oops):
            f.select()
            for _ in range(n):
                f.joker("j_oops")
            return f.hand(lucky)
        add(f"bd_lucky_normal{2 ** n_oops}", "bounds", f"Lucky cards, {n_oops} Oops! All 6s", b)
    add("bd_lucky_red_seal", "bounds", "Lucky with Red seal",
        lambda f: f.select().hand(lambda i, c: (lucky(i, c), c.set_seal("Red") if i % 2 == 0 else None)))
    add("bd_lucky_dusk", "bounds", "Lucky + Dusk, last hand", lambda f: f.select().joker("j_dusk").set(hands_left=1).hand(lucky))
    add("bd_lucky_seltzer", "bounds", "Lucky + Seltzer", lambda f: f.select().joker("j_selzer").hand(lucky))
    add("bd_lucky_hack", "bounds", "every hand card Lucky + Hack",
        lambda f: f.select().joker("j_hack").hand(lambda i, c: c.set_ability("m_lucky")))
    add("bd_lucky_sock_buskin", "bounds", "Lucky + Sock and Buskin (Pareidolia: all faces)", lambda f: f.select()
        .joker("j_sock_and_buskin").joker("j_pareidolia").hand(lambda i, c: c.set_ability("m_lucky")))
    add("bd_lucky_hanging_chad", "bounds", "Lucky + Hanging Chad",
        lambda f: f.select().joker("j_hanging_chad").hand(lambda i, c: c.set_ability("m_lucky")))
    add("bd_lucky_blueprint_brainstorm", "bounds", "Blueprint and Brainstorm copying Hack, one Oops (normal 2)",
        lambda f: f.select().joker("j_blueprint").joker("j_hack").joker("j_brainstorm").joker("j_oops")
        .hand(lambda i, c: c.set_ability("m_lucky")))
    add("bd_bull_bootstraps_tooth_matador", "bounds", "Bull + Bootstraps, Gold seal, Lucky money roll, Matador, The Tooth",
        lambda f: f.boss("bl_tooth").select().joker("j_bull").joker("j_bootstraps").joker("j_matador").set(dollars=40)
        .hand(lambda i, c: (c.set_seal("Gold") if i == 0 else None, c.set_ability("m_lucky") if i in (1, 2) else None)))
    add("bd_random_jokers", "bounds", "Misprint, Bloodstone, Space, Business Card, Reserved Parking",
        lambda f: f.select().joker("j_misprint").joker("j_bloodstone").joker("j_space").joker("j_business")
        .joker("j_reserved_parking"))
    add("bd_8ball_full_slots", "bounds", "8 Ball, consumable slots full (G22)",
        lambda f: f.select().joker("j_8_ball").consumable("c_fool").consumable("c_moon"))
    add("bd_8ball_free_slots", "bounds", "8 Ball, consumable slots free (G22)", lambda f: f.select().joker("j_8_ball"))
    # ---- bosses with Matador; Cerulean Bell on 8, 10 and 12 cards
    for bl in ("bl_tooth", "bl_hook", "bl_psychic", "bl_eye", "bl_mouth", "bl_club", "bl_flint", "bl_arm", "bl_ox", "bl_wall"):
        add(f"boss_matador_{bl[3:]}", "boss", f"Matador x {bl}", lambda f, bl=bl: f.boss(bl).select().joker("j_matador"))
    for n in (8, 10, 12):
        add(f"boss_bell_{n}", "boss", f"Cerulean Bell, {n} cards in hand",
            lambda f, n=n: f.boss("bl_final_bell", ante=8).select().grow_hand(n))
    # ---- face-down
    add("fd_middle", "facedown", "position 3 by facing",
        lambda f: f.select().hand(lambda i, c: setattr(c, "facing", "back") if i == 3 else None))
    add("fd_all", "facedown", "all cards by facing", lambda f: f.select().hand(lambda i, c: setattr(c, "facing", "back")))

    def forced_hidden(f):
        f.boss("bl_final_bell", ante=8).select()
        k = next(i for i, c in enumerate(f.raw["hand"]) if c.ability.get("forced_selection"))
        f.notes.append(f"forced card {k} hidden")
        return f.hand(lambda i, c: setattr(c, "facing", "back") if i == k else None)
    add("fd_forced_hidden", "facedown", "Cerulean Bell's forced card hidden", forced_hidden)
    add("fd_hidden_held_effect", "facedown", "Steel card and another hidden, Steel Joker + Baron", lambda f: f.select()
        .joker("j_steel_joker").joker("j_baron")
        .hand(lambda i, c: (c.set_ability("m_steel") if i == 2 else None, setattr(c, "facing", "back") if i in (2, 5) else None)))
    for bl in ("bl_wheel", "bl_house", "bl_mark"):
        add(f"fd_{bl[3:]}", "facedown", f"face-down by {bl} at the deal", lambda f, bl=bl: f.boss(bl).select())
    add("fd_fish_after_play", "facedown", "The Fish: cards drawn after a play face down",
        lambda f: f.boss("bl_fish").select().play())
    # ---- Crimson Heart (engine-chosen debuffed joker; Stencil x2 and Swashbuckler) and prepped
    heart = lambda f: f.boss("bl_final_heart", ante=8).joker("j_stencil").joker("j_stencil").joker("j_swashbuckler") \
        .joker("j_joker").select()  # noqa: E731
    add("ch_stencil_swashbuckler", "crimson", "Crimson Heart, Stencil x2, Swashbuckler, Joker; the engine debuffs one at select", heart)
    add("ch_after_play_prepped", "crimson", "Crimson Heart after one play (prepped; re-picked)", lambda f: heart(f).play())
    add("ch_stencil_debuffed", "crimson", "Crimson Heart with a Stencil the engine debuffed (first seed that gives one)",
        "STENCIL")
    add("fish_prepped_at_deal", "crimson", "The Fish at the deal (prepped)", lambda f: f.boss("bl_fish").select())
    # ---- jokers and hands
    add("jk_editions_negative_full", "jokers", "editioned and Negative jokers at full slots (6 with the Negative)",
        lambda f: f.select().joker("j_joker", "foil").joker("j_joker", "holo").joker("j_joker", "polychrome")
        .joker("j_joker", "negative").joker("j_greedy_joker").joker("j_lusty_joker", eternal=True))
    add("jk_stickers_debuffed_full", "jokers", "sticker jokers and one debuffed (set by hand) at full slots",
        lambda f: f.select().joker("j_joker", eternal=True).joker("j_greedy_joker", perishable=True)
        .joker("j_lusty_joker", rental=True).joker("j_wrathful_joker", debuff=True).joker("j_gluttenous_joker"))

    def observatory(f):
        f.select()
        f.raw["used_vouchers"]["v_observatory"] = True
        return f.consumable("c_mercury").consumable("c_jupiter")
    add("jk_observatory", "jokers", "Observatory with Mercury (Pair) and Jupiter (Flush) held", observatory)
    for k in ("j_splash", "j_four_fingers", "j_shortcut", "j_smeared", "j_pareidolia"):
        add(f"hd_{k[2:]}", "hands", f"{k} hand detection", lambda f, k=k: f.select().joker(k))
    for n in (10, 12):
        add(f"hd_oversized_{n}", "hands", f"{n} cards in hand", lambda f, n=n: f.select().grow_hand(n))
    return S


def fixtures():
    """Every spec once as built, and (outside the discard family) once more as a discard-menu state (`+dm`: memo set,
    blind raised), each on its own seed."""
    seeds = iter(range(751501, 752000))
    out = []
    for fid, fam, note, build in specs():
        for dm_variant in ((True,) if fam == "discard" else (False, True)):
            if build == "STENCIL":
                for _ in range(40):
                    f = Fx(next(seeds))
                    f.boss("bl_final_heart", ante=8).joker("j_stencil").joker("j_stencil").joker("j_swashbuckler") \
                        .joker("j_joker").select()
                    if any(j.debuff and j.center_key == "j_stencil" for j in f.raw["jokers"]):
                        break
                    type(f.env).step = f.original
                else:
                    raise RuntimeError("no seed gave a debuffed Stencil")
            else:
                f = build(Fx(next(seeds)))
            if dm_variant:
                f.discard_ready()
            out.append(f.record(fid + ("+dm" if dm_variant and fam != "discard" else ""), fam, note))
    return out


def main():
    rows = fixtures()
    with X.gz_writer(sys.argv[1]) as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    for r in rows:
        print(json.dumps({"id": r["id"], "discard_nonzero": r["discard_nonzero"], "debuffed": r["debuffed_jokers"],
                          "prepped": r["blind_prepped"], "blind": r["snap"]["blind"]["key"],
                          "facedown": sum(c["facing"] == "back" for c in r["snap"]["areas"]["hand"]),
                          "hand": len(r["snap"]["areas"]["hand"]), "counter_moved": r["counter_moved"]}))


if __name__ == "__main__":
    _ = (copy, A)
    main()
