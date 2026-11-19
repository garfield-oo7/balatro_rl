# shop26 Stage B pre-registration (draft r2 for the freeze council)

Build-and-run thread, 19 Nov 2026. Status: DRAFT r2, not frozen. This file pins how Stage B of
`notes/decisions/rust_port/shop26_plan.md` is built, run and read. It follows plan v4.1: plan v4 (approved by the owner
at 17:30 SGT on 19 Nov 2026) plus the freeze council's round-1 plan text. Plan sections 3, 7, 8, 9 and 11 stay in
force. This file adds the details the plan leaves to the build freeze. Where it and the plan differ, the plan wins
unless a dated amendment row in `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` says otherwise.

Round 1 of the freeze council (`advisor/shop26_freeze_{sol,opus}_r1.md`) asked for the changes listed in section 14.
Stage B trains nothing. It plays the three fixed shop13c finals with test-time rules. No reward term exists anywhere
in Stage B.

## 1. Facts gathered for the freeze (records only, no games)

Scripts and outputs are in `shop26/facts/protected/`.

- **Protected targets** (`count_protected.py`, `.out`). The engine's copy rule was applied to the logged AO boards:

  | Records | Copier firings | Holding a copyable joker of class R, E, U or G | AO moves a copier off such a live target |
  |---|---|---|---|
  | shop13c finals, AO, 970000-970999 | 597 in 84 games | 274 (46%) | 16, of which 5 off a key that cannot be copied |
  | nine shop19 F copies, AO, 950000-950999 | 1,805 in 285 games | 743 (41%) | 22, of which 5 off a key that cannot be copied |

  Without the copyability filter the holding counts are 338 and 831 (Sol r1). The most common protected live
  target is Green Joker (76 and 162 copier firings), then Card Sharp. The keys that cannot be copied are Egg, Credit
  Card, Sixth Sense, Merry Andy and Golden Joker (Opus r1 recount).
- **Money-only copier boards.** In both sets no copier board has a money joker (class E) as its only copyable target
  outside classes E, R and U. This is a proxy from Ante 3 onwards. The owner's Mail-In Rebate case did not occur.
- **The seed fields** (`seed_fields.py`, `.out`). At all 5,811 saved Round 24 shop exits (R arm, Antes 4-6),
  snapshot `game.round` equals the BlindRecorder's completed-blind count and `run.seed` equals the deal as a decimal
  string. The engine counts `round` at blind selection (`flow.rs:78-103`). The recorder logs both fields at every exit,
  and a mismatch is counted, not fatal: the seed is defined on `game.round` either way.
- **Round-scoped scoring inputs** (jackdaw-core a9604a6). Card Sharp reads `hands[type].played_this_round`
  (`joker/batch_b.rs:145-149`). The engine zeroes it at a round start (`flow.rs:101-102`). Acrobat and Dusk read
  `current_round.hands_left`, Mystic Summit reads `discards_left` (`batch_b.rs:104-107, 172-175`, `batch_c.rs:422-426`).
  Loyalty Card reads the run-level `game.hands_played` and its own ability (`joker/mod.rs:389-405`).
  `rust_score.ShopBoard` resets `current_round` to a round start (`rust_score.py:996-998`) but passes the hand table
  through (`:1019-1022`). The neutral snapshot leaves out pending round bonuses (`flow.rs:92-107`), as rule R does.
- **The engine copy rule** (`joker/mod.rs:293-341`). Blueprint copies the joker to its right, and Brainstorm copies the
  leftmost joker. A copier never copies itself. The engine follows a chain through copiers and stops past a depth of
  the number of jokers plus one. It never reads `blueprint_compat`. A copied joker's own growth branches run only when
  `ctx.blueprint == 0`, and end-of-round effects are not copied (`mod.rs:325-327`).
- **Stage B needs no `balatro_native`.** The panel imports and plays on Linux without it.
- **Scan equals AO** (build check, deals 972012-972029, shop13c_s1, not a result). AO26 and AO gave identical events,
  steps, AO logs and blinds on all 18 games. Under shop25's load an AO game took 36 worker-seconds on Linux.

## 2. The estimator entry point (plan 3.1)

- `replacement_rule.Estimator` keeps its constructor and `scores(base)`, so rule R's results do not change.
- `Estimator.from_state(d, samples=32)` seeds from the game state:
  `key = sha256(f"shop26|{d['run']['seed']}|{int(d['game']['round'])}".encode("utf-8")).digest()` and
  `seed = int.from_bytes(key[:8], "big")`. `run.seed` is the literal seed string, prefixes included in training.
  The draws come from `np.random.default_rng(seed)`: per sample, the first `max_size = min(len(pool), hand_size + 6)`
  of `permutation(len(pool))`, with `hand_size` from the pre-trade snapshot. A board scores the first
  `min(its hand size, max_size)` cards. The board RNG of sample k is `NOPEEK{(seed mod 10^6) x 1000 + k}`. Pad
  template, combos and base invariants are R's (`replacement_rule.py:212-238, 262-314`).
- The pool is R's `pool_of(d)`: deck, hand and discard, debuff off, face up, scrubbed, sorted by
  `public_view.public_key`, with the pool's own sort ids reassigned in that order. The draws therefore depend only on
  the public seed and the public deck contents.
- `scores_in_order(base, jokers)` scores `base` with the given joker order on the same draws and board seeds.
- **Neutral first-hand snapshot** (`replacement_rule.neutral`): a copy of the base with `played_this_round = 0` for
  every hand type. Lifetime hand counts, levels, dollars and joker abilities stay as in the shop.
- One `Estimator` exists per firing. Nothing is cached across firings.
- Test vectors (pinned in `tests/test_shop26.py`): `("972010", round 4) -> 10661780614186550568`,
  `("TRAIN3x1_17", round 12) -> 730871049691296144`.

## 3. AO2: `joker_order_rule` VERSION 2 (plan 3.2)

AO2 lives beside AO in `scripts/joker_order_rule.py`. AO's decision code is unchanged; its swap loop moved into the
shared `play_moves`. AO2 has its own `config_v2()` digest in the panel identity.

**Scope.** AO2 runs at the agent's greedy shop NextRound in Antes 1-8. On a board without Blueprint or Brainstorm, or on
a board AO excludes (`noop_reason`), AO2 makes exactly AO's decision: no move in Antes 1-2, AO's own firing in Antes
3-8.

**Guards, before any resolver or score.** A face-down joker: in Antes 3-8 AO2 fails closed as AO does (the run stops);
in Antes 1-2 it keeps the live order, logged `hidden`. A Stone card owned and a `public_view.STONE_SUPPRESS` joker held:
AO2 plays the protected baseline, logged `stone`.

**Baseline.** The baseline is the order the AO arm would play at this exit: AO's target in Antes 3-8, the live order
in Antes 1-2.

**Resolver.** `resolve(order)` returns each copier's target sort id under the engine rule of section 1 (no target,
self-copy and loop give "none"). One function serves AO2's candidates, protection and the idle counts. A copier is
**idle** when its target is none or a key whose `blueprint_compat` is false. `COMPAT` (121 keys) is vendored from
jackdaw-data `generated.rs` at a9604a6 with sha256 `ae32e473...` of its JSON list, and a test checks it against the
source when the source is present. Compatibility is a metadata readout. Scores always come from the engine.

**Protection.** The protected keys are the keys of rule R's classes R, E, U and G that are in `COMPAT`: 54 keys, the
compact JSON list's sha256 `6171e1b46fa70f30188ef777eb002093dd0996521b9252909813324c176a567f`. Classes R, E and U have
copied effects the neutral first-hand score does not value: round position, money and utility. Class G is protected
because a growth joker's main effect grows during the blind (Green Joker gains Mult per hand, `batch_b.rs:443-450`),
so the first-hand score undervalues the copy. A copier on a key that cannot be copied copies nothing and is idle, so
such a key is not protected. Plan 3.2 protects "a target whose effect the first-hand scorer cannot value", and a
target with no copied effect has nothing to protect. This list is the one place where the seats differed in round 1
(Sol: all 76 keys; Opus: the 54). The build uses the 54, for the reason above, and the council rules on it in round 2.

- If AO's baseline moves a copier off a protected live target (compared by target sort id), AO2 plays the exact live
  order. No candidate is scored. The row is logged `protect_live = 1`, `chosen = live`.
- Otherwise a candidate that changes a protected target's sort id, in the live order or in the baseline, is removed
  before scoring.

**Candidates,** in this fixed order:
1. the baseline;
2. the live order, if it differs;
3. per reachable joint assignment, AO's best ordering under it. Orderings of up to 6 jokers are all enumerated. They
   are grouped by the tuple of target sort ids, with copiers in live order and "none" first. Within a group the
   ordering is chosen by AO's keys S, P, M and R relative to the live board. Groups are listed in lexicographic order.
   A candidate already in the list is not added again.

**Decision.** The candidates are scored with `scores_in_order` on the neutral snapshot with shared draws. The best one
has the highest mean over the 32 samples, and ties go to the earlier candidate. AO2 leaves the baseline only if
`mean(d) - 2.33 x sd(d, ddof 1) / sqrt(32) > 0` for the paired differences against the baseline (a search threshold,
not a calibrated interval). If the estimator cannot be built or any candidate's score raises or is not finite, AO2
plays the protected baseline, logged `unsupported` with the reason. AO2 then plays the chosen order with AO's
executor.

**Logs** (`ao2_log`, one row per copier-board firing). Each row holds the copier and target sort ids and keys in the
live, baseline and chosen orders, the compatible targets, the candidate counts before and after protection, the
baseline and best means, the margin bound, `chosen`, `protect_live`, `unsupported`, swaps, idle counts for AO's order
and the chosen order, and seconds.

**Copier ablation score difference** (logging only): for each copier in the chosen order, the mean score minus the mean
score with that copier marked `debuff` in place. It is approximate: debuffing can change what another copier resolves
to. An unscorable ablation is logged as missing and never changes the action.

**Gate inputs.** The AO26 scan records AO2's decision in shadow at every copier-board exit (Antes 1-8), isolation
asserted. On these same pre-exit boards the idle counts for AO's order and AO2's order use one resolver and one
denominator (copiers). The O2 report prints supported, unsupported, protected-fallback, margin-refused and changed
counts and rates over all copier-board firings, and idle counts per copier.

## 4. Rule K (plan 3.3)

K is new code (`scripts/copier_trade_rule.py`). It does not reuse R's `ineligible` or `evaluate`. Those apply the $25
reserve, the credit-inclusive `spendable_dollars` and R's buy classes, and stop at `free_slot`, which is K's
direct-buy case.

**When.** At the agent's greedy shop NextRound in Antes 1-8, before the reorder. K is consumed at the first eligible
exit of a game, whatever the outcome.

**Exit gates,** read as R reads them: a face-down joker held (`gate_j`) makes the exit ineligible (`hidden`), and so
does a Stone card owned together with a held `STONE_SUPPRESS` joker (`stone`).

**Paths** (`paths`, shared with the recorder). Offers are Blueprint and Brainstorm in `shop_jokers`. Cash is
`game.dollars`; Credit Card debt never counts.
1. **Direct buy.** The offer's BuyCard row is in the base mask (the engine's legality includes capacity), and
   `cost == 0 or dollars >= cost`. The buy is materialised on an isolated clone: BuyCard on the offer found by sort id.
2. **Sale-funded buy,** only when the direct buy fails. Candidate sales are held jokers whose SellJoker row is in the
   base mask, of class S or D, not Eternal, not Negative and not a copier, with `dollars + sell_value >= cost`. Each
   is materialised on a fresh clone: SellCard, then the offer found again by sort id, then BuyCard.

On both paths the clone must show the copier held, the sold joker gone, dollars equal to
`dollars + sell_value - cost` and phase `shop`. A failing path is dropped with its reason (`no_cash`,
`no_sale_candidate`, `preflight_*`). An offer with no path is ineligible.

**Choice.** One feasible trade executes without scoring. With several, each post-trade clone board gets its family's
order from the same pure function the live reorder uses (`decide_v2`, or AO's target in Antes 3-8 and the live order
in Antes 1-2). It is then scored with one pre-trade `Estimator.from_state` on the neutral snapshot. A trade that
cannot be scored is skipped and counted (`k_scorer_fail`). Ranking is by descending mean, then direct before sale,
then the lower held index, then the lower shop slot. If no trade can be scored, K logs `no_trade_unsupported`, does
not trade, and is spent. The order used for ranking is logged (`rank_order`). `shop26_check.py rank-order` checks it
against the order the reorder plays at that exit.

**Execution** under `RunWrapper.scripted`, with the inner cap raised by one per step and kept for the game (the cap is
restored at the game boundary). Before the sale and before the buy, the live sort ids and base-mask legality are
checked again. After the trade the following are asserted:
- the copier is held and the sold joker is gone;
- dollars and the ordered joker list equal the clone's;
- the inner step count and cap both rose by exactly the number of K steps;
- agent steps are unchanged;
- no step ended the episode.

A buy refused after the sale raises `HalfSwap`, which invalidates the run. Kk and Kf execute the same trade before
the sale mask can matter. `shop26_check.py same-trade` checks the sold and bought sort ids and the post-trade state
hash.

**`Kk`.** After the trade the agent's mask, before predict and in every phase, drops each SellJoker row whose target is
the bought copier. If that leaves no legal action, the row stays for that one decision (`kk_lifts`). The step and
phase where the copier leaves the board are logged (`k_copier_removed`). K's state resets with every game. `Kf` adds
no mask.

**Arms.** `AO26` (AO plus the recorder: the scan), `AO2`, `KkAO2`, `KfAO2`, `KkAO`, `KfAO`. No arm uses LH. All are
greedy with the same evaluation flags.

## 5. The recorder and the saved states

The recorder runs at every greedy shop NextRound in Antes 1-8 of an s26 arm, before any rule, and never steps the live
game (isolation asserted). It writes one `s26_exits` row at every exit where a copier is offered or held. A row holds:
- the board, cash and slots;
- each offer's key, sort id, cost, path, sale candidates and reason, from `paths`;
- `k_eligible`, the eligible keys, and `first_eligible`;
- the prefix fields: agent step index; sha256 of the observation (keyed dtype, shape and bytes), of the agent mask
  and of the ordered action table; the game state hash; sha256 of the table generator's state;
  `prefix_chain` (a running sha256 over every agent action and the state hash after it); `blinds_done`; the remaining
  step budget.

Per game the recorder sets `s26_copier_held_any` (a copier on the board at some shop exit of Antes 1-8), the first
eligible step, and the stratum. At every recorded exit it saves the pre-exit snapshot with its rebuild state: the
table generator's state after enumeration, the ObsCompat object, the step cap, the step count and the agent steps.
These go to the game's side file `<out>/side/<agent>_<arm>/<deal>.json.gz`. A cached game with recorder rows counts as
done only if its side file exists.

**Prefix identity** (`shop26_check.py prefix`). For every deal of a K cell:
- the baseline and the K game must agree on whether a first eligible exit exists, and on its step;
- they must agree on all eight prefix fields at that exit, the chain included;
- K must have fired there.

An eligible no-trade is checked the same way. A first eligible exit that is missing on one side, or present on only
one side, is a failure.

## 6. Labels and the probe inputs (plan 3.6)

In arm `Kk(reorder)` the label recorder saves, before each K step:
- the policy observation and the agent's full mask (the indices of legal rows);
- the ordered action table and the label row;
- the legal alternate SellJoker rows;
- the snapshot and the rebuild state of section 5.

A direct buy gives one state (label: BuyCard). A sale-funded buy gives two (labels: SellJoker, then BuyCard). A label is
kept only if its row is legal in the full agent mask and its sort ids match the board. A pair with an illegal or
missing row is marked `pair_valid = 0` and never enters fitting or coverage. Coverage counts executed purchases, not
rows.

`shop26_stage_b.Rebuilt` restores a saved state into a fresh evaluation stack, by the F4b injector's route with the
saved ObsCompat object and table generator state. The tests check that it reproduces the saved observation, mask and
table exactly. In Stage C the probe tool replays each legal alternate sale from that state, finds the same offered
copier by sort id, and sums P(sale) x P(buy | sale). A path counts as evaluable only after the rebuilt chosen-sale path
reproduces the saved post-sale observation, mask and table. Stage B owns these inputs and the rebuild fixture. Stage C
owns the model evaluation.

**Split.** Fitting deals are 922000-925499, plus all of 927000-929999 if the extension is taken. Probe deals are
925500-926999. **Coverage for C1, per lineage,** is counted on the selected family's first-exit Blueprint-only stratum:
- at least 40 valid executed Blueprint purchases on fitting deals;
- at least 20 of them full-board sale-and-buy pairs;
- at least 10 evaluable full-board Blueprint probe paths.

Each trade's record carries the selected reorder's resolved target and whether the board was full. Coverage is also
reported by decision type, copier, board type and target.

## 7. Order of work, samples and estimators (plan 3.4, 3.5)

1. **Scan.** Arm AO26 on deals 922000-926999, shop13c_s1, s2 and s3: 15,000 greedy games, `--fresh`.
2. **Union and AO2.** Per lineage, the union is the deals whose AO game has `s26_copier_held_any` or a `k_eligible`
   exit. AO2 plays the union. Eligible exits and strata are taken from each baseline's own recorder rows.
3. **Controls.** AO2 also plays 100 deals per lineage outside its union: those with the smallest
   `sha256("shop26-control|shop13c_sK|<deal>")` (UTF-8, decimal deal), ties by ascending deal. Each control game must
   equal its AO26 game in every gameplay row, event and final state, excluding arm labels, timings and the new
   diagnostics (`shop26_check.py control`). Outside the union the AO26 game stands as AO2's game once the controls
   pass. If any control fails, no contrast is opened until the failure is explained and validity is rerun.
4. **Extension decision,** from the initial block's counts alone, before any paired outcome is opened. The block
   927000-929999 is scanned and replayed in the same way, controls included, if in either family:
   - the three lineages together have fewer than 150 Blueprint-only eligible games in 922000-926999; or
   - any lineage has fewer than 40 Blueprint-only eligible games in 922000-925499.

   All extension deals go to fitting.
5. **O2 and the reorder choice,** on every deal played by this point, the extension included. The idle counts use the
   same deals. AO2 is selected if at least 150 games held a copier in the AO game, O2's point estimate is at or above
   0, its lower 95% end is above -0.5 blinds, and AO2's idle count on the common boards is below AO's. Otherwise AO
   is kept.
6. **Sizing tranche.** The selected family's two K arms play their baseline's eligible games of 922000-922999. The
   tranche prints N, G, the paired sd and the clustered SE for the Blueprint-only stratum and pooled, never a mean. It
   scales the SE by `sqrt(G_tranche / G_full)`, using the full block's eligible counts (already frozen), and solves
   two-sided noncentral-t power at alpha 0.05 with `G_full - 1` df for the effect seen 80% of the time. With fewer
   than two clusters it reports the estimate as unavailable. No tranche output changes a gate.
7. **K arms** on the rest of the selected family's eligible games (plan 3.4, freeze council P1).
8. **Readouts and the gate to C1**, plan 3.5 as written. The report prints:
   - both arms with their N and G;
   - each stratum's share times V;
   - the actual all-scan contrast;
   - the STOP and HOLD reasons where they apply.

**Strata.** The eligible offers at a game's first eligible exit in its baseline fix the stratum: Blueprint only,
Brainstorm only, or both. The game stays there whatever K does, an eligible no-trade included.

**Contrasts.** The unit is the eligible game. Lineage-by-deal differences are equally weighted, and each distinct deal
is one cluster. The mean is `mean d`, and `SE^2 = G / (G - 1) x sum_g (sum_{i in g} (d_i - mean d))^2 / N^2` (CR1,
intercept only), with interval `mean +/- t(0.975, G - 1) x SE`. If G < 2 the interval is unavailable and cannot clear
an interval gate. The all-scan contrast uses the same formula over the whole scanned block, with zero only for
proven-unchanged games.

## 8. Runner and expected identities

- `rust_shop_panel.py --deal-list FILE` takes `agent deal` lines. Each lineage plays its own list in file order, and
  duplicates or unknown agents are refused. The production lists are generated from the frozen union, control and
  eligibility rows and committed with their sha256. Each `--out` pins a `manifest.json`: the deal list's sha256,
  agents, arms, each identity's sha256, the git commit and whether the tree is dirty. A restart that differs is
  refused. A cached game outside the cell's list is refused.
- **Expected identities.** `scripts/shop26_expected_identity.py` writes
  `notes/decisions/rust_port/shop26/expected_identity.json`. Before writing it checks the three model sha256s
  (`164f0d2c...`, `e0a25f7e...`, `68de30e4...`, full values in `shop26_check.MODEL_SHA256`) and the platform's official
  jackdaw 0.2.3 wheel (Linux `07d093d1...`, Mac `cded1ff5...`; `shop22_plan.md` section 6). It records the sha256 of
  every lineage-by-arm identity: model, engine, evaluation flags (obs v2, 640 actions), thresholds, Bell guard,
  BlindRecorder, obs-v2 digest, and the AO, AO2, K and recorder configs. It is committed at the final code. The smoke
  and every production run start with `--expect` on it, so a mismatch stops the run before its first game.

## 9. Validity (plan 7) and `shop26_check.py`

`shop26_check.py validity` fails on any of these:
- a model sha256 off its pin;
- a cell missing a deal or holding one twice;
- a masked action taken, a dead end or a truncation;
- a game above 24 blinds, or a win without 24;
- a game whose count of beaten blind rows differs from its row's blinds;
- `engine_steps` differing from `agent_steps + rule_swaps + k_rule_steps`;
- a K trade whose dollars differ from the computed amount;
- K firing twice in a game;
- a missing side file.

The other commands each check one thing:
- `prefix`: prefix identity (section 5);
- `same-trade`: Kk and Kf execute the same trade;
- `rank-order`: K's ranked order is the order the reorder plays;
- `control`: the control games.

An engine win below 24 blinds keeps its trace, and the stage is invalid until it is diagnosed. Isolation and
executor assertions stop the run.

## 10. Tests (plan 9; once at the final code)

`tests/test_shop26.py` uses fixture deals 972010-972029. On Linux it runs once at the final code, under
`nice taskset -c 0,1`, beside the existing tests of the changed files (`tests/test_shop21.py`,
`tests/test_shop25.py`, AO's tests). `notes/minimum_tests.md` item 1 says "on the Mac". The Mac belongs to shop25,
so this deviation gets its own log row. The tests cover:
- the estimator: seed vectors, determinism under a hidden deck shuffle, R's own seeding unchanged,
  `scores_in_order` against `scores`, the neutral snapshot, and Card Sharp's stale history;
- the resolver: right neighbour, leftmost, self-copy, chain, loop and idle;
- the protected list and its digest, and `COMPAT` against the engine source;
- AO2 equal to AO without a copier;
- the owner's boards:
  - Cavendish x3 ends with Blueprint left of it at the right end;
  - with Ramen at x1.3, Blueprint copies a +Mult joker;
  - a Baron board is scored;
  - Blueprint stays on Acrobat;
  - a Blueprint copying Mail-In Rebate keeps the live order;
  - an Ante 1 copier board uses the live order as its baseline;
- terminal `protect_live` (no scoring), the face-down guard, and ties and failures keeping the baseline;
- K's paths: a free slot, a full board selling only score jokers, a Negative copier, no sale candidate, Credit Card
  debt, the gates, mixed direct and sale ranking, partial and total scoring failure, and the `Kk` mask and lift;
- the scan equal to plain AO on 3 deals (972012-972014);
- real K games on 972018 (sale-funded Brainstorm) and 972025 (direct Brainstorm), arms AO2, KkAO2 and KfAO2:
  - prefix identity and the same trade in Kk and Kf;
  - engine-step and dollar accounting;
  - label legality, sort ids and pair validity;
  - the rebuild reproducing the saved observation, mask and table.

The smoke runs on 972000-972009 with all three lineages through AO26, then AO2, KkAO2 and KfAO2 on the smoke's union.
It starts with `--expect` and reports worker-seconds per game, per estimator call and per recorder exit, and the
recorder and merge bytes. One known scorer-firing fixture is chosen from a recorded snapshot before the smoke. No
native clean-clone regression is needed, because neither `native/` nor the observation code changes.

## 11. Cost, disk and machines

The scan takes 15,000 games at about 15 worker-seconds per AO game on an idle box (`handoff.md`, shop22 section), so
about 7.8 hours at W=8. Under shop25's load it took 36 worker-seconds. The replays cover about 1,500 AO2 games, 300
controls and two K arms on a few hundred to a thousand eligible games. The smoke reports worker-seconds per game,
estimator call and recorder exit, and the recorder and merge time and bytes. The run thread budgets the scan, the
sparse replays, the AO fallback where it applies, and the extension from those figures before the production launch.

Disk: about 2.5 GB of per-game files for the scan until `finalize_panel.py`, under 0.5 GB of side files, and under 1
GB for the replays. Job copies go in `jobs/shop26/{build,run}`.

shop25 has priority. Stage B games run on Linux only when no shop25 unit needs the cores, and on the Mac only under
the MacBook power rule with shop25's Mac queue idle. Splitting a stage across machines needs a fresh shop26 identity
fixture with shop22 section 6's comparison method, logged as an amendment first.

## 12. Deals (plan 11)

- Stage B: 922000-926999 (labels 922000-925499, probes 925500-926999), extension 927000-929999.
- Smoke: 972000-972009. Tests: 972010-972029.
- Reserved from the freeze; recorded in `handoff.md`'s deal list when spent.

## 13. Build-freeze items: where each is pinned

| Item | Where |
|---|---|
| Engine compatibility source, resolver, idle | sections 1, 3 |
| Public-pool order, seed serialisation, draws independent of hidden order | section 2 |
| Candidate tie-break; copier ablation score difference | section 3 |
| Support, refusal, protected-fallback and changed rates; idle per copier | section 3, gate inputs |
| Legal and counter checks on the sale and buy path | section 4 |
| Alternate-sale replay inputs and the rebuild fixture | sections 5, 6, 10 |
| Coverage floors by decision type; label validity | section 6 |
| Shadow and prefix fields; control sample; tranche schedule and power | sections 5, 7 |
| Expected identities | section 8 |
| Budget from the smoke workload, extension and AO fallback included | sections 10, 11 |
| Stage C freeze: teacher batches and fixed shuffle; rollout and sidecar health windows; teacher KL on rollout states and its use; probe checkpoint bound to the completed update count (Fable S9); shared P/O/OT acquisition and sale instrumentation; the layer in both reorder arms; numeric initial training seeds and prefixed deal streams; C1 seeds prelisted, unused by shop19, and cross-arm pairing (Fable S11); lane pass files for all three arms (Fable S11); the C2 power method and overlap counting (plan 6) | Stage C freeze |

## 14. Round-1 findings and where they went

| Finding | Disposition |
|---|---|
| Sol P1, P2; Opus SF1, SF2; Sol S5, S6 | plan v4.1 (plan section 13, last paragraph) |
| Sol B1 expected identities | section 8; `shop26_expected_identity.py`, `--expect` |
| Sol B2 / Opus FM2 terminal protect_live; guards; grouping | section 3; code `decide_v2` |
| Opus FM1 / Sol B2 protected list | section 3: 54 copyable keys (the seats differed; round 2 rules) |
| Sol B3 / Opus FM4 materialised trades, partial scoring, executor checks | section 4; code `copier_trade_rule` |
| Sol B4 / Opus FM3 samples, extension scope, controls, tranche, interval | section 7 |
| Sol B5 replay inputs, prefix chain, label pairs, blind reconciliation | sections 5, 6, 9 |
| Opus SF3 (no tranche mean), SF4 (G reason), SF5 (label and resolver tests), SF6 (same trade, rank order, blinds), SF7 (nice, taskset), SF8 (round field), SF9 (face-down), SF10 (ablation by debuff) | sections 3, 4, 7, 9, 10 |
| Sol should-fixes (seed evidence limits, facts labels, fixtures, budget, section 13 map) | sections 1, 2, 10, 11, 13 |
