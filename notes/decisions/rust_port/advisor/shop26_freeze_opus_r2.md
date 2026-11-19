DISAGREE

Opus 5.5 seat, shop26 freeze council round 2, 19 Nov 2026. Read-only review of plan v4.1
(`notes/decisions/rust_port/shop26_plan.md`), the Stage B pre-registration draft r2
(`notes/decisions/rust_port/shop26/stageB_prereg.md`, cited `B:<line>`) and the build code, all at commit f5cc27400.
I read both round-1 reviews and not Sol's round-2 file. The build thread's uncommitted edits to
`copier_trade_rule.py`, `rust_scripted_shop.py` and `shop26_stage_b.py`, made during this review, are out of scope.
Diagnostics: one-core Python reads of `protected_keys()`, `config_v2()` and jackdaw-data `generated.rs`. No games, no
tests run. Advisor tool (Fable) consulted once before finalising. It moved S1 to a must-fix and asked me to check the
engine line citations, which I did.

## Short answer

Every round-1 must-fix from both seats is closed in substance in the text: plan v4.1 and prereg r2. On the one split
I **agree with the 54 copyable keys**. The engine copies no effect of any of the 22 non-compatible keys in the
protected classes, in any context (evidence below).

One must-fix is new. B:247-248 promises a control comparison of every gameplay row and the final state. The committed
code records neither the final state nor a full-game action chain in the scan rows it compares against, and the scan
is step 1. If the scan launches at this commit, the promise cannot be kept without rerunning games. Fix it in the
code or narrow the text before the scan. Six should-fixes follow. None changes a frozen rule.

## Question 1: round-1 items

| Item | Status | Where, and what I checked in the code |
|---|---|---|
| Opus FM1 protected list | CLOSED | B:89-96; `protected_keys()` returns the 54 class-R/E/U/G keys in `COMPAT` (R 6, E 10, U 15, G 23, which I recounted); `idle_count` treats non-compatible targets as idle; tests pin the list and its compact digest. The ruling is below |
| Opus FM2 terminal `protect_live` | CLOSED | B:98-99. `decide_v2` returns the exact live order before any candidate is built or scored, with `protect_live=1` and `chosen=live`. `test_protect_live_is_terminal` passes a scorer that raises if called |
| Opus FM3 deal scope | CLOSED | B:250-259: the extension is decided from the initial block's counts, either family, 150 on 922000-926999 and 40 per lineage on 922000-925499; O2, the idle counts and every later contrast use every deal played by then. Plan 3.4 reads the same way |
| Opus FM4 K partial scoring, direct asserts | CLOSED | B:152-162. `choose` skips and counts unscorable trades (`k_scorer_fail`) and returns `no_trade_unsupported` when none remain. `_post` pre-flights the direct buy on a clone. `execute` asserts dollars and `board_list` (key, sort id, ability, in order) equal to the clone's on both paths. Partial and total failure are tested |
| Opus SF1 power method | CLOSED | Plan 6 (v4.1): formula, training-copy sd range, deal variability and overlap counting are frozen before any C1 readout |
| Opus SF2 probe wording | CLOSED | Plan 3.6, with Sol S6's parent-selected-subset sentence |
| Opus SF3 no tranche mean | CLOSED | Plan 3.4; B:260-264 |
| Opus SF4 G rationale | CLOSED | B:91-93 |
| Opus SF5 label and resolver tests | CLOSED | `test_resolver_follows_engine_rule` (chain, loop, idle); real K games on 972018 and 972025 check label legality, pair validity and the exact rebuild of obs, mask and table |
| Opus SF6 checks | CLOSED | `shop26_check.py same-trade`, `rank-order`, blind reconciliation in `validity`; B:386 adds the missing section-13 rows |
| Opus SF7, SF8, SF10 | CLOSED | B:320-323 (taskset, logged deviation); recorder logs `round` and `blinds_done`, mismatches printed as INFO; ablation by `debuff` in place, labelled approximate |
| Opus SF9 face-down | CLOSED in effect | B:76-77. Raises in Antes 3-8; keeps live, logged `hidden`, in Antes 1-2. The guard runs late in the code (S2) |
| Sol P1 one K schedule | CLOSED | Plan 3.4 and B:260-265: both baselines and the O2 gate first, then only the selected family's Kk and Kf; both families built and tested |
| Sol P2 one count rule | CLOSED | Plan 4: separate O and OT counts, one block 973000-973999 if either count is below 30, (kept) within each arm, HOLD route, readouts 5-6 |
| Sol B1 expected identities | CLOSED; one code gap (S5) | B:281-294. `shop26_expected_identity.py` checks the model and wheel sha256s; `--expect` refuses a mismatch before any game; the manifest pins the deal list, identities and git head; stray cached games are refused. Out-of-stage deals are not refused (S5) |
| Sol B2 fallback, guards, grouping | CLOSED (the 76 keys are ruled on below) | Joint assignments are grouped by the target sort-id tuple in live copier order, with none (-1) first, in lexicographic order. Within a group AO's keys S, P, M, R are taken relative to live. Stone guard: baseline only. Non-finite or raising scores: protected baseline, logged |
| Sol B3 materialised trades, executor | CLOSED in text; code gap (S3) | Both paths run on a clone, the offer is re-found by sort id, and the post-conditions hold (held, sold gone, cash, phase `shop`). `family_order` ranks on each post-trade clone with one pre-trade `Estimator.from_state`. Sort ids and legality are rechecked before each live step. `HalfSwap`. The cap and step count are asserted +n and agent steps are unchanged. Kk masks only the model's mask, with a one-decision lift. Missing: zero reward and live phase per K step; the bare `except` in `paths` (S3) |
| Sol B4 samples, controls, estimators | CLOSED in text; code gaps (M1, S4) | B:240-279 pins the sample, extension, CR1 and tranche. The control code compares less than B:247-248 (M1). No readout or deal-list code yet (S4) |
| Sol B5 replay inputs, prefix | CLOSED | Every recorded exit saves the snapshot with the table RNG state after enumeration, ObsCompat, cap, step count and agent steps. `prefix_chain` covers every agent action and the state hash after it. `shop26_check prefix` checks eight fields at the first eligible exit, an eligible no-trade included; a one-sided exit fails. `Rebuilt` reproduces the saved state (test) |
| Sol should-fixes (facts, fixtures, budget, map) | CLOSED | B:17-45, 318-364, 372-386 |

## Question 2: the protected list. Ruling: AGREE with the 54. Do not require the 76

The engine never reads `blueprint_compat` (`joker/mod.rs:299-322`): a copier calls `calculate_joker(target)`. That
wrapper (`mod.rs:252-262`) adds only a debuff check and the jump to `calculate_joker_card`. So the question is whether
some engine path copies an effect anyway. I traced each of the 22 non-compatible keys in classes R, E and U. G has
none.

- **13 are `PASSIVE`** (`mod.rs:183-223`): Drunkard, Merry Andy, Troubadour, Credit Card, Chaos, Oops, To the Moon,
  Astronomer, Golden Joker, Cloud 9, Satellite, Delayed Gratification and Ringmaster. A copy of a passive joker
  reaches only `joker_main_shared` (`mod.rs:328-331`, defined at `:347-385`). That function returns an effect only for
  Loyalty Card or for an ability with `x_mult > 1`, `t_mult > 0` or `t_chips > 0`. None of the 13 has any of these in
  its `generated.rs` config (I listed all 22 configs), and none of them is given these fields at run time.
- **9 have their own branch, and each refuses a copy:**
  - Egg, Gift Card, Rocket and Mr. Bones (`batch_d.rs:718, 733, 750, 778`) act only at round end. The dispatch returns
    `None` for an end-of-round context with `ctx.blueprint > 0` (`mod.rs:325-327`).
  - Trading Card, Sixth Sense and Midas Mask return `None` when `ctx.blueprint > 0` (`batch_d.rs:609-611`,
    `batch_d.rs:389-390`, `batch_b.rs:527-528`).
  - Chicot acts only when `ctx.blueprint == 0` (`batch_d.rs:269-271`).
  - Invisible Joker (`batch_e.rs:127-129`): its sale branch needs `ctx.blueprint == 0`, and its end-of-round branch
    is refused as above.

So a copier on any of the 22 is idle in the engine in every context, not only in first-hand scoring. Under the 76,
AO2 would pin a copier that contributes nothing. That works against plan 3.5's idle-count gate. It is also outside
plan 3.2's governing clause: protection covers "a target whose effect the first-hand scorer cannot value", and these
targets have no copied effect to value. Sol's principle, "engine scores come from the engine", supports the 54: the
engine gives these copies zero. The text change I suggest is S6.

## MUST-FIX

**M1. The control comparison must be possible from the scan (before step 1 launches).** B:247-248 says each control
game "must equal its AO26 game in every gameplay row, event and final state". The code cannot do that:
- `shop26_check.control` compares only `(blinds, steps, won)` and the event stream;
- events are logged only in shop phases (`rust_scripted_shop.py`, `SHOP_PHASES`);
- the s26 row carries no final state hash and no game-end action chain (`prefix_chain` is written only at recorded
  exits).

The control compares against the AO26 scan rows, which step 1 writes, so the scan must carry the field. Choose one
option:

- **(a) Code (recommended).** Before the scan, add `s26_final_chain` (the `prefix_chain` after the last agent step)
  and `s26_final_hash` (`game.state_hash()` at game end) to every s26 row. Make `control` compare them and every row
  field except arm labels, timings and the s26/ao2/k diagnostics, and fail when the AO cell is missing. Keep B:247-248
  as written.
- **(b) Text.** Replace B:247-248's sentence with:
  > Each control game must equal its AO26 game in blinds, total steps, the win flag and every shop-phase event,
  > rule labels included (`shop26_check.py control`).

## SHOULD-FIX (before the step named)

- **S2. Face-down guard first in `decide_v2` (before the smoke).** B:76 says "before any resolver or score". Today
  `noop_reason`, the copier test and, in Antes 3-8, `target(board)` run first and read the hidden key. The action is
  the same either way: a raise in Antes 3-8, no move in Antes 1-2. Only the `hidden` log row changes. Move the
  `facing == "back"` test to just after the board is read.
- **S3. Executor checks on the live game (before the smoke).** Two gaps:
  - B:166-171 does not assert that every K step returns zero reward and leaves the live phase at `shop` (Sol B3).
  - The bare `except Exception` in `paths` turns any pre-flight fault into a logged reason instead of stopping the
    game.

  The build thread's uncommitted diff addresses both. Commit it and add to B:166-171:
  > Each K step returns reward 0 and leaves the phase `shop`. A pre-flight drops a path only on an engine-illegal step
  > or a failed post-condition; any other fault stops the game.
- **S4. Commit the readout code before it is needed.** No code yet produces the union and control deal lists, the
  extension counts, O2, the CR1 interval, the tranche power or coverage. The formulas are pinned in B:240-279. Commit
  the deal-list generator before step 2. Commit the count and contrast script, with a synthetic-data test (a known
  CR1 SE and a G < 2 case), before step 4. That way only frozen code reads the outcomes.
- **S5. One digest per list, and the deal ranges (before `expected_identity.json`).**
  - `config_v2()["protected_sha256"]` hashes `json.dumps` with default separators (`e4fe5be2...`). B:90 and the test
    pin the compact digest (`6171e1b4...`) of the same 54 keys. Pass `separators=(",", ":")` in `config_v2`.
  - Sol B1 asked the runner to reject out-of-stage deals. It refuses only the reserved block. Refuse any `--deal-list`
    deal outside 922000-929999 and 972000-972029.
- **S6. Record the engine evidence in B:89-96.** Replace "(Sol: all 76 keys; Opus: the 54) ... the council rules on
  it in round 2" with:
  > The council ruled for the 54 in round 2. The engine copies no effect of any of the 22 non-compatible R/E/U keys:
  > 13 are `PASSIVE` (`mod.rs:183-223`), and no config gives them `x_mult`, `t_mult` or `t_chips`. The other 9 refuse
  > a copy through `ctx.blueprint` or the end-of-round guard (`mod.rs:325-327`).
- **S7 (wording).** In B:263, replace "for the effect seen 80% of the time" with "for the smallest effect detected
  with 80% power".

With M1 settled by either option, I have no open objection.

## What I did not verify

- I did not run the tests, the smoke or any game. The 31-test pass and the 18-game scan-equals-AO check are the build
  thread's reports.
- The build thread's uncommitted working-tree edits (seen only through `git diff --stat` and its first hunks).
- That the live post-trade snapshot and the clone's `game_to_dict` agree on every field `decide_v2` reads. The
  `rank-order` check should catch a difference at run time.
- Engine paths outside `joker/` that read a held non-compatible joker, such as hand-evaluation flags or shop prices.
  Those are the held joker's own passive effects, not copies, so they do not bear on protection.
- Side-file and AO2 cost at production scale; the smoke measures them.
