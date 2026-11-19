# shop26 Stage B pre-registration (draft for the freeze council)

Build-and-run thread, 19 Nov 2026. Status: DRAFT, not frozen. This file pins how Stage B of
`notes/decisions/rust_port/shop26_plan.md` (plan v4, approved by the owner at 17:30 SGT on 19 Nov 2026, commit
ff4bfe078) is built, run and read. Plan sections 3, 7, 8, 9 and 11 stay in force as written. This file adds the
details the plan leaves to the build freeze (plan section 9, "For the build freeze") and says how each one is pinned.
Where this file and the plan differ, the plan wins unless a dated amendment row in
`notes/decisions/jackdaw_rust_upgrade_campaign.tsv` says otherwise.

Stage B trains nothing. It plays the three fixed shop13c finals with test-time rules and measures what a kept copy
joker adds. No reward term exists anywhere in Stage B.

## 1. Facts gathered for the freeze (records only, no games)

Scripts and outputs are in `shop26/facts/protected/`.

- **Protected targets** (`count_protected.py`, `.out`). These are the copier targets AO2 must keep, using the engine's
  copy rule on the logged AO boards:

  | Records | Copier firings | Boards holding a protected-class joker | AO moves a copier off a protected live target |
  |---|---|---|---|
  | shop13c finals, AO, 970000-970999 | 597 in 84 games | 274 (46%) | 16 (G 8, E 4, R 2, U 2) |
  | nine shop19 F copies, AO, 950000-950999 | 1,805 in 285 games | 743 (41%) | 22 (G 13, E 4, R 4, U 1) |

  The most common protected live target is Green Joker (76 and 162 copier firings), then Card Sharp.
- **Money-only copier boards.** In both sets, no copier board has a money joker (class E) as its only copyable target
  outside classes E, R and U. The owner's Mail-In Rebate case did not occur in these records.
- **The seed fields** (`seed_fields.py`, `.out`). At all 5,811 saved Round 24 shop exits, snapshot `game.round`
  equals the BlindRecorder's completed-blind count, and `run.seed` equals the deal number as a decimal string.
- **Round-scoped scoring inputs** (engine source, jackdaw-core at a9604a6). Card Sharp reads
  `hands[type].played_this_round` (`joker/batch_b.rs:148`). Acrobat and Dusk read `current_round.hands_left`. Mystic
  Summit reads `current_round.discards_left`. Loyalty Card reads the run-level `game.hands_played` and its own
  ability (`joker/mod.rs:390-396`). `rust_score.ShopBoard` already resets `current_round` to a round start
  (`rust_score.py:1000-1002`). It passes the hand table through unchanged, so `played_this_round` keeps the last
  blind's counts in a shop snapshot.
- **The engine copy rule** (`jackdaw-core/src/joker/mod.rs:299-322`). Blueprint copies the joker to its right, and
  Brainstorm copies the leftmost joker. A copier never copies itself. The engine follows a chain through copiers and
  stops when the depth passes the number of jokers plus one. The engine does not read `blueprint_compat`. A copied
  joker's growth branches run only when `ctx.blueprint == 0` (for example `batch_b.rs:342, 443, 460`), so a copier
  copies a growth joker's main effect and never its growth.
- **Stage B needs no `balatro_native`.** `rust_shop_panel` and `rust_scripted_shop` import on Linux without it
  (checked at one core). Games run on the venv's `jackdaw` Rust engine, as shop25's do.

## 2. The estimator entry point (plan 3.1)

- `replacement_rule.Estimator` keeps its constructor and `scores(base)` unchanged, so rule R's results stay the same.
- A new constructor `Estimator.from_state(d, samples=32)` seeds from the game state alone:
  `key = sha256(f"shop26|{d['run']['seed']}|{int(d['game']['round'])}".encode("utf-8")).digest()`, and
  `seed = int.from_bytes(key[:8], "big")`. The draws come from `np.random.default_rng(seed)`, one
  `permutation(len(pool))[:max_size]` per sample, as R draws them. The board RNG of sample k is
  `NOPEEK{(seed mod 10^6) x 1000 + k}`.
- The pool is R's `pool_of(d)`: deck, hand and discard, debuff off, face up, scrubbed, sorted by
  `public_view.public_key`, with the pool's own sort ids reassigned in that order. The draws index this sorted pool,
  so they depend on the public seed and the public deck contents, never on the hidden deck order or the live RNG.
- `scores_in_order(base, jokers)` scores `base` with the joker dicts in the given order, on the same draws and board
  seeds. It does not call `ao_order`. `scores(base)` keeps calling `ao_order`, as before.
- **Neutral first-hand snapshot.** Before AO2 or K scores a base, a copy of it gets `played_this_round = 0` for every
  hand type. `ShopBoard` then sets `current_round` to a round start as it does today. Nothing else changes: hand
  levels, run-level `hands_played`, dollars and joker abilities stay as in the shop.
- One `Estimator` exists per firing. Scores are reused only inside that firing. Nothing is cached across firings.

## 3. AO2: `joker_order_rule` VERSION 2 (plan 3.2)

AO2 lives beside AO in `scripts/joker_order_rule.py`. `VERSION = 1` and AO's code path stay unchanged. AO2 has its own
`config_v2()` and digest, which go into the panel identity.

**Scope.** AO2 runs at the agent's greedy shop NextRound in Antes 1-8. On a board without Blueprint or Brainstorm, or
on a board AO excludes (`noop_reason`: fewer than 2 jokers, more than 6, pinned, Ceremonial Dagger, Baseball Card),
AO2 makes exactly AO's decision. That decision is no move in Antes 1-2 and AO's target in Antes 3-8.

**Baseline.** The baseline is the order the evaluation AO arm would play at this exit. That is AO's target in Antes
3-8 and the live order in Antes 1-2. A no-op board keeps its live order.

**Resolver.** `resolve(order)` returns each copier's target sort id under the engine rule of section 1. A chain is
followed, and no target, itself and a loop all give "none". One function serves AO2's candidates, the protection test
and the idle counts. A copier is **idle** when its resolved target is none or a joker whose `blueprint_compat` is
false in jackdaw-data `generated.rs`. The compatible set is read once from that file and pinned by its sha256 in
`config_v2()`.

**Protection,** applied before any scoring. The protected keys are every key of rule R's classes R, E, U and G
(`replacement_rule.CLASSES`, 76 keys: round-position, money, utility and growth, as plan 3.2 names them). The list is
frozen by its sha256 in `config_v2()`. A copier whose resolved target in the live order or in the baseline order is a
protected key must keep that target. A candidate that changes it is not eligible. If AO's baseline itself moves a
copier off a protected live target, the baseline is replaced by the live order on that board (logged as
`protect_live`).

The growth class G is protected although section 1 shows that a copier copies only a growth joker's main effect,
which the scorer values. Plan 3.2's wording names growth jokers, and AO moves a copier off a growth target at only
8 of 597 and 13 of 1,805 copier firings. A narrower list would be an amendment.

**Candidates,** in this fixed order:
1. the baseline;
2. the live order, if it differs from the baseline;
3. for each joint assignment of resolved targets reachable by some ordering of the board (all orderings are
   enumerated for up to 6 jokers), AO's best ordering under that assignment, chosen by AO's keys S, P, M and R among
   the orderings that produce it. Assignments are listed in lexicographic order of the tuple of target sort ids, with
   the copiers taken in board order and "none" sorted first. A candidate already in the list is not added again.

Candidates that break the protection rule are removed before scoring.

**Decision.** All remaining candidates are scored with `scores_in_order` on the neutral snapshot with shared draws.
The best candidate is the one with the highest mean over the 32 samples. Ties go to the earlier candidate in the list
above, so the baseline wins any tie. AO2 leaves the baseline only if the best candidate's paired differences against
the baseline satisfy `mean(d) - 2.33 x sd(d, ddof 1) / sqrt(32) > 0`. This margin is a search threshold, not a
calibrated interval. AO2 then plays the chosen order with AO's executor (SwapJokersLeft by sort id, scripted, the cap
raised by one per swap).

**Unsupported scorer state.** If the base fails R's invariants, the pool has no non-Stone card, or any candidate's
score raises or is not finite, AO2 plays the protected baseline: the baseline, or the live order under
`protect_live`. The firing is logged with the reason (`unsupported_<reason>`).

**Logs,** one `ao2_log` row per AO2 firing on a copier board: deal, lineage, step, visit, ante, round, the copier and
target sort ids and keys in the live, baseline and chosen orders, the compatible targets on the board, the number of
candidates before and after protection, the baseline and best mean scores, the margin's lower bound, `chosen`
(`baseline`, `live` or `candidate_<k>`), `protect_live`, the unsupported reason, and seconds.

**Score attribution** (logging only). For each copier in the chosen order, the row records
`contrib = mean(score(order)) - mean(score(order with that copier removed))` on the same draws. A positive `contrib`
means the copier's target added to the sampled first-hand score.

**Idle counts** (gate input of plan 3.5). The scan records AO2's decision in shadow at every copier-board firing of
the AO arm (Antes 1-8). It does not act on the game, and isolation is asserted around it. On these pre-exit AO boards
the idle count is computed for AO's order and for AO2's order with the same resolver and the same denominator. The
denominator is copier firings, each copier counted.

## 4. Rule K (plan 3.3)

K is new code. It cannot reuse `replacement_rule.ineligible` or `evaluate`, because those apply R's $25 reserve, the
credit-inclusive `spendable_dollars` and R's buy-class filter, and stop at `free_slot`, which is K's direct-buy case.

**When.** At the agent's greedy shop NextRound in Antes 1-8, before the reorder and NextRound. K fires once per game,
at the first exit where some offer is eligible. After that firing K is spent, whether or not it traded.

**Exit gates.** These are R's two gates as R reads them. If a face-down joker is held (`public_view.gate_j`), the exit
is not eligible (reason `hidden`). If a Stone card is owned and a `public_view.STONE_SUPPRESS` joker is held, the exit
is not eligible (reason `stone`).

**Offers.** Blueprint and Brainstorm in `shop_jokers`, a naturally offered duplicate included. K never sells a copier.
Cash is `game.dollars` only; Credit Card's debt never counts.

**Paths, one function `k_paths(d, base_mask, table)`** used by the shadow recorder and the live rule:
1. **Direct buy.** The offer's BuyCard row is in the base mask and `cost == 0` or `dollars >= cost`. A Negative copier
   takes this path when its row is legal.
2. **Sale-funded buy,** only when the direct buy fails. For each held joker i whose SellJoker row is in the base mask,
   whose key is in rule R's classes S or D, and that is not Eternal, not Negative and not a copier: if
   `dollars + sell_value(i) >= cost`, run the trade on a throwaway game from the snapshot (`game_from_dict`,
   SellCard(i), the offer found again by sort id, BuyCard). The path is feasible when both steps are accepted, the
   offer is held, i is not, dollars equal `dollars + sell_value(i) - cost`, and the phase is still `shop`.

An offer with neither path is ineligible, and the reason is logged (`no_cash`, `no_sale_candidate`,
`preflight_<reason>`).

**Choice.** With one feasible trade, K executes it without scoring. With more than one, K scores each post-trade
board with `scores_in_order` in the selected reorder's order for that board, using `Estimator.from_state` on the
pre-trade snapshot. The selected reorder is AO2 for the AO2 family and AO for the AO family; in Antes 1-2 AO's order
is the live order. The highest mean wins. Ties go to the direct buy, then to the lower held index of the sale, then
to the lower shop slot. If every scoring fails, K logs `no_trade_unsupported`, does not trade, and is spent.

**Execution.** Under `RunWrapper.scripted`, with the inner step cap raised by one per step and kept for the game (as
R does): SellJoker(i) when there is a sale, then the table and mask read again and the offer found by sort id, then
BuyCard. Asserted after the trade: the copier is held, the sold joker is gone, dollars equal the preflight's, the
joker list equals the preflight's, the base step count rose by the number of K steps, agent steps are unchanged, and
no step ended the episode. A buy refused after the sale raises (`HalfSwap`) and makes the run invalid. The log row
records the sold key and its class.

**`Kk`.** From the trade to the end of the game, the agent's mask removes every SellJoker row whose target is the
bought copier's sort id, in every phase where that row is legal. If removing it would leave no legal action, the row
stays for that step and the lift is counted. A removal by the engine (a joker destroyed) is logged with its phase.
`Kf` adds no mask.

**Arms.** `AO2` (AO replaced by AO2). `KkAO2` and `KfAO2` (K, then AO2). `KkAO` and `KfAO` (K, then AO), run only if
plan 3.5 keeps AO. No arm uses LH. Every arm writes the shadow rows.

## 5. The shadow recorder and the saved states

The recorder runs at every greedy shop NextRound in Antes 1-8, outside AO's Antes 3-8 gate, before any rule. It reads
the snapshot and never steps the live game. Isolation is asserted around it.
- One row per exit with a copier on offer: deal, lineage, arm, step, visit, ante, round, dollars, free slots, the
  offer keys, sort ids, costs and slots, the output of `k_paths` per offer (path, sale candidates, reason), and
  `k_eligible`.
- At each such exit and at each exit where a copier is held, the row also records the prefix-identity fields: agent
  step index, sha256 of the observation, of the agent mask and of the action table, the game's state hash, and the
  table RNG state. The pre-exit snapshot is saved (gzip JSON, one file per game). The AO2 idle counts and any later
  AO2 bug fix can then be computed offline, without a new scan.
- One flag per game, `copier_held_any`: a copier was on the board at some shop exit of Antes 1-8 (the board at the
  agent's NextRound, before any rule).

A K game must equal its baseline game through the pre-trade state. That means the same agent step index,
observation, mask, table, state hash and table RNG at the baseline's first eligible exit. `shop26_check.py` checks
this for every K game.

## 6. Labels (plan 3.6)

The label recorder runs in arm `Kk(reorder)` only. At a direct buy it saves one state. At a sale-funded buy it saves
two: before the sale (label: K's SellJoker row) and after it (label: the BuyCard row). Each state holds the policy
observation, the full agent mask, the action table, the label's row index, the sort ids of the sold joker and the
copier, the deal, the lineage and the pre-trade snapshot. A label is saved only if its row is legal in the full agent
mask and its sort ids match the board. Each lineage's bank is written in a fixed order and pinned by its sha256.

Fitting deals are 922000-925499, plus 927000-929999 if the extension is taken. Probe deals are 925500-926999 and
never feed fitting, tuning, starts, or the choice of labels, models or arms. For each probe state the recorder also
saves the alternate legal SellJoker rows. The all-sale P(acquire) is computed in Stage C by the rebuild route of
`shop26/facts/buy_probability/buy_probability.py` from the saved pre-sale snapshot.

Coverage per lineage, required before C1, is plan 3.6 as written. The floors are at least 40 executed Blueprint
trades in the fitting bank, at least 20 of them full-board sale-and-buy pairs, and at least 10 evaluable full-board
Blueprint probe paths. Coverage is also reported by decision type (direct buy, sale, buy after a sale), copier, board
type and target.

## 7. Design, order of work and readouts (plan 3.4, 3.5)

1. **Scan.** Arm AO with the recorder, deals 922000-926999, shop13c_s1, s2 and s3 (15,000 games), greedy, `--fresh`.
2. **Union.** For each lineage, the union is the deals whose AO game has `copier_held_any` or a `k_eligible` exit.
3. **AO2 baseline.** AO2 plays the union. It also plays 300 control deals outside the union: per lineage, the 100
   deals with the smallest `sha256(f"shop26-control|{lineage}|{deal}")`. Each control game must equal its AO game
   (same events, row and final state hash). One mismatch makes Stage B invalid until it is explained.
4. **Extension decision,** from counts alone and before any contrast is opened. The extension block 927000-929999 is
   scanned and replayed in the same way if either family has fewer than 150 Blueprint-only eligible games over the
   three lineages, or any lineage has fewer than 40 Blueprint-only eligible games in 922000-925499 (plus the
   extension).
5. **O2 and the reorder choice.** O2 = AO2 - AO on games where the AO game had `copier_held_any`. AO2 is selected if
   there are at least 150 such games, O2's point estimate is at or above 0, its lower 95% end is above -0.5 blinds,
   and AO2's idle count on the common boards is below AO's. Otherwise AO is kept.
6. **Sizing tranche.** The K arms of the selected family play its eligible games of 922000-922999 first. The tranche
   logs counts and the sd of the paired differences, and from them the smallest V the full block can see at 80%
   power. No decision is taken from the tranche.
7. **K arms.** Then the rest of the eligible games. If AO is selected, `KkAO` and `KfAO` play AO's eligible games, with
   their own tranche first.
8. **Readouts and the gate to C1,** plan 3.5 as written.

**Strata.** A game's stratum is fixed by the eligible offers at its first eligible exit in the baseline: Blueprint
only, Brainstorm only, or both. The game stays in its stratum whatever K does.

**Contrasts.** The unit is the eligible game, paired by lineage and deal. A contrast is the mean of paired
differences in blinds beaten. The 95% interval clusters by deal:
`SE^2 = G / (G - 1) x sum_g (sum_{i in g} (d_i - mean d))^2 / N^2`, with G deals and N games, and the interval is
`mean +/- t(G - 1) x SE`. The all-scan effect counts proven-unchanged games as zero.

## 8. The explicit-deal runner

`rust_shop_panel.py` gets `--deal-list FILE`: one deal per line, played in file order with the usual per-game resume.
The run's `manifest.json` records the model sha256s, every arm's config digest (AO, AO2, K, the recorder), the deal
list's sha256, the git commit and the engine provenance. On restart into the same `--out`, the manifest must match
exactly or the run refuses to start.

## 9. Validity (plan 7) and `shop26_check.py`

`shop26_check.py` follows `shop19_check.py` and `shop25_check.py`. It fails the stage on any of these:
- a start model's sha256 or the engine provenance differs from the pins;
- a cell is missing a deal or holds one twice;
- a masked action was taken, or a game hit a dead end or a truncation;
- `engine_steps` differs from `agent_steps` plus rule steps;
- dollars after a K trade differ from the computed amount;
- an isolation assert fired;
- a K game breaks prefix identity, or a control game differs from AO;
- a game has more than 24 blinds, or a win does not have 24.

It binds every readout to the validated cells, the replay lists, the label bank hashes and the identities.

## 10. Tests (plan 9; the minimum, once at the final code)

Fixtures use deals 972010-972029. The tests are:
- R's recorded firings give the same decisions and scores through the unchanged `Estimator`;
- `from_state` gives the same draws on two runs and differs from the deal-and-visit seed;
- AO2 equals AO on boards without a copier;
- the owner's boards:
  - Blueprint with Cavendish x3 ends left of Cavendish at the right end;
  - with Ramen x1.3, Blueprint copies the +Mult joker;
  - a Baron board;
  - with Blueprint, Acrobat and Joker, Blueprint stays on Acrobat;
  - a Blueprint already copying Mail-In Rebate keeps the live order;
  - an Ante 1 copier board is compared with the live order;
- K's paths on fixtures:
  - a free slot;
  - a full board;
  - a Negative copier;
  - no sale candidate;
  - a board with Acrobat and a plain Joker sells the Joker;
  - Credit Card debt does not count as cash;
- `Kk`'s mask and its lift;
- the scan equals plain AO on 3 deals;
- prefix identity;
- the control-game identity.

One smoke runs on 972000-972009 with the scan, AO2 and both K arms on one lineage, plus one known scorer-firing
fixture. It reports worker-seconds per estimator call. `minimum_tests.md` item 1 says "on the Mac". The Mac belongs
to shop25 now, so the tests run once on Linux at one or two cores. That deviation gets its own log row.

## 11. Cost, disk and machines

On Linux an AO game costs about 15 worker-seconds (`handoff.md`, shop22 section). The scan is 15,000 x 15 / 8, about
7.8 hours at W=8. The replays are about 1,500 AO2 games, 300 controls and two K arms on a few hundred to a thousand
eligible games, about 2-3 hours. The extension adds about 60%. On the Mac (W=12) the plan's figures apply: about
1.7 hours and 1-2 hours. The smoke re-measures the cost of every line with K or AO2, and the run thread sets its
budgets from that.

Disk: about 2.5 GB of per-game files for the scan until `finalize_panel.py`, under 0.5 GB of saved snapshots, under
1 GB for the replays. Job copies `jobs/shop26/{build,run}`.

Machines: shop25 has priority. Stage B games start on Linux only when no shop25 unit needs the cores, and on the Mac
only under the MacBook power rule and when shop25's Mac queue is idle. Splitting a stage across machines needs the
identity check of shop22 plan section 6 first, logged as an amendment.

## 12. Deals (plan 11)

Stage B: 922000-926999 (labels 922000-925499, probes 925500-926999), extension 927000-929999. Smoke 972000-972009,
tests 972010-972029. These are reserved from the freeze and recorded in `handoff.md`'s deal list when spent.

## 13. Build-freeze items: where each is pinned

| Item (plan 9; Sol r3 and Fable r3 should-fixes) | Where |
|---|---|
| Engine compatibility source | section 1 (engine copy rule) and section 3 (resolver, `blueprint_compat` from `generated.rs`, sha256) |
| Public-pool canonical order | section 2 |
| Seed serialisation | section 2 |
| Candidate tie-break | section 3 |
| Attribution of score contributions | section 3 |
| Support and refusal rates beside idle and target counts | section 3 logs; reported by plan 3.5 |
| Legal and counter checks on the sale and buy path | section 4 |
| Alternate-sale replay | section 6 |
| Teacher batch composition, coverage floors by decision type | coverage by decision type: section 6; batches: Stage C freeze |
| Rollout and sidecar health windows; teacher KL on rollout states | Stage C freeze |
| Probe checkpoint bound to the completed update count (Fable S9) | Stage C freeze |
| Acquisitions and sales recorded for P by shared instrumentation | Stage C freeze |
| Numeric initial deal seeds logged | Stage C freeze (training); Stage B logs the deal per game |
| Estimator draws keyed by the public seed, independent of hidden order | section 2 |
| C1 PPO and deal-stream seeds prelisted and unused by shop19 (Fable S11) | Stage C freeze |
| Lane script `stop_sK` pass files changed for all three arms (Fable S11) | Stage C freeze |
| Fable S1: hidden and Stone gates; cash only | section 4 |
| Fable S7: AO2 in Antes 1-2; `copier_held_any` over Antes 1-8 | sections 3, 5 |
| Fable S10: the tranche uses the selected family | section 7 step 6 |
| Fable S13: idle counts on a common set of boards | section 3 (shadow AO2 on the AO arm's boards) |
| Sol M1: neutral snapshot and protection before scoring | sections 2, 3 |
