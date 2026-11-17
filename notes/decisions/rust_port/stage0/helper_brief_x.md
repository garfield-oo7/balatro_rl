# Helper brief: Stage 0 item (x), BoardSequence on Rust 0.2.3 (prototype)

You are an Opus 5.5 helper on the jackdaw Rust 0.2.3 port (balatro_rl). Worktree:
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`. Write ONLY under `notes/decisions/rust_port/stage0/x/`.
Read-only elsewhere; no commits, pushes, installs, venv changes. CPU: one process at a time, at most 1 core, set
`OMP_NUM_THREADS=1`. Never use game seeds 100000-100299 or 200000-200029 (use the walk seeds 700101-700143). If the
harness refuses to write `x/report.md`, put the full report text in your final reply instead.

## Goal

Prove (or disprove, case by case) that shop C stage 2's `BoardSequence` can be reproduced on Rust bit for bit: per hand
the winner, its score, the RNG state after the play, card and joker mutations; per round the payout and the RNG state
after the round end on the streams Python's `SEQ` generator drew; per sample the mean score and `dollars`.

## Read first

1. The frozen plan `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md`, section 3 "`BoardSequence`" items 1-8 (the
   specification you implement; item 3 includes the freeze erratum on the exact carried set), "RNG contract" (sequence
   mode), "Scoring compatibility layer", and section 1 allowed difference 1 (rule fixes and their gate).
2. Python: `~/.t3/worktrees/balatro_rl/pre-rust-port/scripts/pure_score.py:270-355` (`BoardSequence`),
   `scripted_shop.py:147-290` (`Valuation`, `_view`, `_sequences`, stage 2 draws, `SEQ_ROUNDS = SEQ_HANDS = 3`,
   `N_HANDS = 32`), 42404f6 `jackdaw/engine/game.py` `_joker_end_of_round_effects` in
   `~/.cache/jdvenvs/py-42404f6/lib/python3.13/site-packages/jackdaw/engine/`.
3. Rust: `git -C ~/personal_projects/jackdaw-balatro show upstream/dev:crates/jackdaw-core/src/<file>` (round.rs
   end_round incl. :200-223 targets and flags, flow.rs incl. :95-97 and :613-627 settlement, joker end-of-round
   handlers, snapshot.rs). Python API: `from jackdaw.core import Game` (`from_dict`, `to_dict`, `clone`,
   `preview_play`, `step`, `record_scoring`, `last_score`).
4. Stage 0 work to reuse: `notes/decisions/rust_port/stage0/convert.py` (`py_state_to_snapshot`), `board.py`
   (`shop_board` builds a shop C stage-1 board from a converted shop state; `seeded_rng`), `iii/shopboard_py.py` (how to
   rebuild a Valuation on a walk's first shop state, with synthetic edits), `stage0.md` (results so far: NOPEEK rolls
   equal Python's; Bull/Bootstraps `dollar_buffer` and G22 `8ball` are the rule-fix candidates; the converter walk's
   timing classes in `walks/agg_700101_700143.txt`). Walk tapes: `/tmp/jru/wb/w<seed>.jsonl`.

## Task

1. Python side: on the first shop state of at least 5 walk seeds, build `Valuation(raw, seed, n_hands=N, stage=2)` for
   10 boards in total (joker sets that exercise the spec: a high-scoring early hand; scaling jokers Green Joker, Ride the
   Bus, Runner, Square, Ice Cream, Hiker (perma_bonus carried across hands); random round-end jokers Gros Michel and
   Cavendish (their extinction rolls), Popcorn, Turtle Bean decay, Rocket, Golden Joker, Cloud 9, Egg, Gift Card; a
   following Bull or Bootstraps hand; Supernova or Obelisk (hand_levels `played` carried); a rental joker), and record per
   sample k, per hand: the pool indices dealt, the winner combo, its `ScoreResult` fields, `dollars_earned`,
   `jokers_removed`, the joker abilities and the cards' changed fields after the play, the `SEQ` PseudoRandom state
   after each play and after each `end_round`, each round's payout, and the final mean and `dollars`. Use a small N
   (e.g. 4) and check your logged means equal `val.board(...)` / `val._eval(...)` exactly.
2. Rust side: implement the plan's items 1-8 as a prototype class `RustBoardSequence` in `x/rust_board_sequence.py`
   (board from the converted shop state; `SEQ{seed_base+k}` seeded rng, empty streams, carried across the sequence;
   winner chosen on clones in caller order, first maximum; the winner played for real with `step`; re-edit before every
   hand from the frozen view plus exactly Python's carried set, cards by `sort_id`; `dollars` reset to Python's running
   value; blind chips out of reach until the round's last play (first confirm no scoring reader uses `blind.chips` in
   either engine); `hands_left` per play so the engine's decrement gives `hands - 1 - h`; round end with every
   end-of-round joker handler; held-card round-end effects neutralised; created cards removed and destroyed cards
   restored; the engine's next deal not used; streams other than Python's `SEQ` draws restored and listed with source
   lines; `jokers_removed` undoing passives (hand size)). Compare against step 1 at every checkpoint.
3. For each difference: is it an admitted rule-fix candidate (cite the Rust source line and give a minimal reproducer,
   e.g. Bull/Bootstraps `dollar_buffer`, G22), a spec item the prototype got wrong (fix and rerun), or a case with no
   exact route (describe precisely: which item of the spec fails, on which board, the count; this would become an owner
   question)?

## Output

`notes/decisions/rust_port/stage0/x/report.md`: commands, the boards, a table per checkpoint (hands compared, winners
equal, scores equal, RNG equal on Python's streams, mutations equal, payouts equal, means and dollars equal), every
difference with its class, the list of Rust round-end side effects the prototype undoes (each with its source line), and
cost per sample. Plain short sentences; label it a prototype. Final reply: a 12-line summary.
