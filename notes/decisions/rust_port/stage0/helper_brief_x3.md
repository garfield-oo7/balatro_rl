# Helper brief: Stage 0 (x) round 3 — the 8 remaining readers on BoardSequence (prototype)

You are an Opus 5.5 helper on the jackdaw Rust 0.2.3 port (balatro_rl). Worktree:
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`. Write ONLY under `notes/decisions/rust_port/stage0/x/`
(you may extend `seq_py.py`, `rust_board_sequence.py`, `seq_rs.py`, `run_batch.sh`; rounds 1 and 2 must still reproduce
byte-identical Rust logs apart from timing — check it). Read-only elsewhere; no commits, pushes, installs. One process at
a time, at most 1 core (`taskset -c 5`, `OMP_NUM_THREADS=1`). Never use game seeds 100000-100299 or 200000-200029 (walk
seeds 700101-700143 only). Do not start sub-agents. One other helper works in `stage0/deckvalue/`; do not touch it. If the
harness refuses to write your report, put its full text in your final reply.

## Why

The reader audit (`stage0/readers/report.md`, "Note (BS gap)") lists 8 readers of frozen or carried fields that neither
x round 1 (`x/report.md`) nor round 2 (`x/report_r2.md`) tested on `BoardSequence`: Joker Stencil, Swashbuckler,
Abstract Joker, Blueprint/Brainstorm (copying a reader), Throwback (`skips`), Fortune Teller (`consumable_usage` Tarot),
Loyalty Card (run `hands_played` vs `hands_played_at_create`), Card Sharp (`played_this_round`). Python's BoardSequence
replaces `jokers`, `dollars`, `hands_left` on `self.gs` (`pure_score.py:308-312`) and carries the rest of its view; the
Rust board must carry `skips`, consumable usage, `hands_played` (advancing per play as Python does, or not, whichever
Python does), per-hand `played_this_round`, and the jokers with real sell costs (use `set_cost()`; `create_joker` leaves
`sell_cost` 0, see the audit).

## Task

1. Boards (N = 16, seeds from 700103-700107): each reader alone where it fires, plus one combined board (Stencil,
   Swashbuckler, Throwback, Fortune Teller, Loyalty) and one with Blueprint + Brainstorm copying Stencil / Card Sharp.
   Set `skips` 3 and Tarot usage 2 on the raw state; Loyalty timed so it fires inside the sequence (and a control a hand
   off). Prove each reader fires (Python total vs a control board without it), as the audit's `fire_check.py` does.
2. Compare as rounds 1-2: winners, totals, mutations, RNG, payouts, dollars, means. Note especially how Loyalty and Card
   Sharp evolve across the sequence's plays and round ends in each engine, and Swashbuckler when a joker's sell value
   grows (e.g. Egg) across round ends.
3. Every case ends exact by a stated route, or with a minimal reproducer and both engines' lines (then an owner
   question; do not argue rarity). Negative control per new route.

## Output

`x/report_r3.md`: commands, boards, per case compared / equal, routes, controls, round 1-2 reproduction check. Short
plain sentences; label it a prototype. Final reply: a 10-line summary.
