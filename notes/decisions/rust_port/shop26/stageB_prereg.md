# shop26 Stage B pre-registration (r4: freeze council round-3 fixes)

Build-and-run thread, 19 Nov 2026. Status: r4, the text the freeze applies to (section 14). This file pins how Stage B of
`notes/decisions/rust_port/shop26_plan.md` is built, run and read. It follows plan v4.1: plan v4 (approved by the owner
at 17:30 SGT on 19 Nov 2026) plus the freeze council's round-1 plan text. Plan sections 3, 7, 8, 9 and 11 stay in
force. This file adds the details the plan leaves to the build freeze. Where it and the plan differ, the plan wins
unless a dated amendment row in `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` says otherwise.

Rounds 1 to 3 of the freeze council (`advisor/shop26_freeze_{sol,opus}_r{1,2,3}.md`) asked for the changes listed in
section 14.
Stage B trains nothing. It plays the three fixed shop13c finals with test-time rules. No reward term exists anywhere
in Stage B.

## 1. Facts gathered for the freeze (records only, no games)

Scripts and outputs are in `shop26/facts/protected/`.

- **Protected targets** (`count_protected.py`, `.out`). The engine's copy rule was applied to the logged AO boards:

  | Records | Copier firings | Holding a copyable joker of class R, E, U or G | AO moves a copier off a live R, E, U or G target (any copyability) |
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

**Guards, before any resolver or score.** The face-down guard runs first, before the board is classified or either
order is computed, in `decide_v2` and in the exit dispatch (`shop26_stage_b.ao2_exit`). A face-down joker: in Antes 3-8
AO2 fails closed as AO does (the run stops), excluded boards included; in Antes 1-2 it keeps the live order, and a
copier board is logged `hidden` in `ao2_log`. A Stone card owned and a `public_view.STONE_SUPPRESS` joker held: after
the terminal live protection and before any candidate is built or scored, AO2 plays AO's baseline, logged with status
`stone` and an empty `unsupported`, so the per-game unsupported count holds scorer failures only.

**Baseline.** The baseline is the order the AO arm would play at this exit: AO's target in Antes 3-8, the live order
in Antes 1-2.

**Resolver.** `resolve(order)` returns each copier's target sort id under the engine rule of section 1 (no target,
self-copy and loop give "none"). One function serves AO2's candidates, protection and the idle counts. A copier is
**idle** when its target is none or a key whose `blueprint_compat` is false. Idle is a structural metadata measure:
it reads positions and `blueprint_compat`, not engine debuffs or the target's current effect. `COMPAT` (121 keys) is vendored from
jackdaw-data `generated.rs` at a9604a6 with sha256 `ae32e473...` of its JSON list, and a test checks it against the
source when the source is present. Compatibility is a metadata readout. Scores always come from the engine.

**Protection.** The protected keys are the keys of rule R's classes R, E, U and G that are in `COMPAT`: 54 keys, the
compact JSON list's sha256 `6171e1b46fa70f30188ef777eb002093dd0996521b9252909813324c176a567f`. Classes R, E and U have
copied effects the neutral first-hand score does not value: round position, money and utility. Class G is protected
because a growth joker's main effect grows during the blind (Green Joker gains Mult per hand, `batch_b.rs:443-450`),
so the first-hand score undervalues the copy. A copier on a key that cannot be copied copies nothing and is idle, so
such a key is not protected. Plan 3.2 protects "a target whose effect the first-hand scorer cannot value", and a
target with no copied effect has nothing to protect. The council ruled for the 54 in round 2, both seats agreeing. The
engine copies no effect of any of the 22 non-compatible R, E and U keys: 13 are passive (`mod.rs:202-223`), and no
config gives them `x_mult`, `t_mult` or `t_chips`; the other 9 refuse a copy through `ctx.blueprint` or the
end-of-round guard (`mod.rs:325-327`). `config_v2()` hashes the same compact JSON list (separators `,` and `:`).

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
to. An unscorable ablation is logged as missing for that copier only, keeps the other copiers' values, and never
changes the action.

**Gate inputs.** The AO26 scan records AO2's decision in shadow at every exit with a held copier (Antes 1-8), excluded
and hidden boards included, isolation asserted. Each such recorder row holds `n_copiers`, `ao2_status`
(`protect_live`, `stone`, `unsupported`, `single_candidate`, `changed`, `margin_refused`, `baseline_best`,
`excluded_<reason>` or `hidden`), `ao2_vs_ao` (AO2's order differs from AO's), `ao2_vs_live` (it differs from the live order), both idle
counts, the candidate count and the margin bound. On the public boards the idle counts for AO's order and AO2's order
use one resolver and one denominator (copiers). Hidden boards have no idle count; they are left out of both sides and
their number is printed. `shop26_readout.py o2` prints the status counts, the AO-relative and live-relative change
counts and the idle totals.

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
`dollars + sell_value - cost` and phase `shop`. A path is dropped, with its reason (`no_cash`, `no_sale_candidate`,
`preflight_*`), only on an engine-illegal step (`IllegalActionError`) or a failed post-condition (`PreflightFail`). Any
other fault in a pre-flight (snapshot, isolation, an unported engine path) stops the game. An offer with no path is
ineligible.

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
- each K step returns reward 0, leaves the phase `shop`, and neither terminates nor truncates the episode.

Any failure of the buy after a live sale (a refused row, an engine error or a failed post-condition) raises
`HalfSwap` with the deal and both sort ids, which invalidates the run. This covers every step after the live sale: the
refreshed board and table, the buy lookup and legality, the buy, and the post-trade dollars, board and counter
assertions. Kk and Kf execute the same trade before
the sale mask can matter. `shop26_check.py pairs` checks the outcome, path, sold and bought sort ids and the
post-trade state hash.

**`Kk`.** After the trade the agent's mask, before predict and in every phase, drops each SellJoker row whose target is
the bought copier. If that leaves no legal action, the row stays for that one decision (`kk_lifts`). In both variants
the first transition that removes the bought sort id is traced: its step, phase, whether it was a sale, and whether it
was the game's final transition (`k_removed_*`). K's state resets with every game. `Kf` adds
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
  step budget;
- in arm AO26, the shadow fields of section 3.

Per game every s26 arm also records the engine's own end flags (`s26_terminated`, `s26_truncated`), the base step
counter (`s26_inner_steps`), the final state hash (`s26_final_hash`) and the action chain at the end
(`s26_chain_end`). K's log row also holds the pre-trade fullness (`pre_full`), the joker order when the agent's
NextRound is played (`exit_order`, after the reorder, a no-swap exit included) and the bought copier's resolved target
there (`exit_target_sid`, `exit_target_key`).

Per game the recorder sets `s26_copier_held_any` (a copier on the board at some shop exit of Antes 1-8), the first
eligible step, and the stratum. At every recorded exit it saves the pre-exit snapshot with its rebuild state: the
table generator's state after enumeration, the ObsCompat object, the step cap, the step count and the agent steps.
These go to the game's side file `<out>/side/<agent>_<arm>/<deal>.json.gz`, which holds the deal and the arm and is
written before the game's checkpoint line. On a restart every cached line of an s26 cell must carry the run's
thresholds and identity, and a cached game with recorder rows or labels needs a readable side file that names the same
deal and arm and holds one snapshot per recorder row and the game's label count. A missing, unreadable or mismatched
side file stops the run (never a second line for the deal); the cell is rerun into a new `--out`. The manifest also
pins `--chunks` and `--offer-log`, so a restart reads the same checkpoint shards with the same fields.

**Prefix identity** (`shop26_check.py pairs`), per declared partition (the tranche 922000-922999; the rest; the
extension). The baseline cell is checked against its own committed list, and its game summary must agree with its first
eligible rows. On the partition the committed K list must equal the baseline's eligible games, and Kk and Kf must each
hold exactly the K list once (an empty partition is valid only with no eligible game). For every game on the K list:
- each K game has exactly one first eligible exit, at the same step;
- the two agree on the prefix fields (step, agent steps, the obs, mask and table sha256s, state hash, table generator,
  `prefix_chain`, `blinds_done`, budget, ante, round, dollars, eligible keys) and on the stratum;
- K fired there exactly once, an eligible no-trade included.

A K game eligible or firing where its baseline is not, or a missing cell, row or K firing, is a failure. On the same
complete set Kk and Kf must show the same outcome, path, sold and bought sort ids and post-trade state hash.

## 6. Labels and the probe inputs (plan 3.6)

In arm `Kk(reorder)` the label recorder saves, before each K step:
- the policy observation and the agent's full mask (the indices of legal rows);
- the ordered action table and the label row;
- the legal alternate SellJoker rows;
- the snapshot and the rebuild state of section 5.

A direct buy gives one state (label: BuyCard). A sale-funded buy gives two (labels: SellJoker, then BuyCard). Each
label is checked against its own saved boundary (`shop26_stage_b.label_ok`): the row is in the saved mask, its table
kind is the label's kind, and its target in the saved board is the trade's sort id (the copier in `shop_jokers` for a
buy, the sold joker for a sale). A trade's labels are `pair_valid = 1` only if every label passes and the kinds are
exactly `[buy]` (direct) or `[sale, buy]`; otherwise all of them are 0 and never enter fitting or coverage. Coverage
counts executed purchases, not rows. The fitting bank's sha256 (over each valid label's kind, row, obs sha256, mask
and table) is committed before Stage C uses it, and a test checks that an independent replay gives the same hash.

`shop26_stage_b.Rebuilt` restores a saved state into a fresh evaluation stack, by the F4b injector's route with the
saved ObsCompat object. It sets the saved table generator state before enumerating and asserts that enumeration leaves
it unchanged. `Rebuilt.step(a, scripted=True)` takes a rule's step with the live semantics (cap +1, agent steps
unchanged). The tests check that it reproduces the saved observation, mask and table exactly, and that the rebuilt
pre-sale state of 972018, stepped through K's sale, reproduces the saved buy decision's observation, mask, table and
counters. In Stage C the probe tool replays each legal alternate sale from that state, finds the same offered copier
by sort id, and sums P(sale) x P(buy | sale). A **probe path** is a full-board, sale-funded Blueprint trade of the Kk
arm on a probe deal (Blueprint-only stratum, both labels valid). It counts as evaluable only after that same
rebuilt-sale comparison passes for it (`shop26_readout.py gate`, coverage). Stage B owns these inputs and the rebuild
fixture. Stage C owns the model evaluation.

**Split.** Fitting deals are 922000-925499, plus all of 927000-929999 if the extension is taken. Probe deals are
925500-926999. **Coverage for C1, per lineage,** is counted on the selected family's first-exit Blueprint-only stratum:
- at least 40 valid executed Blueprint purchases on fitting deals;
- at least 20 of them full-board sale-and-buy pairs;
- at least 10 evaluable full-board Blueprint probe paths.

Each trade's record carries the selected reorder's resolved target at shop exit and whether the board was full.
Coverage is also reported by decision type, copier, board type and target.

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

   All extension deals go to fitting. The extension is its own block: `lists` chooses its union and its own 100
   controls per lineage from the extension scan alone, and `validity`, `control` and `pairs` run on each block's outs
   and lists separately. The readouts after step 4 read both blocks together (`--extension`).
5. **O2 and the reorder choice,** on every deal played by this point, the extension included. The idle counts use the
   same deals. AO2 is selected if at least 150 games held a copier in the AO game, O2's point estimate is at or above
   0, its lower 95% end is above -0.5 blinds, and AO2's idle count on the common boards is below AO's. Otherwise AO
   is kept.
6. **Sizing tranche.** The selected family's two K arms play their baseline's eligible games of 922000-922999. The
   tranche prints N, G, the paired sd and the clustered SE for the Blueprint-only stratum and pooled, never a mean
   (the mean enters only the centring inside the SE). It scales the SE by `sqrt(G_tranche / G_full)`, using the full
   block's eligible counts (already frozen), and solves two-sided noncentral-t power at alpha 0.05 with `G_full - 1`
   df for the smallest effect detected with 80% power. This assumes the full block's clusters have the tranche's
   composition and spread, and the output says so. With fewer than two clusters it reports the estimate as
   unavailable. No tranche output changes a gate.
7. **K arms** on the rest of the selected family's eligible games (plan 3.4, freeze council P1).
**Sealed outputs.** For every s26 run the runner prints counts only (games, deal range, eligible games and strata, K
firings and trades, AO2 firings, masked actions, dead ends), never blinds, wins or means, and `--record` is refused.
Outcomes are read only through `scripts/shop26_readout.py`, committed with the build, one command per step: `lists`
(steps 2-3), `extension` (step 4, counts only), `o2` (step 5), `k-lists` and `tranche` (step 6), `gate` (step 8), and
`bank` (the fitting bank's sha256 before Stage C). Contrasts open only in this order. Every command first validates its
inputs as complete sets and stops before printing a number if anything is missing or extra (council 19 Nov, Sol r4):
- every cell's game summaries agree with its recorder stream (every summary and recorder field present, the recorder
  row count, the first eligible row as the earliest eligible exit at the summary's step, the stratum its eligible keys
  give, the held flag), and no stream row belongs to another game, an empty cell included
  (`shop26_check.reconcile_cell`);
- each step follows the recorded decisions: `extension --record` writes the extension decision, `o2` requires it and
  writes the reorder decision, and `k-lists`, `tranche`, `gate` and `bank` require that record, its family and its
  block choice (`lists --extension` requires the decision to extend). Each record holds, by role (scan, AO2) and
  block, the sha256 of the parsed results it read (canonical JSON, so a finalized `.gz` gives the same digest).
  `lists --extension` and `o2` check the initial block's results against the extension record, and `k-lists`,
  `tranche`, `gate` and `bank` check the scan (and AO2's replays for family AO2, or whenever given) against the o2
  record, so a step cannot read results other than the ones its decision read;
- a control's AO2 game equals its AO26 game in rows, final state, action chain and every stream present on both
  sides (the required control streams and `offers`);
- a side record matches its game (deal, arm, snapshot and label counts), and a game's labels are exactly the group
  of its one K trade: `[buy]` for a direct trade or `[sale, buy]` for a sale-funded one, in `k_step` order, at the
  firing's step, carrying the trade's sort ids, and all flagged valid or all not; a group flagged invalid (the
  recorder marks a capture invalid when it skipped a masked step, so the group may be partial) or an empty capture
  counts nowhere, and a group flagged valid that fails `shop26_stage_b.label_ok` with the trade's sort ids stops the command
  (`shop26_readout.trade_labels`, used by coverage and the bank); a probe path counts only through
  `shop26_stage_b.sale_reaches_buy`, which also compares the step counters, with the rebuild flags taken from the
  cell's own identity;
- `-` stands for an empty partition's K outs in `pairs`, `tranche`, `gate` and `bank`; given paths are always read.
- the scan holds the three pinned lineages on exactly the declared blocks (922000-926999, plus 927000-929999 when the
  extension is declared);
- each block's union and controls are chosen from that block alone, and AO2 holds exactly the union and controls;
- every control's AO2 row equals its AO26 row (all non-diagnostic fields, final state hash, action chain) before any
  AO26 row stands in for an AO2 game;
- each K arm holds exactly the family's eligible games of the partition read (`tranche`: the tranche; `gate` and
  `bank`: all);
- a held-copier recorder row needs a shadow status, and a public one needs both idle counts.

The gate output names the reasons with its route: the lineages and floors short for HOLD; the interval, what K sold,
the Kf copier removals and the K no-trades for STOP; "interval unavailable" when G < 2; the early-ante limit when AO is
kept; and the ordinary-deal half-width (0.11) beside the all-scan contrast. Coverage is broken down by copier, decision
type, board type, exit target and label validity.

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

- A Stage B run (any s26 arm, or a `--deal-list`) refuses to start without `--out`, `--expect` and `--deal-list`, and
  refuses `--record`. It plays one arm per `--out`: the scan, AO2's replays, Kk and Kf each go to their own out,
  because every readout and `pairs` reads one arm per out. Every listed deal must be in 922000-929999 or
  972000-972029.
- `rust_shop_panel.py --deal-list FILE` takes `agent deal` lines. Each lineage plays its own list in file order, and
  duplicates or unknown agents are refused. The production lists are written by `shop26_readout.py` from the frozen
  union, control and eligibility rows and committed with their sha256. Each `--out` pins a `manifest.json`: the
  parsed lists' sha256 and the file's bytes' sha256, agents, arms, `--chunks`, `--offer-log`, each identity's sha256
  and the first start's git commit. A start from a checkout with uncommitted changes to tracked code (`scripts/`,
  `native/`, the requirements files) is refused. A restart that differs in anything but the git commit is refused; the
  code sha256s inside each identity bind the code, so a commit of notes or logs in the run checkout does not block a
  restart. The expected identities are compared again on every start.
- `shop26_readout.py scan-list --block initial|extension|smoke` writes the scan's list (the three lineages on every deal
  of the block); a K list names only the lineages that have games, and the K run passes only those as `--agents`.
- On resume a cached line counts only with the same thresholds and identity. A deal cached twice, a cached game
  outside the cell's list, or a side record that is unreadable or names another deal, arm or snapshot count stops the
  run.
- **Expected identities.** `scripts/shop26_expected_identity.py` writes
  `notes/decisions/rust_port/shop26/expected_identity.json`. Before writing it checks the three model sha256s
  (`164f0d2c...`, `e0a25f7e...`, `68de30e4...`, full values in `shop26_check.MODEL_SHA256`) and the platform's official
  jackdaw 0.2.3 wheel (Linux `07d093d1...`, Mac `cded1ff5...`; `shop22_plan.md` section 6). For each lineage it then
  checks the AO stack independently: the flags, thresholds, Bell guard, BlindRecorder, obs-v2 digest and AO config of
  arm AO must equal `data/shop19_aov970000/shop_baseline/<agent>+shopAO/identity.json`, and the model sha256 too. It
  records the sha256 of every lineage-by-arm identity. For s26 arms the identity holds the model, engine, evaluation
  flags (obs v2, 640 actions), thresholds, Bell guard, BlindRecorder, obs-v2 digest, the AO, AO2, K and recorder
  configs, the sha256 of each project file a game runs (`shop26_stage_b.CODE_FILES`: every `scripts/` module a played
  KkAO2 game imports in a fresh process, checked by a test) and the Python and dependency
  versions (jackdaw, torch, numpy, stable-baselines3, sb3-contrib, gymnasium). The file therefore belongs to one
  platform and one commit. It is committed at the final code (Linux). The smoke and every production run start with
  `--expect` on it, so a mismatch stops the run before its first game. A Mac run needs its own file, logged as an
  amendment first (section 11).

## 9. Validity (plan 7) and `shop26_check.py`

Every command first checks that each cell it reads appears once and holds each listed deal once.
`shop26_check.py validity OUT --deal-list FILE` fails on any of these:
- a model sha256 off its pin;
- a cell missing a deal or holding one twice, or lineages other than the list's;
- a masked action taken or a dead end;
- a game without exactly one game-end row, a truncated game-end row, or an s26 game whose engine flags are not
  terminated and untruncated;
- a game above 24 blinds, or a win without 24;
- a game whose count of beaten blind rows differs from its row's blinds;
- `engine_steps` differing from `agent_steps + rule_swaps + k_rule_steps`, or from the engine's base step counter;
- a missing final state hash or action chain;
- a game whose recorder rows differ in number from its `s26_exits_n`;
- a missing, unreadable or mismatched side record (deal, arm, snapshot and label counts);
- a K trade whose dollars differ from the computed amount, K firing twice in a game, or a K row for an unlisted game.

The other commands:
- `pairs FAMILY BASE KK KF --base-list FILE --k-list FILE --partition LO-HI...`: prefix identity and the same trade on
  one partition's complete eligible set (section 5). `k-lists` writes one list per partition, each inside one block:
  the tranche, the rest of the initial block, and the extension. An empty K list is reported "NOT EXERCISED" with `-`
  for the K outs, and `rank-order` reports "NOT EXERCISED" when no trade was ranked;
- `rank-order OUT`: every K row has an `exit_order` (`-` records an empty board), and every ranked trade (more than one
  feasible trade scored) has a ranked order equal to it;
- `control AO26_OUT AO2_OUT --controls FILE`: every listed control has one AO26 game and one AO2 game, equal in every
  row field, stream row and event, in the final state hash and in the action chain, leaving out only timings, arm
  labels and the new diagnostics (`ao2_*`, `k_*`, `kk_*`). The required streams are the shop and hand events, the
  blind recorder's three streams, AF's two, AO's log and the three shop26 streams; a stream absent on either side, a
  stream on one side only, a missing control or a wrong arm fails.

An engine win below 24 blinds makes the stage invalid until it is diagnosed. The runner keeps no per-step trace, so
the diagnosis replays that game alone with `rust_scripted_shop.play_seed(..., trace=...)` under the same pinned identity
(the game is a function of its deal and identity) and saves the action and state-hash trace beside the run's
results. `validity` also prints, as INFO, the recorder exits whose `game.round` differs from `blinds_done`. Isolation and
executor assertions stop the run.

## 10. Tests (plan 9; once at the final code)

`tests/test_shop26.py` uses fixture deals 972010-972029. On Linux it runs once at the final code with exactly

```bash
PYTHONDONTWRITEBYTECODE=1 nice taskset -c 0,1 ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q -p no:cacheprovider \
    tests/test_shop26.py tests/test_shop21.py tests/test_shop25.py tests/test_shop07_ao.py
```

The interpreter is the T3 worktree's link to the Linux box's `py-rust023` setup (worktrees have no `.venvs/`).
`notes/minimum_tests.md` item 1 says "on the Mac" with the machine's cores. The Mac belongs to shop25 and the Linux box
runs shop25's units, so the run uses two Linux cores; this deviation gets its own log row with the command and its
result. The tests cover:
- the estimator: seed vectors, determinism under a hidden deck shuffle, R's own seeding unchanged,
  `scores_in_order` against `scores`, the neutral snapshot, and Card Sharp's stale history;
- the resolver: right neighbour, leftmost, self-copy, chain, loop and idle; on all 24 orders of {Brainstorm,
  Blueprint, Brainstorm, Joker}, orders with the same resolved number of Joker copies score the same in the engine
  and more copies score more;
- the protected list and its digest, and `COMPAT` against the engine source;
- AO2 equal to AO without a copier;
- the owner's boards:
  - Cavendish x3 ends with Blueprint left of it at the right end;
  - with Ramen at x1.3, Blueprint copies a +Mult joker;
  - a Baron board is scored;
  - Blueprint stays on Acrobat;
  - a Blueprint copying Mail-In Rebate keeps the live order;
  - an Ante 1 copier board uses the live order as its baseline;
- terminal `protect_live` (zero scorer calls, counted), the face-down guard, and ties and failures keeping the
  baseline;
- K's paths: a free slot, a full board selling only score jokers, a Negative copier, no sale candidate, Credit Card
  debt, the gates, mixed direct and sale ranking, partial and total scoring failure, and the `Kk` mask and lift;
- the scan equal to plain AO on 3 deals (972012-972014);
- real K games on 972018 (sale-funded Brainstorm) and 972025 (direct Brainstorm), arms AO2, KkAO2 and KfAO2:
  - prefix identity and the same trade in Kk and Kf;
  - engine-step and dollar accounting;
  - label legality, sort ids and pair validity (`label_ok`), pre-trade fullness and the exit target;
  - the rebuild reproducing the saved observation, mask and table;
  - the rebuilt pre-sale state stepped through the sale reproducing the saved buy decision;
  - the label bank's hash equal on an independent replay;
- KkAO and KfAO on 972018 against AO26: `pairs`, `rank-order`, and a missing deal failing;
- the checkers refusing missing evidence: a missing cell or K row (`pairs`), a missing control or wrong arm
  (`control`);
- the AO26 shadow fields on a held-copier board; the runner's Stage B deal ranges, sealed summary and code pins;
- the readout statistics on synthetic data: t quantiles, CR1 SE and interval, the sizing output (no mean, the
  df-29 power factor) and the G < 2 case.

The smoke runs on 972000-972009 with all three lineages through AO26, then `shop26_readout.py lists --smoke` gives
AO2's list (the smoke's union and its controls). The smoke's `extension --smoke` record never extends, and its `o2
--smoke` record decides the family from the smoke's own games with the production thresholds (with at most 30 games
it cannot reach 150 held games, so it records AO). `k-lists` on that family gives the K lists, and Kk and Kf run in
separate outs, as in production. The AO2-family K arms are covered by the tests on 972018 and 972025, not by the
smoke. It starts with `--expect` on the committed file, runs `shop26_check.py validity`, `pairs` (on the k-lists
partition), `rank-order` and `control` (on at least one real control deal) on its outputs. A check with nothing to
check on the smoke (no eligible game for a lineage, no sale-funded or ranked trade) is reported "not exercised", not
passed. The smoke then runs every readout command on its own outs, read back from disk, in the production order: `extension`
(with its record), `o2`, `k-lists`, `tranche`, `gate` and `bank`, with `--smoke`. The smoke has no probe range, so
its coverage runs no probe rebuild; the rebuild is covered by a test on the 972018 game's labels, held in memory,
not read from a side file. Because the smoke may hold no K game, it also runs `AO26`, `KkAO` and `KfAO` on deal 972018
for `shop13c_s1+ov2` through the runner, each into its own `--out` with `--expect`, and runs `validity`, `pairs` (AO
family, partition 972018-972018) and `rank-order` on them, so K arms and their side files are read from disk once
before step 6; a coverage rebuild that fails is listed by deal (`probe_paths_failed`), never only counted. It records the
peak memory of each checker and readout command, and the run thread projects the production scan's peak from it
before step 1 (14 GB box, shop25 beside it). The smoke restarts one cell into its own `--out` to exercise the resume
checks, and reports worker-seconds per
game and per recorder exit, and the recorder, side-file and merge bytes. The recorder and AO2 timers include the work
around them and there is no per-estimator-call timer, so per-call times are reported as estimates (labelled so). One known scorer-firing fixture is chosen from a recorded snapshot before the smoke. No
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

Round 2 (`advisor/shop26_freeze_{sol,opus}_r2.md`; Sol DISAGREE with six must-fixes; Opus DISAGREE with one
must-fix, the control check's final state, and six should-fixes). Both seats agree with the 54 protected keys.

| Finding | Disposition |
|---|---|
| Sol M1 / Opus S5 expected identity and resume fail closed | section 8; `rust_shop_panel.main`, `identity`, `run_job`, `pin_manifest`; `shop26_expected_identity.py` (AO stack checked against the shop19 records); `shop26_stage_b.CODE_FILES`, `STAGE_B_DEALS` |
| Sol M2 / Opus S2 guard first; shadow gate inputs | section 3 (guards, gate inputs); `decide_v2`, `ao2_exit`, the AO26 shadow block |
| Sol M3 / Opus S3 K boundary and visible pre-flight faults | section 4; `copier_trade_rule` (`PATH_REFUSALS`, `play`, `HalfSwap`, `Tracker` removal trace) |
| Sol M4 / Opus M1 (control check, final state) controls and sealed outputs | sections 7 (sealed outputs), 9 (`control`); `shop26_stage_b.sealed_summary` |
| Sol M5 / Opus SF6 checks bound to complete sets | sections 5, 9; `shop26_check.py` rewritten (`pairs`, `validity`, `rank-order`) |
| Sol M6 label pairs, chosen-sale transition, bank hash | sections 5, 6, 10; `label_ok`, `Rebuilt.step(scripted=True)`, the 972018 transition test, the bank replay test |
| Opus S4 readout code before step 4 | section 7; `scripts/shop26_readout.py` with a synthetic-data test |
| Opus S6, S7; Sol S2 wording and digest | sections 1, 3, 7; `config_v2` compact JSON |
| Sol S1 fixtures | section 10 (engine-scored chain and loop, zero scorer calls, KkAO and KfAO on 972018) |
| Sol S3 test record; Sol S4 runner diagnostics | sections 8, 10; the sealed summary prints per-lineage deal counts and ranges |

Round 3, the last (`advisor/shop26_freeze_{sol,opus}_r3.md`). Sol: DISAGREE with four must-fixes; Opus: DISAGREE with
two (N1 and N2, which match Sol's 2 and a defect the build found itself). Every must-fix of both seats is taken, the more
conservative option, with both seats' should-fixes.

| Finding | Disposition |
|---|---|
| Sol r3 1 resume with missing or conflicting evidence | section 5; `run_job` fails closed on a missing side file, refuses any s26 line with other thresholds or identity, checks the label count; the manifest pins `--chunks` and `--offer-log` |
| Sol r3 2 `pairs` for the sparse K schedule | sections 5, 9; `shop26_check.pairs` takes the baseline list, the K list and the partition; test with an ineligible baseline game |
| Sol r3 3 readout inputs; control streams | sections 7, 9; `shop26_readout` validation (`scan_rows`, `union_controls`, `ao2_rows`, `family_rows`, `k_cells`); `control` requires `CONTROL_STREAMS`; tests for each refusal |
| Sol r3 4 power at two clusters | section 7; `nct_power` integrates over `U = sqrt(V)`; tests pin size 0.05 at df 1, 2, 29 and the factors 16.334 (df 1) and 2.8987 (df 29) |
| Sol r3 should-fixes 1-5 | sections 3, 4, 6, 7, 9; the Stone gate before candidates (test), hidden early boards logged, every post-sale failure a `HalfSwap`, `exit_order` `-`, ranked trades by `n_trades`, the INFO round count, the short-win replay, the gate's reasons and breakdowns, `bank`, the direct-buy bank replay |
| Opus r3 N1 `pairs` on the production layout; N2 AO's log in AO2 rows | the same fixes as Sol r3 2 and the build finding below; the control test builds its cells through `run_job` and `merge_chunks`; the smoke's K lists come from `k-lists` |
| Opus r3 S-a to S-g | S-a, S-b, S-c, S-d, S-e as Sol r3 4, 3 and should-fixes (`--ao2` required for AO2: `family_rows` stops without it); S-f section 7 step 4; S-g section 6 |
| Advisor (Fable, built-in tool) before the freeze | no frozen scan list: `scan-list`; restarts no longer compare the git commit (code pins bind the code); `CODE_FILES` was missing 9 modules a played game imports (now complete, with a fresh-process test); smoke K lists name only lineages with games, "not exercised" reported as such |
| `review-diff` of the round-3 delta (Opus standards and spec reviewers) | the `k-lists` rest list mixed two blocks: one list per partition now (test); `bank` validates the Kk set; the sale step itself is inside `HalfSwap`; Stone no longer counts as unsupported; `pairs` checks Kf on empty lineages and prints "NOT EXERCISED"; four conditionally imported modules added to `CODE_FILES`; stale docstrings |
| Today's council (Fable 5.2 + Sol) on the post-round-3 changes: Sol r4 1-4 | 1: `expected_identity.json` is generated and committed at the freeze; 2: section 7 (reconciled cells, decision records, control streams incl. `offers`, side-record checks); 3: `-` for empty partitions, given paths read, exact cell keys, stray first rows refused; 4: `sale_reaches_buy` with counters, identity flags |
| Sol r4 should-fixes | the STOP report (sold, resold vs removed, no-trade causes, the gain still in the interval), `n_trades` required on traded rows, malformed side records and missing event streams refused on restart, git return codes and rename paths, `machine.py` pinned, `stone` in the status list, smoke timings labelled |
| Fable r4 (AGREE at 0cd1275f5) should-fixes | the smoke runs every readout command from disk and records peak memory for a production projection; failed probe rebuilds listed by deal; 1eb9e2757 goes to the council's second round |
| Today's council round 2: Sol r5 1-5 | 1: the smoke's extension record never extends and the smoke follows its own o2 record (section 10); 2: records hold digests by role and block, checked by every later step (test with a substituted scan); `k_cells` runs the pairs checks inside `tranche`, `gate` and `bank`; 3: `reconcile_cell` checks fields, the earliest eligible exit, the stratum from the keys, the held flag and stray rows in empty cells; 4: `trade_labels` ties each label group to its K trade (test); 5: one arm per `--out` (section 8) |
| Fable r5 (DISAGREE at 671b73574) 1-2 and should-fixes | 1 and 2 as Sol r5 1 and 5; a probe rebuild that raises is listed with its error; a decision record's path must be free before the readout runs; a cut checkpoint line stops with the whole-out recovery instruction; a Stage B run refuses the scorer override variables; the smoke text no longer claims a probe rebuild; usage text |
| Today's council round 3: Sol r6 (DISAGREE at d2bcf2e26) | the must-fix: a capture flagged invalid, partial or empty, counts zero instead of stopping `gate` and `bank`; mixed flags still stop (test); should-fixes: the STOP report's teaching caveat, a blank `exit_order` refused |
| Today's council round 3: Fable r6 (AGREE at d2bcf2e26; no must-fix at be7150db3) | after 3 rounds Sol's one must-fix is taken (be7150db3, which Fable read), and the more conservative option adds Fable's should-fixes 3 and 4: the smoke runs the AO-family K arms on 972018 through the runner from disk, and the rebuild sentence says the test reads labels held in memory; a test for the runner's two-arm and scorer-override refusals |
| Sol r5 should-fixes | `unsupported` kept in K's log (the STOP report's causes); `exit_order` null or blank refused; checker PASS lines kept off the readouts' JSON |
| Build finding: arm AO2 left AO's log inside its game rows | `rust_shop_panel.arm_streams` splits `ao_log` for `ao2` arms too, so AO2 and AO26 rows compare field by field; the test cells now split rows exactly as `run_job` does |
