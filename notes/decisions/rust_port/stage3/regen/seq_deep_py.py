"""Stage 3 step 5: the stage-2 arms' shop visits again with per-hand `BoardSequence` records, 42404f6 side (py-42404f6,
frozen checkout, one core). notes_123 open point 3: the 2.1 records hold each play's score fields and each round end's
jokers, not the per-hand winner, RNG or card states that step 5's checks need.

Runs `shop_visits_py.py`'s recorder unchanged (same hooks, same record format, same seeds as 2.1) with one addition:
`pure_score.BoardSequence` is replaced by `DeepSequence`, a subclass whose `play` is pure_score's body verbatim plus a
capture of the winning combo (as stage0/x/seq_py.py's LoggedSequence). Every play and round end still writes 2.1's
record; for the first K_DEEP samples of every board (sample k = seed - seed_base, the `SEQ<seed_base + k>` seed) the
record also holds:
- play: `winner` (indices into the hand), `rng_after` (the SEQ generator's streams), `cards` ({pool index: the card
  exported} for each hand card whose export the play changed), `jokers_after` (every joker exported), `levels_after`
  when a level changed, `consumables_after` (sort_ids);
- end_round: `rng_after`, `consumables_after`, `pool_flags`.
The shallow fields are the same calls as 2.1's, so they must equal the 2.1 files (determinism check, xcheck).

Usage: seq_deep_py.py ARM FIRST_SEED N_GAMES OUT   (ARM one of C2 C2s D2 E2; seeds as 2.1: 790601+, 790701+, 790801+,
790901+). Output tag `<ARM>`, under OUT (use a folder other than 2.1's, e.g. /tmp/jru/stage3_seqdeep)."""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shop_visits_py as sv  # noqa: E402  (installs the recorder's hooks)

import pure_score  # noqa: E402
from jackdaw.engine.scoring import score_hand  # noqa: E402

K_DEEP = 2
_Base = pure_score.BoardSequence          # with shop_visits_py's shallow play / end_round hooks installed


class DeepSequence(_Base):
    def __init__(self, gs, cards, seed):
        super().__init__(gs, cards, seed)
        self.k = seed % 1000                  # seed = seed_base + k, seed_base = (s % 1e6) * 1000 (ss:179)
        self.deep = self.k < K_DEEP

    def play(self, hand, combos, hands_left):
        cards = [self.cards[i] for i in hand]
        before = {i: sv.ex_card(self.cards[i]) for i in hand} if self.deep else None
        lv_before = sv.jsafe(sv.CV._export_hands(self.levels)) if self.deep else None
        # ---- pure_score.BoardSequence.play, verbatim, plus the winner
        game_state = self._game_state(hands_left)
        probs = self.state["probabilities"].get("normal", 1)
        blob = pickle.dumps((cards, self.levels, self.blind, self.jokers, self.rng, self.consumables), protocol=pickle.HIGHEST_PROTOCOL)

        def score(c, levels, blind, jokers, rng, consumables, combo):
            idx = set(combo)
            return score_hand(played_cards=[c[i] for i in combo], held_cards=[x for i, x in enumerate(c) if i not in idx],
                              jokers=jokers, hand_levels=levels, blind=blind, rng=rng, probabilities_normal=probs,
                              game_state=dict(game_state), back_key=self.gs.get("selected_back_key"), blind_chips=blind.chips,
                              consumables=consumables)

        best = max(combos, key=lambda combo: score(*pickle.loads(blob), combo).total)
        result = score(cards, self.levels, self.blind, self.jokers, self.rng, self.consumables, best)
        self.hands_this_round += 1
        if result.dollars_earned:
            self.state["dollars"] += result.dollars_earned
            self.dollars += result.dollars_earned
        for j in result.jokers_removed:
            if j in self.jokers:
                self.jokers.remove(j)
                j.remove_from_deck(self.state)
        # ---- 2.1's shallow record (shop_visits_py.seq_play), then the deep fields
        rec = {"op": "play", "hand": [int(i) for i in hand], "n_combos": len(combos), "hands_left": hands_left,
               "total": result.total, "chips": result.chips, "mult": result.mult, "hand_type": str(result.hand_type),
               "dollars_earned": result.dollars_earned, "jokers_removed": [j.sort_id for j in result.jokers_removed],
               "state_dollars": self.state["dollars"], "hand_size": self.state["hand_size"]}
        if self.deep:
            after = {i: sv.ex_card(self.cards[i]) for i in hand}
            lv = sv.jsafe(sv.CV._export_hands(self.levels))
            rec.update(k=self.k, winner=[int(i) for i in best], rng_after=sv.jsafe(sv.CV._export_rng(self.rng)["streams"]),
                       cards={str(i): after[i] for i in hand if after[i] != before[i]},
                       jokers_after=[sv.ex_card(j) for j in self.jokers],
                       consumables_after=[c.sort_id for c in self.consumables],
                       cards_destroyed=[c.sort_id for c in getattr(result, "cards_destroyed", []) or []])
            if lv != lv_before:
                rec["levels_after"] = lv
        sv.log("seq", rec)
        return result

    def end_round(self, hands_left=0, discards_left=0):
        paid = super().end_round(hands_left, discards_left)          # the 2.1 hook logs the shallow record
        if self.deep and sv.R is not None and sv.R.cur is not None:
            rec = sv.R.cur["seq"][-1]
            assert rec["op"] == "end_round"
            rec.update(k=self.k, rng_after=sv.jsafe(sv.CV._export_rng(self.rng)["streams"]),
                       consumables_after=[c.sort_id for c in self.consumables],
                       pool_flags=sv.jsafe(dict(self.state.get("pool_flags") or {})))
        return paid


pure_score.BoardSequence = DeepSequence

if __name__ == "__main__":
    assert sys.argv[1] in ("C2", "C2s", "D2", "E2"), sys.argv[1]
    sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], "--tag", sys.argv[1]]
    sv.main()
