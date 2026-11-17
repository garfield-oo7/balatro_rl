"""Stage 2 step 6 on jackdaw 0.2.3 (py-rust023): the legacy pass of the ported hand_features against 42404f6.

A gate on the 2.1 legacy records (test_rs_feat_support.legacy_gate): every state of the copied golden walk (2,147;
seeds 751001-751120) transferred into the ported scored-menu stack; `hand_summary` (46) and `menu` (500) bit-equal,
and on the hand-play states `need`, the structural combo list, per combo `(total, hand_type)`, every COMPARED_FIELDS
field and `mismatch_reasons`. The differences are the step 4 classes only: dna_held_copy (751043, 3 states and 3
combos; reproduced by the board with DNA debuffed) and red_seal_held (7 combos, dollars only: no observation key
moves). Tables: 45 states differ from 42404f6's, all classified (43 subsample draws on hands over 8 cards, 2 Aura
expansions in an Arcana pack, Stage 1 edit (c)); their menus are compared on 42404f6's slots.

Score check: the walk's own plays (scorecheck_py.py log), stepped from the transferred pre-state through the ported
wrapper: `score/last` and the counter that moved equal 42404f6's on every checked play.

K2 (Stage 1 rule): with the legacy, honest and run10 stacks, at most one Game.hand read per step. The legacy pass reads
none outside hand play; the honest summary's face-down count reads the hand in every phase through the same per-step
memo (follow-up 1, coordinator ruling)."""
from __future__ import annotations

import numpy as np
import pytest

import test_rs_feat_support as F

need_s2 = pytest.mark.skipif(not (F.S2 / "golden" / "legacy").is_dir(), reason=f"Stage 2 data missing in {F.S2}")
need_sc = pytest.mark.skipif(not (F.S678 / "scorecheck_legacy.jsonl.gz").exists(),
                             reason=f"score-check log missing in {F.S678} (stage2/build/scorecheck_py.py, notes_678.md)")


@need_s2
def test_legacy_A_gate_on_every_21_record():
    g = F.legacy_gate()
    assert not g.unexplained, g.unexplained[:5]
    assert g.states == 2147
    assert g.equal["hand_summary"] == g.equal["menu"] == 2144
    assert dict(g.classified) == {("hand_summary", "dna_held_copy"): 3, ("menu", "dna_held_copy"): 3}
    x = g.extra
    assert x["need_equal"] == x["combo_list_equal"] == 1167
    assert x["combos"] == 5275 and x["combo_total_type_equal"] == 5272 and x["mismatch_reasons_equal"] == 5275
    assert x["combo_fields_equal"] == 5265 and x["combo_class|dna_held_copy"] == 3 and x["combo_class|red_seal_held"] == 7
    assert "combo_class|None" not in x
    assert x["table_equal"] == 2102 and x["table_class|subsample"] == 43 and x["table_class|aura"] == 2


@need_s2
@need_sc
def test_score_check_replay_equals_42404f6():
    out = F.scorecheck_replay("legacy")
    c = out["counts"]
    assert not out["diffs"], out["diffs"][:5]
    assert c["plays"] == 645 and c["checked_py"] == c["checked_rs"] == c["last_equal"] == 10
    assert c["moved|checks,matches"] == 10 and c["unchecked_both"] == 635


def test_table_class_control():
    """Control: a table difference on an 8-card hand, or outside the PlayHand / Discard / Aura types, is not
    classified."""
    rec = {"table": [[0, None, [0]], [0, None, [1]]], "snap": {"areas": {"hand": [{}] * 8, "consumables": []}}}
    assert F.table_class(rec, [[0, None, [0]], [0, None, [2]]]) is None
    rec9 = {"table": rec["table"], "snap": {"areas": {"hand": [{}] * 9, "consumables": []}}}
    assert F.table_class(rec9, [[0, None, [0]], [0, None, [2]]]) == "subsample"
    assert F.table_class(rec9, [[0, None, [0]], [8, 0, None]]) is None


@pytest.mark.parametrize("mode", ["legacy", "honest", "dm"])
def test_k2_at_most_one_hand_read_per_step_through_the_feature_stacks(mode, monkeypatch):
    from jackdaw.core import Game
    reads = []
    orig = Game.hand

    def counting(self):
        reads.append(1)
        return orig.fget(self)

    env = F.stack(mode, prefix="K2")
    rng = np.random.default_rng(757021)
    monkeypatch.setattr(Game, "hand", property(counting))
    per_step, outside, steps, scored = [], 0, 0, 0
    for seed in range(757021, 757025):
        reads.clear()
        obs, _ = env.reset(seed=seed)
        done = False
        while not done:
            env.action_masks()
            phase = env.cache.phase
            per_step.append(len(reads))
            if phase != "selecting_hand":
                outside += len(reads)
            scored += bool(obs["menu"].any())
            reads.clear()
            obs, _, term, trunc, _ = env.step(int(rng.choice(np.flatnonzero(env.action_masks()))))
            steps += 1
            done = term or trunc
    assert steps > 30 and scored > 5 and max(per_step) <= 1, (steps, scored, max(per_step))
    # outside hand play the legacy pass reads no hand; the honest summary's face-down count ([60]) reads it in every
    # phase, as 42404f6 did, through the same per-step memo (follow-up 1), so still at most one read per step
    if mode == "legacy":
        assert outside == 0, outside
    else:
        assert outside > 0, outside
