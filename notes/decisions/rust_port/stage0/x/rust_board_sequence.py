"""Stage 0 (x) PROTOTYPE of rust_score.BoardSequence (plan section 3 "BoardSequence" items 1-8), Rust 0.2.3 side.
Not the Stage 2 module. Inputs are the converted shop snapshot (`base`) and a board spec (jokers, levels, hand size,
probabilities, seed_base, the frozen bl_small blind dict, starting dollars) as seq_py.py dumps them.

Route, per item:
 1. rng `SEQ{seed_base+k}` with empty streams (board.seeded_rng), carried across the whole sequence.
 2. every candidate previewed on the current board (`preview_play` plays on a copy), winner = first maximum in caller
    order; the winner played for real with `step(PlayHand)`.
 3. every hand's board is rebuilt from the frozen shop snapshot plus exactly Python's carried set: pool cards by
    sort_id, hand levels, joker dicts, consumables (Python's set only), Python's SEQ streams, hand size,
    probabilities, dollars, pool flags, the hands-played-this-round counter. Everything else (round_resets blind
    states, current_round targets, temp hand size, unused discards, card discarded/forced flags) comes back frozen.
 4. dollars set before every play to the running value (start + scoring dollars + round payouts - rentals), measured
    on Rust itself; blind reward, hands-left money and interest are switched off on the board (`blind.dollars = 0`,
    `modifiers.no_extra_hand_money`, `modifiers.no_interest`, `tags = []`; readers round.rs:327-356 only).
 5. blind.chips 1e300 (out of reach) except on the round's last play (0, so the engine ends the round itself);
    `hands_left = hands - h`, `hands_played = h`, `discards_left = round_resets.discards`, `discards_used = 0`.
 6. the round end is the engine's own end_round (every end-of-round joker handler, rental, perishable). Held-card
    round-end effects are neutralised: the Gold-card money is subtracted (known amount: h_dollars x (1 + Red seal +
    Mime), round.rs:85-125), a Blue-seal Planet is dropped with every other consumable not in Python's set; created
    cards vanish and destroyed cards come back because every board is rebuilt from the pool; the engine's next deal
    (discard_to_deck, round_eval) is never used.
 7. jokers removed by the engine lose their passives in the engine (hand size read back from the board).
 8. round-end streams Python never draws (idol/mail/anc/cas + ante, round.rs:276-320) are restored after the round.

Round 2 routes (report_r2.md), each switched off by one S0X_CONTROL value:
 F. frozen counts (`no_frozen`): Python's Steel, Stone and enhanced counts are frozen at view time (pure_score.scoring_view);
    Rust derives them from the board's cards each frame (cards.rs:253-332). Every board's deck (pads first, then rest
    cards, never re-centring a rank-9 card to or from Stone) is re-centred so that deck + hand hold the frozen counts.
    Fallback for Driver's License when the hand alone holds more enhanced cards than the frozen count and the two counts
    sit on different sides of 16: the joker's `extra` set to 1 (x1.0 is exact) (`no_license_param`).
 D. destruction by Sixth Sense (`no_sixth_route`): the six's post-play dict from a scratch replay with every Sixth Sense
    debuffed (the Glass route stays as in round 1). Any other destroyed card raises "no route".
 C. Cloud 9 on the round's last play (`no_c9_route`): a 9 destroyed on that play is still in Python's pool when its
    round-end step counts the nines (game.py:1977-1992); Rust has deleted it (scoring.rs:586-634). Route `nine_pad`
    (default): one deck pad per such card takes that card's rank on the round-end board. Alternative
    `S0X_C9=shatterproof`: the destroyed Glass cards' odds set out of reach on the round-end board.
 H. set_ability in play (`no_hpac`): 42404f6's Vampire and Midas call set_ability without `hands_played`
    (jokers.py:1814, 2323; card.py:214-294: 0) and rebuild the ability dict (no `played_this_ante`); Rust stamps
    G.GAME.hands_played (card.rs:827). No reader on a playing card (only Loyalty Card reads its own, joker/mod.rs:396).
    Carried as Python's: 0 and the flags dropped, where the play changed the center or re-stamped the field.

Round 3 routes (report_r3.md):
 L. Loyalty Card's `loyalty_remaining` (`no_loyalty_reset`): Rust's joker_main writes it on every play
    (joker/mod.rs:389-399, as card.lua:3632-3652); 42404f6's handler never writes it (jokers.py:1206-1223; only
    set_ability seeds it, card.py:291). No reader besides the snapshot (snapshot.rs:341, 395). Carried as Python's:
    the pre-play value restored on the carried joker.
 Per-frame joker values (Stencil and Throwback x_mult, Swashbuckler mult, cards.rs:300-345) need no route: Rust
    recomputes them after every event, and Python's checkpoint is exported in the converter's form for its own state
    (seq_py.ex_jokers). Probe `stale_perframe`: the board gets Python's bare values (x_mult 1, mult 0); must stay equal.
"""
from __future__ import annotations

import copy
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE]
import board  # noqa: E402
from jackdaw.core import Game  # noqa: E402
from jackdaw.engine.actions import PlayHand  # noqa: E402

FAR = 1e300
#: Card fields a Rust play writes that 42404f6's score_hand never wrote (Python's pool keeps its value), restored
#: from the pre-play card after every play. Each is listed in the report with its Rust source.
NOT_CARRIED = (("base", "times_played"), ("ability", "played_this_ante"), ("ability", "discarded"),
               ("ability", "forced_selection"), (None, "facing"), (None, "debuff"))
ROUND_END_STREAMS = ("idol", "mail", "anc", "cas")    # round.rs:282-320 via ante_seed (:276-279)
#: negative controls (S0X_CONTROL): no_gold, no_shatterproof, live_cashout, no_card_reset; each must make the gate fail
CONTROL = os.environ.get("S0X_CONTROL", "")
C9_ROUTE = os.environ.get("S0X_C9", "nine_pad")
HPAC_SENTINEL = -7.0
ENH = lambda c: c["center"] not in ("", "c_base")
STONE_SAFE = lambda c: c["base"].get("id") != 9      # re-centring to/from Stone changes get_id: never on a 9 (Cloud 9)


def counts(cards) -> dict:
    return {"steel": sum(c["center"] == "m_steel" for c in cards), "stone": sum(c["center"] == "m_stone" for c in cards),
            "enh": sum(ENH(c) for c in cards)}


def fix_deck(deck: list, want: dict) -> bool:
    """Re-centre deck cards (never scored, never held) so the deck holds want[steel/stone/enh]; pads come last in `deck`
    and are used first. False if impossible."""
    order = list(reversed(deck))
    ok = True
    for cat, center in (("steel", "m_steel"), ("stone", "m_stone")):
        cur = [c for c in order if c["center"] == center]
        while len(cur) > want[cat]:
            c = next((c for c in cur if cat != "stone" or STONE_SAFE(c)), None)
            if c is None: ok = False; break
            cur.remove(c); c["center"] = "m_bonus"
        while len(cur) < want[cat]:
            c = next((c for c in order if not ENH(c) and (cat != "stone" or STONE_SAFE(c))), None) or \
                next((c for c in order if ENH(c) and c["center"] not in ("m_steel", "m_stone") and (cat != "stone" or STONE_SAFE(c))), None)
            if c is None: ok = False; break
            c["center"] = center; cur.append(c)
    n = sum(ENH(c) for c in deck)
    other = [c for c in order if ENH(c) and c["center"] not in ("m_steel", "m_stone")]
    while n > want["enh"]:
        if not other: ok = False; break
        other.pop(0)["center"] = "c_base"; n -= 1
    while n < want["enh"]:
        c = next((c for c in order if not ENH(c)), None)
        if c is None: ok = False; break
        c["center"] = "m_bonus"; n += 1
    return ok


class RustBoardSequence:
    def __init__(self, base: dict, spec: dict, k: int, hands: int, discards: int, seq_hands: int) -> None:
        self.base = base
        self.spec = spec
        self.hands, self.discards, self.seq_hands = hands, discards, seq_hands
        pool = [c for a in ("deck", "hand", "discard") for c in base["areas"][a]]
        self.pool = {}
        for c in pool:                                  # Valuation.__init__: debuff cleared, face up
            c = copy.deepcopy(c); c["debuff"] = False; c["facing"] = "front"
            self.pool[c["sort_id"]] = c
        self.next_id = base["sim"]["next_sort_id"]
        self.jokers = copy.deepcopy(spec["jokers"])
        for j in self.jokers:
            j["sort_id"] = self.next_id; self.next_id += 1; j["added_to_deck"] = True
        self.joker_index = {j["sort_id"]: i for i, j in enumerate(self.jokers)}
        self.levels = copy.deepcopy(spec["levels"])
        self.consumables = copy.deepcopy(base["areas"]["consumables"])
        seed = f"SEQ{spec['seed_base'] + k}"
        self.rng = {"seed": seed, "hashed_seed": board.hashed_seed(seed), "streams": {}}
        self.hand_size = int(spec["hand_size"])
        self.normal = spec["normal"]
        self.money = int(spec["start_dollars"])         # Python's state["dollars"]
        self.dollars = 0                                # Python's seq.dollars: earned over the sequence
        self.pool_flags = copy.deepcopy(base["sets"]["pool_flags"])
        self.h = 0                                      # hands played this round
        self.frozen = counts(pool)                      # Python's view tallies (scoring_view of the same state)
        self.frozen_n = len(pool)
        self.undone: dict[str, int] = {}                # side effects undone, counted
        self._pending: dict[str, int] = {}
        self._c9_extra: dict[int, object] = {}

    def _pend(self, what: str, n: int = 1) -> None:
        """A count from building a board; flushed after the play (a final play restores `undone`)."""
        if n:
            self._pending[what] = self._pending.get(what, 0) + n

    def _flush(self) -> None:
        for k, v in self._pending.items():
            self._count(k, v)
        self._pending = {}

    def _count(self, what: str, n: int = 1) -> None:
        if n:
            self.undone[what] = self.undone.get(what, 0) + n

    # ---- the re-edit (items 3-5) ----
    def board_dict(self, hand_ids: list[int], final: bool) -> dict:
        d = copy.deepcopy(self.base)
        ids = set(hand_ids)
        hand = [copy.deepcopy(self.pool[i]) for i in hand_ids]
        if CONTROL != "no_hpac":
            for c in hand:              # route H sentinel: only set_ability writes this field; no playing-card reader
                c["ability"]["hands_played_at_create"] = HPAC_SENTINEL
        rest = [copy.deepcopy(c) for sid, c in self.pool.items() if sid not in ids]
        pads = [board.pad_card(hand[0]) for _ in hand]
        nid = self.next_id
        for p in pads:
            p["sort_id"] = nid; nid += 1
        d["sim"]["next_sort_id"] = nid
        jokers = copy.deepcopy(self.jokers)
        if CONTROL == "stale_perframe":                 # probe: the per-frame values are not inputs (recomputed)
            for j in jokers:
                if j["center"] in ("j_stencil", "j_throwback"): j["ability"]["x_mult"] = 1
                if j["center"] == "j_swashbuckler": j["ability"]["mult"] = 0
        self.license_param = False
        if CONTROL != "no_frozen":                     # route F
            readers = {j["center"] for j in jokers}
            hc = counts(hand)
            want = {cat: self.frozen[cat] - hc[cat] for cat in hc}
            infeasible = [cat for cat, jk in (("steel", "j_steel_joker"), ("stone", "j_stone")) if want[cat] < 0 and jk in readers]
            if want["enh"] < 0 and "j_drivers_license" in readers and (hc["enh"] >= 16) != (self.frozen["enh"] >= 16):
                if CONTROL != "no_license_param":
                    for j in jokers:
                        if j["center"] == "j_drivers_license": j["ability"]["extra"] = 1
                    self.license_param = True; final or self._pend("Driver's License extra set to 1 (hand alone crosses 16)")
            assert not infeasible, ("frozen-count route: no exact route", infeasible, hc, self.frozen)
            want = {cat: max(0, v) for cat, v in want.items()}
            want["enh"] = max(want["enh"], want["steel"] + want["stone"])
            before_c = [c["center"] for c in rest + pads]
            assert fix_deck(rest + pads, want), ("deck cannot hold the frozen counts", want)
            final or self._pend("deck card re-centred (frozen counts)", sum(a != c["center"] for a, c in zip(before_c, rest + pads)))
        d["phase"] = "selecting_hand"; d["pack"] = None
        for a in ("shop_jokers", "shop_vouchers", "shop_booster", "pack_cards", "play", "discard"):
            d["areas"][a] = []
        d["areas"]["hand"] = hand
        d["areas"]["deck"] = rest + pads
        d["areas"]["jokers"] = jokers
        d["areas"]["consumables"] = copy.deepcopy(self.consumables)
        d["game"]["starting_deck_size"] += len(pads)
        g = d["game"]
        g["hand_size"] = self.hand_size; g["probabilities_normal"] = self.normal; g["chips"] = 0; g["dollars"] = self.money
        d["hands"] = copy.deepcopy(self.levels)
        cr = d["current_round"]
        cr.update(hands_left=self.hands - self.h, discards_left=self.discards, hands_played=self.h, discards_used=0)
        bl = copy.deepcopy(self.spec["blind"])
        bl["chips"] = 0 if final else FAR
        if CONTROL != "live_cashout": bl["dollars"] = 0
        d["blind"] = bl
        g["blind_on_deck"] = "Small"
        if CONTROL != "live_cashout":
            d["modifiers"] = dict(d["modifiers"], no_extra_hand_money=True, no_interest=True)
        d["tags"] = []
        d["sets"]["pool_flags"] = copy.deepcopy(self.pool_flags)
        d["rng"] = copy.deepcopy(self.rng); d["run"]["seed"] = self.rng["seed"]
        d["sim"]["pending_cashout"] = 0
        return d

    def _gold_held(self, d: dict, winner: list[int]) -> int:
        """Money the engine's held-card round end pays (round.rs:85-125, 128-151): h_dollars x (1 + Red seal + Mime)."""
        mimes = sum(1 for j in d["areas"]["jokers"] if j["center"] == "j_mime" and not j["debuff"])
        held = [c for i, c in enumerate(d["areas"]["hand"]) if i not in set(winner)]
        out = 0
        for c in held:
            hd = c["ability"].get("h_dollars") or 0
            if hd > 0 and not c["debuff"]:
                out += hd * (1 + (c["seal"] == "Red") + mimes)
        return out

    _CARRIED = ("pool", "jokers", "levels", "consumables", "rng", "hand_size", "normal", "pool_flags", "money", "dollars", "undone")

    def _save(self):
        return copy.deepcopy({k: getattr(self, k) for k in self._CARRIED})

    def _restore(self, st) -> None:
        for k, v in st.items():
            setattr(self, k, v)

    def play(self, hand_ids: list[int], combos: list[list[int]]) -> dict:
        final = self.h == self.seq_hands - 1
        saved = self._save() if final else None
        d = self.board_dict(hand_ids, final=False)
        d_final = self.board_dict(hand_ids, final=True) if final else None
        self.last_board = d
        g = Game.from_dict(d)
        totals = [g.preview_play(tuple(c)).total for c in combos]
        bi = max(range(len(combos)), key=lambda i: totals[i])     # first maximum, caller order
        winner = list(combos[bi])
        before = g.to_dict()
        if final:                       # after-play checkpoint on a clone with the blind out of reach
            gc = g.clone(); gc.step(PlayHand(card_indices=tuple(winner))); a = gc.to_dict()
        else:
            g.step(PlayHand(card_indices=tuple(winner))); a = g.to_dict()
        assert a["phase"] == "selecting_hand", a["phase"]
        sc = a["sim"]["last_score"]
        assert sc["total"] == totals[bi], ("step != preview", sc["total"], totals[bi])
        removed, cards_after, destroyed = self._apply(before, a, hand_ids, winner)
        self.money += sc["dollars"]; self.dollars += sc["dollars"]
        out = {"winner": winner, "total": sc["total"], "chips": sc["chips"], "mult": sc["mult"], "hand_type": sc["hand_type"],
               "dollars_earned": sc["dollars"], "game_dollars_delta": a["game"]["dollars"] - before["game"]["dollars"],
               "jokers_removed": removed, "cards_after": cards_after, "destroyed": destroyed,
               "rng_after": dict(self.rng["streams"]),
               "jokers_after": [[self.joker_index[j["sort_id"]], j] for j in self.jokers],
               "consumables_after": copy.deepcopy(self.consumables), "levels_after": copy.deepcopy(self.levels),
               "state_after": {"dollars": self.money, "hand_size": self.hand_size, "normal": self.normal},
               "totals": totals}
        self.h += 1
        self._flush() if not final else None
        if final:
            self._restore(saved)        # the round end replays the same play from the same pre-play state
            self._c9_route(d_final, a, hand_ids)
            out["round"] = self._round_end(d_final, hand_ids, winner, sc)
        return out

    def _c9_route(self, d_final: dict, a: dict, hand_ids: list[int]) -> None:
        """Route C: the nines the last play destroys stay countable at the round end (Python keeps them in the pool)."""
        if CONTROL == "no_c9_route" or not any(j["center"] == "j_cloud_9" for j in d_final["areas"]["jokers"]):
            return
        alive = {c["sort_id"] for cards in a["areas"].values() for c in cards or []}
        hand = {c["sort_id"]: c for c in d_final["areas"]["hand"]}
        nines = [hand[s] for s in hand_ids if s not in alive and hand[s]["center"] != "m_stone" and hand[s]["base"].get("id") == 9]
        if not nines:
            return
        self._count("Cloud 9: nine destroyed on the last play", len(nines))
        if C9_ROUTE == "shatterproof":
            for c in nines:
                assert c["center"] == "m_glass"; self._c9_extra[c["sort_id"]] = c["ability"]["extra"]; c["ability"]["extra"] = 1e308
            return
        pads = [c for c in d_final["areas"]["deck"] if c["sort_id"] >= self.next_id and c["base"].get("id") != 9 and c["center"] != "m_stone"]
        assert len(pads) >= len(nines), "Cloud 9 route: not enough pads"
        for p, c in zip(pads, nines):
            p["front"] = c["front"]; p["base"] = copy.deepcopy(c["base"]); p["base"]["times_played"] = 0

    def _apply(self, before: dict, a: dict, hand_ids: list[int], winner: list[int]):
        """Carry Python's set from the post-step dict `a` (item 3)."""
        cards_after, destroyed = self._carry_cards(before, a, hand_ids, winner)
        now = {x["sort_id"] for x in a["areas"]["jokers"]}
        removed = [self.joker_index[j["sort_id"]] for j in self.jokers if j["sort_id"] not in now]
        old_extra = {j["sort_id"]: j["ability"].get("extra") for j in self.jokers if j["center"] == "j_drivers_license"}
        old_loyal = {j["sort_id"]: j["ability"].get("loyalty_remaining") for j in self.jokers if j["center"] == "j_loyalty_card"}
        self.jokers = copy.deepcopy(a["areas"]["jokers"])
        for j in self.jokers:           # route F fallback: the board-only `extra` = 1 is not carried
            if j["sort_id"] in old_extra: j["ability"]["extra"] = old_extra[j["sort_id"]]
            if j["sort_id"] in old_loyal and CONTROL != "no_loyalty_reset":     # route L
                if j["ability"].get("loyalty_remaining") != old_loyal[j["sort_id"]]:
                    self._count("Loyalty loyalty_remaining reset")
                j["ability"]["loyalty_remaining"] = old_loyal[j["sort_id"]]
        self.levels = copy.deepcopy(a["hands"])
        self._carry_consumables(a)
        rng_prev = self.rng["streams"]
        self.rng = copy.deepcopy(a["rng"])
        if CONTROL != "no_sixth_stream":    # Sixth Sense's Spectral (create_card key 'Spectralsixth<ante>'); Python creates none
            for k in [k for k in self.rng["streams"] if k.startswith("Spectralsixth")]:
                if self.rng["streams"][k] != rng_prev.get(k):
                    self._count("stream Spectralsixth<ante> restored")
                    if k in rng_prev: self.rng["streams"][k] = rng_prev[k]
                    else: del self.rng["streams"][k]
        self.hand_size = a["game"]["hand_size"]; self.normal = a["game"]["probabilities_normal"]
        self.pool_flags = copy.deepcopy(a["sets"]["pool_flags"])
        return removed, cards_after, destroyed

    def _shatter_proof(self, before: dict, winner: list[int], sids: list[int]) -> dict:
        """The destroyed Glass cards' post-scoring dicts: the same play on a scratch copy of the pre-play board with
        each such card's Glass odds (`ability.extra`, read only by the shatter roll, scoring.rs:598-605) set out of
        reach, so the card survives with every mutation the play gave it; `extra` is put back on the carried copy."""
        d = copy.deepcopy(before)
        played = [d["areas"]["hand"][i] for i in winner]
        for c in d["areas"]["hand"]:
            if c["sort_id"] in sids:
                sixth = (len(winner) == 1 and c is played[0] and c["center"] != "m_stone" and c["base"].get("id") == 6
                         and d["current_round"]["hands_played"] == 0
                         and any(j["center"] == "j_sixth_sense" and not j["debuff"] for j in d["areas"]["jokers"]))
                if sixth:                                            # route D (control: the pre-play dict)
                    if CONTROL != "no_sixth_route":
                        for j in d["areas"]["jokers"]:
                            if j["center"] == "j_sixth_sense": j["debuff"] = True
                    self._count("Sixth Sense six restored (scratch replay, Sixth Sense debuffed)")
                elif c["center"] == "m_glass":
                    c["ability"]["extra"] = 1e308
                else:
                    raise AssertionError(("destroyed card: no route", c["center"], c["front"]))
        g = Game.from_dict(d)
        g.step(PlayHand(card_indices=tuple(winner)))
        a = g.to_dict()
        where = {c["sort_id"]: c for cards in a["areas"].values() for c in cards or []}
        old = {c["sort_id"]: c for c in before["areas"]["hand"]}
        out = {}
        for sid in sids:
            if sid not in where:                     # control no_sixth_route: the pre-play dict (wrong on purpose)
                out[sid] = copy.deepcopy(old[sid]); continue
            c = copy.deepcopy(where[sid]); c["ability"]["extra"] = old[sid]["ability"]["extra"]; out[sid] = c
        return out

    def _carry_cards(self, before: dict, a: dict, hand_ids: list[int], winner: list[int]):
        where = {c["sort_id"]: c for cards in a["areas"].values() for c in cards or []}
        prev = {c["sort_id"]: c for c in before["areas"]["hand"]}
        destroyed = [sid for sid in hand_ids if sid not in where]
        if destroyed:                               # Python keeps destroyed cards in the pool, with their mutations
            self._count("destroyed card restored (shatter-proof replay)", len(destroyed))
            where = {**where, **(prev if CONTROL == "no_shatterproof" else self._shatter_proof(before, winner, destroyed))}
        out = {}
        for sid in hand_ids:
            new = copy.deepcopy(where[sid])
            for sec, f in (() if CONTROL == "no_card_reset" else NOT_CARRIED):
                src, dst = (prev[sid], new) if sec is None else (prev[sid][sec], new[sec])
                if (f in dst) != (f in src) or dst.get(f) != src.get(f):
                    self._count(f"card {f} reset")
                    if f in src: dst[f] = src[f]
                    else: dst.pop(f, None)
            if prev[sid]["center"] != new["center"]:
                self._count(f"(seen) center changed in play {prev[sid]['center']}->{new['center']}")
            hp = "hands_played_at_create"
            if CONTROL != "no_hpac":
                if new["ability"].get(hp) != HPAC_SENTINEL:
                    # route H: set_ability ran in the play (only it writes the field, card.rs:820-830); Python's
                    # set_ability rebuilds the ability dict (card.py:244-264): stamp 0, no played_this_ante / discarded
                    self._count("card set_ability in play: hands_played_at_create 0, ante/discard flags dropped")
                    new["ability"][hp] = 0
                    for f in ("played_this_ante", "discarded"):
                        new["ability"].pop(f, None)
                else:
                    new["ability"][hp] = self.pool[sid]["ability"].get(hp)
            self.pool[sid] = new
            out[sid] = new
        return out, destroyed

    def _carry_consumables(self, a: dict) -> None:
        keep = {c["sort_id"] for c in self.consumables}
        now = a["areas"]["consumables"]
        self._count("created consumable removed", sum(1 for c in now if c["sort_id"] not in keep))
        self.consumables = [copy.deepcopy(c) for c in now if c["sort_id"] in keep]

    def _round_end(self, d: dict, hand_ids: list[int], winner: list[int], sc_clone: dict) -> dict:
        """The round's last play again, on the board with the blind reachable: the engine ends the round itself."""
        rng_before = copy.deepcopy(d["rng"]["streams"])
        g = Game.from_dict(d)
        before = g.to_dict()
        g.step(PlayHand(card_indices=tuple(winner)))
        a = g.to_dict()
        assert a["phase"] == "round_eval", a["phase"]
        sc = a["sim"]["last_score"]
        assert sc == sc_clone, ("final play differs from its clone checkpoint", sc, sc_clone)
        gold = 0 if CONTROL == "no_gold" else self._gold_held(before, winner)
        delta = a["game"]["dollars"] - before["game"]["dollars"] - sc["dollars"]
        paid = a["sim"]["pending_cashout"] + delta - gold
        self._count("held Gold-card money subtracted ($)", gold)
        removed, _, _ = self._apply(before, a, hand_ids, winner)
        for sid, x in self._c9_extra.items():      # route C, shatterproof variant: the carried card gets its odds back
            self.pool[sid]["ability"]["extra"] = x
        self._c9_extra = {}
        self._flush()
        streams = self.rng["streams"]
        ante = self.base["round_resets"]["ante"]
        for key in ROUND_END_STREAMS:
            kk = f"{key}{ante}"
            if streams.get(kk) != rng_before.get(kk):
                self._count(f"stream {key}<ante> restored")
                if kk in rng_before: streams[kk] = rng_before[kk]
                else: streams.pop(kk, None)
        self.money += sc["dollars"] + paid; self.dollars += sc["dollars"] + paid
        self.h = 0
        return {"paid": paid, "cashout": a["sim"]["pending_cashout"], "eor_delta": delta, "gold_held": gold,
                "rng_after": dict(streams), "jokers_removed": removed,
                "jokers_after": [[self.joker_index[j["sort_id"]], j] for j in self.jokers],
                "consumables_after": copy.deepcopy(self.consumables),
                "state_after": {"dollars": self.money, "hand_size": self.hand_size, "normal": self.normal},
                "pool_flags": copy.deepcopy(self.pool_flags)}
