# Score API, next step for the speed gate (A5 step 4): plan for the owner's approval

10 Nov 2026, build thread on `jackdaw-score-api`. Nothing here is built. Facts: `build.md` sections "Speed gate A5"
and "Where a step's time goes"; owner decisions 10, 12, 14 and 15 in `decisions.md`.

## Where we are

Checkpoint-driven steps/s on the Mac, with the policy:

| Driver | 42404f6 | Rust today | Rust with the score API | Gate (match or beat 42404f6) |
|---|---|---|---|---|
| run07_s1 | 1,272 | 351 | 747 | not met (0.59x) |
| run10_s1 | 219 | 47 | 297 | met (1.35x) |

After the score API, the engine step is 1-4% of the time. More than half of the step goes to reading game state
into Python through JSON. On run07 one read dominates: the draw pile, read whole (about 44 cards, every field) once
per step to compute 19 numbers of the observation (rank counts, suit counts, pile size).

## Proposed steps, in order

| # | What | Where | Pattern it replaces (Stage 3's A8 list) | Expected effect | Proof |
|---|---|---|---|---|---|
| 1 | A small additive engine call that returns each draw-pile card's rank and suit (for example `Game.area_rank_suits("deck")`, a tuple of `(rank_id, suit)` pairs), and `hand_features.deck_features` reading it when the wheel has it (the old read stays as the fallback, as `api_available()` does now) | jackdaw (Rust + binding), our `hand_features.py` | per-board decode: whole cards decoded to read two fields | run07 about 1,300 steps/s (estimate from the unprofiled timers), so the run07 gate is probably met | the oracle again: suite, T and C byte-equal or content-equal to the official wheel, as for 4.1 and 4.2; then the speed table re-measured |
| 2 | Decision 10's batch call: one Rust call per step scores the discard menu's draws (and later the lookahead's nodes), returning the low totals, so no Scorer per draw | jackdaw + `discard_menu.py` / `rust_score.py` | one board per what-if, decoded in Python | run10 above 297 steps/s; Stage 3's lookahead cheaper | same oracle, plus Stage 3's recorded A and T outputs at fold-in |
| 3 | Only if step 1 falls short: native views in the jackdaw wrapper (Rust builds the Python objects, no JSON text) | jackdaw's Python wrapper | per-board decode, everywhere | every view cheaper; the largest upstream change | same oracle |

Step 1 is the smallest change that can meet the gate. It goes to upstream as a second small PR after the score API
PR, so the first PR is not held up. Step 2 is the plan of decision 10 and follows step 1. Step 3 is held in reserve.

## Not proposed

- A faster `_from_json` in Python (skip the walk when the text has no `"$f"`). It would help every view at once, but
  it keeps the JSON round trip that A8 points away from. It is listed here only for contrast.
- Any change to the observation or the rules: every step keeps outputs bit-equal (A8).

## Cost

Step 1: about half a day of agent time (Rust call, binding, the Python switch, a patched wheel, the oracle on the Mac
about 30 minutes, the speed table about 45 minutes). Step 2: 1-2 days. Mac only, at most 4 processes.
