# BLOCK the frozen B3 launch at 48aca84c

Reviewed `aaa3fa07..48aca84c` for the three 200M runs. One issue changes the training objective. Two affect evaluation.

## Before training

**The repeat target differs from H1.** `notes/decisions/v3/synergy_prior/prereg.md:11` specifies `(1, 0, 0)` after a move. The prototype implements the per-family rule in `design.md:30`. PyTorch checks the two counters independently (`scripts/v3_policy.py:335-342`), as do both Metal paths (`scripts/v3_metal_train.mm:6657-6660,2897-2899,3902-3904`).

I used the native SelectingHand fixture in `tests/test_v3_synergy_stack.py:255-278` with three jokers, moved slot 0 to 1, and checked the anchored PyTorch gradient with both entries still legal. The unused family still gets an upward push at low probability.

| First move | Effective target (real, joker, card) |
| --- | --- |
| MoveJoker | (0.995, 0, 0.005) |
| MoveCard | (0.990, 0.010, 0) |

Resolve this before launch. To retain the tested B3 recipe, explicitly freeze the per-family rule. A joint brake requires changing both backends and checking the changed recipe.

## Before scoring

**The hand and pack entry counts silently report zero.** `scripts/v3_eval.py:263-266` returns before the type-17 counter at lines 274-282. The native resolver returns no committed action for MoveCard entry (`scripts/native_eval.py:119-126`, `native/crates/balatro_native/src/native.rs:1058-1066`). Game seed 1100017 in `logs/proto/eval_protoA_110m_dev200/ckpt/protoA_s2_on_g1_V3.jsonl:18` records one completed move and one changed play order, yet both entry counts are zero. Count the raw top-level entry before resolution so the H1 phase breakdown is usable.

**The required milestone validation cannot pass.** `notes/decisions/v3/synergy_prior/prereg.md:49-50` requires `panel_valid.py` on every panel. The trainer records milestones under `ckpt/ppo_<step>_steps.zip` (`scripts/train_ppo_baseline.py:1891-1899`). The validator requires each run's `final.zip` and its ledger entry (`scripts/panel_valid.py:62-74,116-117`). I reproduced rejection with the ledger-matched B3 recovery ZIP at 5,006,359 steps. The final ZIP passed that check. Use checkpoint-aware ledger and identity validation for 100M and 150M. Enforce zero forced exits separately on every panel because `scripts/panel_valid.py:140-149` omits that gate.
