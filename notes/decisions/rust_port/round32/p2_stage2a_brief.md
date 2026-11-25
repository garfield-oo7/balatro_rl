# Round 32 Phase 2, build stage 2a brief: arms, P32 and S32, horizon, dispatcher, timing and D

**Goal.** Phase 2 estimates, for 8 frozen late-window rules (K1, K2, K4, K5, K7, K9, K11, K12), the paired change in
reach-and-clear probability of later blinds when the rule acts at its first qualifying state versus the baseline's
recorded decision. Stage 2a builds everything the Mac runs need: the two arms and their continuation, target
recording, the dispatcher with worker isolation and caps, and the timing batch that sets D. Stage 2b (estimator,
AUC, statuses, rule table) is separate and is built while the runs play.

**Frozen texts, in precedence:** `round32/amendment_A5.md` v3, `amendment_A4.md` v3 (all items), `amendment_A3.md`
v3, A2 v4, A1 v2, plan v4 (`rust_port/round32_plan.md`) sections 2, 4 (the rules, U_T, L_T, L_S, L_V, T\*,
preferred rank and suit), 6.2-6.6, 9, 10. Roster: `round32/phase2_roster.md`. Facts: `round32/facts/phase2_build_facts.md`.

**Builds on (import, do not fork):** stage 1 (`round32_p2_map.rebuild`, `round32_p2_check.scorable`,
`round32_rr_bare.fire` and `ao_apply`), the allocator (`round32_p2_alloc`), Phase 1's rule selectors and the
qualifying walk (`scripts/round32_rules.py`), Round 24's preview-best-play (`scripts/round24_clear.py:75-110`).
Stage 1 code is under review; 2a must not edit stage 1 or Phase 1 files.

## Deliverables (module names bind the tests)

1. `scripts/round32_p2_arms.py`: `play_pair(public, descriptor, bank, draw) -> PairResult` with per-arm results
   (one reach-and-clear outcome per requested target cell: cleared / not cleared / unsupported with reason), the cash
   difference at the qualifying visit's exit, flags (treatment refusal of the recorded first decision, face-down
   decision reached, Mr. Bones save) and a pair status (ok, or unsupported with reason). Implements plan 6.2's arms
   and V for every anchor kind and rule, the RR78 anchor replay with hard guards, packs, K12, kind (c), the exit
   sequence (RR78 at most once per arm in the qualifying visit, AO v1, NextRound), and the treatment candidate
   sequences of section 4.3 for the 8 roster rules.
2. `scripts/round32_p2_policy.py`: P32 (plan 6.3, A4 items 2, 3, 6): hands by preview-best-play on a preview copy;
   the face-down rule; S32 at each later shop; every blind selected; horizon from the qualifying point's next blind
   through the following ante's Boss, capped at the Ante 8 Boss; A3 item 2 (Fortune Teller or Satellite acquired,
   The Fool) and A3 item 6 (active Ox before an exact `most_played_poker_hand`) as unsupported draws.
3. `scripts/round32_p2_dispatch.py`: builds work units (A4 item 8: one rule at one canonical anchor, reused across
   its selected targets) from the allocation; joins capture records (recorded first decision, firing key, visit
   facts; the M2 ruling: an in-scope kind (a) exit or kind (b) point must carry validated RR78 facts from its
   archive row, else "reconstruction gap"); runs `scorable` per anchor before dispatch; builds the A4 item 9
   descriptor; runs workers as separate processes that receive the public state and descriptor on stdin and cannot
   open capture or fixture paths; asserts `isolation_state` around each continuation; resumes per unit from `--out`;
   charges active seconds to a host ledger and stops dispatch at the hard cap and at 1.5 x forecast; writes an exit
   marker. Modes: `timing` (A4 item 8: the first 20 work units in cross-rule hash order at D = 32, both arms and
   banks, outcomes withheld from stdout and logs, a timing receipt) and `run` (D and quotas from the logged D rule).
   `choose_D(receipt, remaining_cap, workers)` implements plan 6.6 and A4 item 8, including the proportional quota
   shrink through `round32_p2_alloc.shrink`.

## Acceptance properties (a tests-only child turns each into tests, red first)

- **Q1 the arms differ only by the rule's action.** With the candidate replaced by the recorded first decision, the
  two arms give identical traces and results for every draw. Same bank and draw give identical results; the deck
  permutation and per-round targets are shared by both arms; different draws differ.
- **Q2 public-only worker.** Changing deal, copy, firing key or any hidden-part leaf with the dispatched input held
  fixed leaves worker inputs and outputs identical apart from the routing token; a worker that tries to open a
  capture, fixture or archive path fails; the descriptor allowlist is exact at every level.
- **Q3 P32 choice invariance (A4 item 6).** With the public view fixed, changing the live arm's unseen order, RNG or
  hidden identities leaves every P32 decision unchanged; the preview counter counts plays and discards per arm.
- **Q4 S32 and the exit sequence.** S32 buys only the first affordable joker into a free slot (displayed order, cost
  <= cash) and nothing else; AO v1 then NextRound; no RR78 in later shops; RR78 at most once per arm in the qualifying
  visit; kind (b) resumes at its reroll count; kind (c) runs no S32 and no RR78; K12's treatment enters the exit
  sequence with no S32; an explicit exit proposal never runs S32 first.
- **Q5 the eight rules.** For each roster rule, on Round 24 or synthetic states, the treatment executes exactly the
  section 4.3 action and pick/use sequence with the frozen choices (T\*, U_T with A1, L_T, L_S, L_V, the $25 reserve),
  then attempts the recorded first decision (A4 item 1 on refusal), and opened packs follow 6.2's pack rules.
- **Q6 targets and horizon.** One result per requested target; `round_eval` (including a Mr. Bones save) is a clear;
  earlier game over is a failed reach-and-clear; a target outside the horizon or an unidentifiable relabel is
  unsupported.
- **Q7 unsupported conditions** carry their frozen reasons and never produce a score: Fortune Teller or Satellite
  acquired in either arm, an R trial on a Fortune Teller board, The Fool, active Ox without an exact value, a refused
  required control action, an unreconstructable preview or action.
- **Q8 dispatcher.** `scorable` gates every anchor; the M2 ruling holds at the join; resume skips finished units and
  reruns unfinished ones; the cap stops dispatch and kills in-flight work, leaving those units missing; timing mode
  prints and logs no outcome; `choose_D` follows plan 6.6 and A4 item 8 on synthetic receipts (each D boundary, the
  shrink path, the shortfall path).
- **Q9 isolation.** `isolation_state` (process RNGs, source artifact bytes) is unchanged around every continuation.

## Firewall and limits

Develop and test only on Round 24 development states and synthetic states. Do not run an arm on any Phase 1 state:
the first Phase 1 continuation is the timing batch, launched by the coordinator after review and the stage 1 gate.
Linux only, at most 4 cores. No Phase 2 score or rule effect. Do not edit stage 1, allocator or Phase 1 files.
