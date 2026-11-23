# Round 30 plan: DC, buy Director's Cut and reroll a deadly Ante 8 Boss (fixed shop13c finals, obs v2, no training) — v4, FROZEN 23 Nov 2026

Draft by the Round 30 continuation thread (Opus 5.5, high), 23 Nov 2026. v2 applies plan council r1 (Sol r1 B1-B5,
Opus r1 B1-B2 and their should-fix items; `advisor/round30_plan_{sol,opus}_r1.md`); the change list is section 15.
v3 applies council r2 (section 16). v4 applies council r3 and is frozen (section 17): Opus r3 AGREE, Sol r3 DISAGREE on
one item whose exact text is applied verbatim, the more conservative option after three rounds.
Starts from the frozen Stage F facts plan (`round30/facts_plan.md` v3, sha256 a3a4c773..., section 4 rule 2 defaults
and carried requirements), its results (`round30/facts/trackD.{md,json}`, `f4_games.tsv`, voucher lists) and the
power check (`round30/power_check.md`, a planning sketch; section 12 gives the council's corrections to it). Lever:
council PASS r2 (`advisor/round30_lever_{sol,opus}_r2.md`); honesty ruling with five conditions in
`advisor/round30_lever_opus_r2.md` "Ruling on honesty". Baseline **LHF2RR78AOa4** (Round 29 HELPS on blinds, entry 68).
Everything this plan does not change is as frozen in `round29_plan.md` sections 2-3 (LHF) and, through it,
`round27_plan.md` and `shop25_plan.md`. Review: council of Sol (codex gpt-6.2-sol, xhigh, priority) + Opus
(claude-opus-5-5, high); passes when both AGREE with no open objection, at most 3 rounds; after 3 rounds the more
conservative option is taken and logged (AGENTS.md, Autonomy). Nothing is trained, so nothing can enter a reward.

## 0. Where the frozen defaults, carried requirements and honesty conditions are met

| Item (facts_plan.md section 4) | Where |
|---|---|
| At most 4 active Mac hours (Stage A) | 7.5 S3 (projected about 2.5 h) |
| Reroll stop: fewer than half F4's per-copy prediction, or zero | 7.5 S1 (13 / 13 / 25 predicted on these exact deals) |
| Harm on blinds beaten before the Ante 8 Boss (0-23) | 7.5 S2, 8.6 |
| Power at min(+0.5, F4) within 16 active Mac hours | 7.6; the departures (council region to 30 h, budget fill) with reasons |
| Archive replay identity on a sample of the new control route | 7.2 control rerun |
| Treatment prefix identity up to the first DC purchase | 5.3 |
| Full identity on a random sample of screened-out deals, both arms | 7.2 skip check, 8.3 screen check |
| Population weights restored for screened zeros | 5.4, 8.5 |
| Offered deals with an unlisted boss included (purchase cost) | 5.1 (eligibility does not look at the boss) |
| Live logging of offers, skips, tags, redemptions | 3.6 |
| RedeemVoucher on `v_retcon` masked in the DC arm | 3.3 |
| Purchase ante, post-purchase cash, interest, later RR opportunities | 3.6, 7.4 |
| Original and selected Ante 8 boss and the reroll step logged | 3.6 |
| Boss-list diagnostic allows the logged Ante 8 substitution; progression, target, win accounting stay | 6 |
| A Round 30 LHF admission | 10 |
| AO in both arms | 2, 11 (`tests/test_ao_rule.py` scan) |
| Primary of a fresh test: deal-paired win difference; wins by final boss, rerolled games apart | 8.5, 8.7 |
| Honesty 1 (public information only) | 3.1-3.2 read only slot, cash, ownership, the boss shown, the frozen list; F1 lists schedule deals, never drive a decision |
| Honesty 2 (engine path = Lua) | F2 items 1-5 PASS; section 4 tests D3-D4 and the smoke; a mismatch invalidates the stage |
| Honesty 3 (never Retcon) | 3.3 mask and its gate (7.3) |
| Honesty 4 (wins by final boss and arm, rerolled apart; plain statement) | 6, 7.4, 8.7, the wording in 1 and 8.8. The ruling's literal text also has the write-up say the agent's strength against those bosses is unchanged. Sol r2 B5 removed that claim (the $10 purchase can change the board and play before the boss), so v4 states the weights are fixed, shows the boss tables, and attributes the difference to the full rule; both r3 seats accepted this. Entry 69 quotes the ruling as written; the final write-up uses section 8.8 |
| Honesty 5 (owner told before any fresh game) | the thread's reply of 23 Nov 2026 about 06:40 SGT, campaign-log row "owner notice" 2026-11-23T00:02:39Z; a gate before the first Stage B launch: a reminder to the owner is scheduled and sent before the first Stage B game, and logged |

## 1. Question, hypothesis, forecast, what the test estimates

**Question.** When a scripted rule buys Director's Cut and rerolls the Ante 8 Boss away from Violet Vessel, Amber
Acorn and Crimson Heart, do the fixed shop13c finals under LHF2RR78AOa4 win more games?

**Why.** The deal fixes which boss a game would meet at Ante 8 (Round 29 boss list: 6,239 of 6,239 agree). In the
3,000 Round 29 LHF-world games the Ante 8 Boss loss rate is Vessel 0.950, Acorn 0.872, Heart 0.784, Leaf 0.437, Bell
0.379 (f4.json). A reroll draws from the least-used eligible showdown bosses (F2 item 4: an engine probe and a Lua source check); at
Ante 8 that is the other four, and F4 assumes each is equally likely.

**Hypothesis (fixed before data).** DC raises the deal-paired win rate of the three copies on fresh deals, without
lowering blinds beaten before the Ante 8 Boss.

**Forecast (a gross scenario, not a bound).** F4 applies past boss-specific loss rates to the baseline's exposures:
+0.396 points of win rate (in-sample rates), +0.488 (Round 27 rates). 533 of 3,000 games buy, 51 reroll (13 / 13 / 25
per copy); 482 buyers pay $10 and never reroll. F4 ignores what the purchase does to later play; its sign and size are
unknown. The test is sized for F4's gross value (7.6).

**What the test estimates (Sol r1 B5, verbatim).** "The paired test estimates the net effect of scripted voucher
purchases and boss rerolls on these three fixed copies. Rerolls replace a listed boss with another showdown boss. The
before-and-after boss tables describe that mechanism, including gains and losses in games that rerolled and games that
did not. The policy weights are fixed. The test does not estimate improved play against the original boss or isolate
the effect of the reroll from changes caused by the purchase."

## 2. Design

- **Agents:** shop13c_s1-s3 finals (+ov2), full sha256 as `round29_plan.md` section 2 (164f0d2c... / e0a25f7e... /
  68de30e4...), greedy, bound in every receipt.
- **One change:** the DC rule (section 3). R, RR78, AO v1, LH v2, LHF, the network weights and the wrapper masks are
  unchanged, except the Retcon mask (3.3) and the hidden voucher bit (3.4), which are part of the rule.
- **Arms:** control **LHF2RR78AOa4** (byte-identical code path); treatment **LHF2RR78DCAOa4** = LHF2RR78AOa4's ARMS
  entry plus `dc=True` (so `ao=True`, as AGENTS.md "Joker reorder: never drop it" requires).
- **Order:** draft -> council -> freeze (sha256 + commit in a log row; reserve 983000-985999 in the handoff and the
  code) -> build on branch `round30` (section 11) -> code review (fresh Sol, convergence rule) -> minimum tests ->
  smoke (Mac and Linux) -> Stage A (Mac, spent deals) -> stop rules and sizing record -> (council region only: council)
  -> Stage B (Mac, fresh deals) -> verdict -> result council -> write-up and close-out.

## 3. Rule DC (to FREEZE)

### 3.1 Purchase
At the **entry of a shop visit** (the first shop state of a visit, where the recorder writes `visits[].dollars_in`),
the scripted layer redeems Director's Cut through its RedeemVoucher table index, before the network, RR and any other
rule act at that visit, when all hold (one predicate, `dc_rule.qualifies`, used by the treatment and by the checker's
eligibility):
1. the shop's voucher slot holds `v_directors_cut` and its RedeemVoucher index is in the live mask;
2. `dollars - 10 >= 25` (so `dollars_in >= 35`; `bankrupt_at` is 0 on the Red Deck, White Stake);
3. the game does not own Director's Cut.
The first qualifying visit entry over all antes buys; a later visit in the same ante qualifies after an earlier visit
below $35 (as F4). Only visit entry counts. If condition 1's slot and condition 2 hold but the redeem index is not in
the mask, that is an eligibility-gate failure for diagnosis (never silently skipped).

### 3.2 Reroll
At **blind select with the Boss on deck at Ante 8** (`round_resets.ante == 8`, `blind_on_deck == "Boss"`), if the boss
shown (`round_resets.blind_choices.Boss`) is `bl_final_vessel`, `bl_final_acorn` or `bl_final_heart`, the game owns
Director's Cut, `boss_rerolled` is false and `dollars - 10 >= 0`, the scripted layer issues RerollBoss once through
the scripted-only route (section 4). The new boss is whatever the engine draws. No second reroll. Then play continues
as in the control (the network or LH selects the blind). Never at Antes 1-7 (facts_plan.md F3).

### 3.3 Retcon
In the DC arm the RedeemVoucher entries of `v_retcon` are masked out of the network's mask and every scripted rule's
choices (Retcon enters the pool once Director's Cut is redeemed). Each time it was legal is logged as a mask event.
A Retcon redemption fails the DC gate.

### 3.4 The owned-voucher bit (frozen: hidden)
Obs v2 sets one bit per owned voucher (`observation.rs:714-721`, global [90:122]). These finals have seen other
voucher bits set (shop19 AOV redeemed 3,728 vouchers with them), but never Director's Cut's: it is in AOV's
`EXCLUDED` list (`voucher_rule.py:36`). **The DC arm zeroes the Director's Cut bit in the observation the network
reads**, so the network sees the purchase through its effects (cash, later shop slots), not through a never-seen input.
This is part of the frozen treatment. Reason (Opus r1 Q1): an out-of-distribution input at every post-purchase
decision of the 482 buyers that never reroll adds noise and possible harm unrelated to the mechanism. Hiding removes
information and adds none, so honesty condition 1 holds (both seats). Sol r1 preferred the visible bit; it called the
hidden bit an honest design if frozen explicitly, which this section does.
**Diagnostic (log only):** at every network decision after the purchase, the greedy action is also evaluated on a
copy of the observation with the bit set, with the same effective mask, under `isolation_state` (state hash and
generators unchanged, as for the shadow and LH, `rust_scripted_shop.py:1440-1651`), and whether it differs is logged.
It answers F2 item 8 from live post-purchase states in place of recorded ones; its claim is limited to the decisions
visited.

### 3.5 Step accounting of the DC actions
Each accepted DC action (the redemption and the reroll) goes through the live transition the panel stack uses, with
the same recorder hooks and cache invalidation as a normal step; the table, mask and observation are refreshed before
the next action selection. Each counts once in the engine and the recorder, as a **scripted step outside the 600-step
cap, as AOV** (`_max_steps += 1` with `RunWrapper.scripted` set around it, `rust_scripted_shop.py:1883-1932`; the cap
is restored per game, so the exemption cannot leak to the next game in the same worker). **Row invariant (Sol r2 B1,
verbatim):** "For both Round 30 arms, require `steps == engine_steps == agent_steps + rule_swaps + rr_steps + dc_steps`,
with `dc_steps = 0` in control. Keep `rr_steps == rr_rerolls + 2 * rr_swaps` and the AO counter checks. Require
`dc_steps == bought + rerolled` and reconcile each DC step to its recorded action and event. Test the invariant on an
RR78 game with nonzero RR steps, and on a treatment fixture with both RR and DC steps." A refusal changes neither the game state nor
counters or caps. Neither DC action can by itself terminate or truncate the episode (asserted).

### 3.6 Logging (both arms unless stated)
- Every shop visit entry: ante, visit number, pre-action step, `dollars_in`, the voucher in the slot (key, cost), and
  whether its RedeemVoucher index is legal. An executed-action stream with pre-action steps, shop and pack actions
  included. Every skip, tag and redemption with its step and rule label (`DC` for the rule's own steps).
- DC arm: the purchase (step, ante, visit, cash before and after); interest earned at each later cash-out; RR's later
  reroll and buy steps; each Retcon mask event; at the Ante 8 Boss select, the original boss, whether the rule
  rerolled, the step, cash before and after, the engine's returned boss and the selected boss; the obs-bit diagnostic.
- A per-game `dc` block: `bought`, `buy_ante`, `buy_visit`, `rerolled`, `boss_original`, `boss_selected`, `dc_steps`,
  counters that must reconcile with the event rows (checked live and by the checker).

## 4. The scripted-only RerollBoss route (native/)

- Today `native/crates/balatro_native/src/table.rs:33-34, 144-146` drops action types 21 and 22. The build adds one
  native entry that issues RerollBoss **outside the network's table and mask**; the network's table, mask and
  observation schema are byte-identical to today's (golden records at the build head).
- It refuses unless the phase is blind select, the Boss is on deck, and the engine's `can_reroll_boss`
  (`select.rs:132-138`) holds, and it is driven through the transition of 3.5.
- It changes `native/`, so the clean-clone regression runs (AGENTS.md tests rule). shop26 Stage C also plans a
  `native/` change (`step_one_scripted`; `shop26/stageC_prereg.md` section 6): the two changes are sequenced or merged
  before one module build on the Mac, each with the clean-clone regression and golden records at the merged head.
- **Tests (block the smoke):** D1 the route is absent from the network's table, mask and obs schema, and control
  states are byte-identical on a fixed deal list (fixtures use only spent deals 980000-980999 and probe deal 988006,
  never 983000-985999 or 953000-955999); D2 refused at Small or Big on deck, outside blind select, without
  Director's Cut, below $10, and a second time in one ante, each leaving the state hash, counters and caps unchanged;
  D3 on probe deal 988006 the Bell-to-Leaf fixture through the low-level route reproduces Track D's replica and
  `'boss'` stream state (`round30_f2_probe.py`; the production predicate rightly declines Bell, so D3 bypasses it);
  D4 after a production reroll the next blind row carries the new `blind_key` and its normal target, and obs v2's
  blind-effect block (`observation.rs:723-736`) at the next decision matches the new boss; D5 the cap boundary: a DC
  step at step 599 neither truncates nor consumes a cap slot, and the next game in the worker has the normal cap.

## 5. Eligibility, divergence, prefix comparison, zero fill

### 5.1 Purchase-qualified pair
The control game reaches a visit entry where `dc_rule.qualifies` (3.1) holds. Stage B: from the control's live log
(3.6). Stage A: the archive has no slot record, so the slot comes from the F1 no-play list for that (deal, ante),
valid because the archived games skipped no blind and redeemed no voucher (F1 validity 3; the checker asserts both per
game); the cash is the archived `dollars_in`. Eligibility does not look at the boss.

### 5.2 Divergence point
S* = the treatment's DC purchase: its first qualifying visit (ante, visit number) and pre-action step.

### 5.3 Prefix comparison (Sol r1 B2, applied)
- **Purchase gate.** Every pair qualified by 5.1 must, in the treatment, reach the same first qualifying ante and
  visit with the redeem index legal and buy there exactly once; a pair not qualified must never buy. A missed or
  extra purchase fails the gate.
- **Stage B (both arms logged live).** Both arms' first qualifying visit entry and pre-action step agree. Compare every
  executed action before S*, all completed blind rows before it, and scored hand rows through S* (their post-action
  convention); compare every other shared prefix stream with its declared step convention; apply Round 29's RR
  retention normalization (retention fields filled after the cut are stripped).
- **Stage A (archive reference; a comparison of recorded streams).** Split the archived ordered shop and pack stream at
  executed `NextRound` events into visit groups and reconcile the grouping with `row.visits`. Compare the complete
  first `visit - 1` groups with the treatment's; then compare the cut visit's archived ante and cash and its F1
  voucher with the treatment's entry. Compare completed blind, scored hand, hand-event, LH, LHF, AO and RR records on
  their supported cut fields; normalize archive fills under Round 29's rules. Archive comparisons use an explicit schema
  normalization: full comparison on every field the two sources share; the new 3.6 fields, absent from the archive,
  are validated separately. Only a replay supplies per-action
  evidence the archive lacks; the control rerun (7.2) is that replay for its sample.
- **Tests:** a mismatch in an earlier visit of the same ante; a changed RR retention timestamp after the cut; a missed
  purchase; an extra purchase in a non-qualified pair.

### 5.4 Zero fill and weights
A pair that is not purchase-qualified has treatment = control by construction and is filled with difference 0, after
the skip checks (7.2, 8.3) prove the identity on samples. A deal whose F1 list offers no Director's Cut at any ante is
screened out in Stage B and contributes 0 (8.3); its weight is restored in the all-deal report (8.5).

## 6. Boss list, substitutions and accounting

- The no-play boss list stays a diagnostic; the build adds the list for 983000-985999 (and for a second block, 7.6).
- **Substitution, fail-closed.** A rerolled game is a verified substitution only when the DC reroll row, the engine's
  returned boss and the next selected blind row agree on the original and replacement keys, the original equals the
  boss list's Ante 8 entry, and the live target is the selected boss's normal target. A missing or wrong DC event or a
  wrong live target fails the DC gate. An unlogged boss-list disagreement with a valid, reconciled trace stays
  report-only, as in Round 29.
- Kept as gates in both arms: the complete Small/Big/Boss progression from Ante 1, no ante decrease, blinds beaten from
  blind rows equal to the run row, every win has 24, a win ends on the Ante 8 Boss at its normal target.
- **Redemptions and skips (Opus r1 should-fix 1, applied).** A redemption other than DC's own fails the evidence gate
  in a control game, or in a treatment game before S*. In a treatment game after S*, a redemption other than Retcon
  (masked) or a glyph is logged and reported as a post-purchase effect. A glyph redemption or a skip fails the
  accounting gate in either arm, as in Round 29. (The network's own RedeemVoucher count is 0 in 6,000 shop19 games and
  in Round 29's 70,460 visits.)
- Reader list (F2 item 7): `boss_list.py --check` and `agreement`, `round29_check.py boss-list` and its F-fight
  consumers (`first_f_by_boss`, `loss_share`; unchanged, since rerolls are Ante 8 only), the per-boss Ante 8 tables
  (original and selected boss, rerolled games apart), and the live shop valuation (`Valuation.target`,
  `rust_scripted_shop.py:575`, `:769`, `:807`), which at the Ante 8 shops values against the boss shown before the
  reroll.

## 7. Smoke and Stage A (spent deals 980000-980999; descriptive, sizing and stop)

### 7.1 Smoke (Mac and Linux, at the final code, once)
Reference: the archived Round 29 LHF world (control = LHF2RR78AOa4: the played LHF game where Round 29 played one,
else the LH2RR78AOa4 control, equal by Round 29's validated zero fill). The same 24 treatment games on each machine,
ranked by `sha256("r30smoke:<copy>:<deal>")`: per copy the first 3 F4 reroll-qualified pairs, the first 3
purchase-qualified non-reroll pairs, and the first 2 offered but not purchase-qualified pairs. Gates: the 5.3
purchase gate and prefix comparison; the 6 non-qualified pairs equal end to end; Mac and Linux treatment outs equal on
every stream with timing removed; on each real purchase ownership set, slot emptied, a single $10 debit and the
recorded redeem action; on each real reroll a single $10 debit, `boss_rerolled` set, the displayed boss changed, and
D4's checks live; at least one purchase and one reroll per copy, else one predeclared ranked extension (the next 2
reroll-qualified pairs per copy by the same hash), and if still missing, stop for diagnosis; the Retcon mask,
purchase and DC-step checks run as gates whether or not a smoke game meets Retcon; the obs-bit diagnostic logged under
its isolation assert; list finalization and compressed read-back with an empty-copy case (Round 29 section 10
finalization rules, by reference). Measures (repricing only): seconds per game by machine.

### 7.2 Stage A population and check samples
- **Treatment list:** every purchase-qualified pair of 980000-980999 (533 games), recomputed by the checker from the
  archive and the F1 list, committed as `round30/stageA/pairs.tsv`.
- **Control rerun** (archive replay identity on the new control route): per copy, ranking the 1,000 deals by
  `sha256("r30rerunA:<copy>:<deal>")`, take the first 4 purchase-qualified pairs, then the first 4 played-LHF and the
  first 4 fill references excluding keys already selected (36 distinct games); LHF2RR78AOa4 at the build head must
  equal the archive end to end (timing removed; a fill reference compared under Round 29's zero-fill equality rules,
  identity block and arm label excepted).
- **Skip check:** per copy the first 10 non-qualified pairs whose archived game ended at 15+ blinds, by
  `sha256("r30skipA:<copy>:<deal>")` (30 games); the treatment must equal the archive end to end.
- The checker rebuilds every expected key set independently of the lists.

### 7.3 Evidence gates (any failure: INVALID EVIDENCE, no Stage B, diagnosis to the council)
Completeness (the expected (copy, deal, arm) set rebuilt from the pinned archive, the F1 list and the hash rules; each
game once); pins and code binding (Round 29's archive hashes from `readoutB.json`, the build head, full model hashes,
the platform wheel, the `dc_rule` module, recorder and native module digests in every launch and export receipt);
the purchase gate and prefix comparison (5.3) on every played pair; both check samples identical; accounting and
redemption rules (section 6); the `dc` counters and the 3.5 row invariant reconcile; no Retcon redemption; every
reroll a verified substitution (section 6).

### 7.4 Measures (descriptive, computed once when Stage A is complete)
**980000-980999 is one of the two sources from which F3 picked the deadly list, so every win measure below is
in-sample and descriptive. W_A is never cited as evidence for DC and never read in a sizing or council decision.**
- R_c = rerolls per copy; purchases per copy and by ante.
- H_A = per deal the mean over three copies of (treatment - control) blinds beaten before the Ante 8 Boss
  (min(blinds, 23)), zero-filled, mean over 1,000 deals with a 95% interval (1.96 x sd ddof 1 / sqrt(1000)), per copy.
- W_A = the same for wins: mean, interval, wins gained and lost per copy; wins by original and selected Ante 8 boss and
  arm, rerolled games apart.
- s_A = sd (ddof 1) of the per-deal win difference over the 386 offered deals; the distribution of summed copy
  differences (-3 to +3) and the count of non-zero deals.
- Purchase cost: cash at the Ante 8 Boss entry by arm in buyer games; interest lost; RR rerolls and buys after the
  purchase by arm; the share of buyer games whose blinds or win differ.
- Timing: per-game checkpoint `seconds` by sample (treatment, skip check, control rerun) and Stage A's wall factor
  (wall x 12 / summed checkpoint seconds); the obs-bit diagnostic change rate per copy.

### 7.5 Stop rules (valid evidence; every rule that fires is reported; S1, S2 or S3 stops Round 30 before Stage B with a descriptive spent-deal result and the baseline unchanged)
- **S1 Reroll exposure:** any copy with R_c < half its F4 prediction on these deals (13 / 13 / 25, so R_c < 6.5 /
  6.5 / 12.5), or R_c = 0.
- **S2 Harm:** the upper end of H_A's interval below 0.
- **S3 Too costly:** Stage A itself over 4 active Mac hours (the stage stops where it is and is reported as
  incomplete); or the Stage B projection of 7.6 in the stop region; or, in the council region, the council cancels or
  a needed second block fails its check.
- No futility rule on W_A (both seats r1: in-sample, and about 0.18 points of standard error).

### 7.6 Sizing for Stage B (fixed before Stage A data)
- **Target (Sol r1 B1).** g = the unrounded F4 gate in win-rate units (0.003955527); p0 = 1,220 / 3,000, the fresh
  block's offer share; **δ = min(0.005, g) / p0 = 0.009727** per offered deal. N_off is nominal 80% power conditional on
  that effect and the planning sd. The readout reports the all-deal effect this implies at the scheduled share.
- s_plan = 1.10 x s_A (the simulated sd of s_A is about 10% of its value, so 1.10 covers about one standard error).
- **N_sized = ceil(7.85 x s_plan² / δ²)**, rounded up to a multiple of 50, minimum 400. For scale: s_A = 0.081 / 0.091
  / 0.154 gives N_sized = 700 / 850 / 2,400.
- **Hours (Sol r1 B1 and Opus r1 B2).** T(N) = [3·N·c + N·q_buy·t + N·q_skip·u + 6·M(N)·c0] x f / (12 x 3600), where
  c and c0 = the mean per-game checkpoint `seconds` of the archived Mac LHF-world games on offered and on non-offered
  deals of 980000-980999 (scaled up by the control rerun's ratio if the build head is slower); t and u = the Stage A
  means over treatment and skip-check games; q_buy = Stage A treatment games per offered deal (533 / 386 = 1.38);
  q_skip = 0.10 x (Stage A offered non-qualified copy-deals ending at 15+ blinds) / 386; M(N) = the exact count of
  screen-check deals (8.3) for that schedule; f = the larger of 1.42 (Round 29 S5) and Stage A's measured wall factor.
  Every input, its source and the overhead calculation go into the sizing record.
- **Classification on exact M (Sol r3 B1, verbatim; it governs the three regions below).** "Apply the hour thresholds
  to exact M for the scheduled ranges. If the other Stage A stop checks pass and 1,220 < N_sized <= 2,440, complete the
  two-block checks in (ii) at N_off = N_sized before classifying the schedule as council or stop. A provisional M or T
  is for planning only. If the block checks fail or the exact T exceeds 30 hours, stop under S3. Otherwise the council
  confirms that exact schedule or cancels. Keep the amendment and admission requirements below."
- **Launch region:** N_sized <= 1,200 and T(N_sized) <= 16 h. Stage B then plays **N_off = max(N_sized, min(1,200,
  the largest multiple of 50 with T <= 16 h))** (Opus r1 should-fix 5: fixed before Stage A, it adds power at the net
  effect at no cost to validity), after the logged sizing record.
- **Council region:** N_sized <= 2,440 and T(N_sized) <= 30 h (Opus r2's ceiling), outside the launch region. N_off =
  N_sized. The council confirms that exact N_off or cancels; it never picks a smaller N_off. Its brief holds only the
  sizing record (s_A, R_c, c, c0, t, u, q_buy, q_skip, M, f, N_off, T) and the S1-S3 results, never W_A, wins gained or
  lost, or per-boss win tables. (i) N_off <= 1,200: Stage B plays the first N_off offered deals of 983000-985999.
  (ii) N_off > 1,200 (a capacity shortfall): Stage B plays all 1,220 offered deals of 983000-985999, then the first
  N_off - 1,220 offered deals, ascending, of the **second block 953000-955999** (named now, facts_plan.md F1's
  fallback). (Sol r2 B4, verbatim:) "Before approving sizing or launching any Stage B game for a two-block schedule,
  run the Track D check on 953000-955999 on both machines. Require a clean block scan, agreeing F1 engine and replica
  lists, an offer share of at least 25%, and at least N_off - 1,220 offered deals. Commit the reservation, voucher and
  boss lists, and the exact offered and screen-check chunk schedule in a dated amendment. Recompute M and T for that
  schedule at the original N_off. If any check fails, the block is too small, or T exceeds 30 hours, stop under S3."
  The council brief carries the amendment's exact M and T (Opus r3). 953000-955999 is held for Round 30 from the freeze:
  the freeze row names it, the handoff lists it, and the shop26 Stage C thread is told (its facts list it as free).
- **Stop region:** otherwise, classified on the exact M and T (never on a provisional estimate). Round 30 closes with Stage A's descriptive result and the mechanism readout (Ante 8 Boss
  win rate by arm on listed-boss arrivals, rerolled games apart).
- The δ departure: F4 lives on offered deals; δ uses the fresh share p0 (Sol r1), which needs about 11% more deals than
  the spent-share form v1 used (logged here as the reason).

## 8. Stage B: confirmation on fresh deals

### 8.1 Blocks
983000-985999 (Track D: unplayed and unreserved on both machines, 783 hits explained). **Reserved for Round 30 at the
freeze** (handoff and code); a dated freeze-time rescan with the Track D method is logged. 1,220 deals offer Director's
Cut on the F1 list (`voucher_list_983000_985999.tsv`). 953000-955999 only under 7.6 (ii).

### 8.2 Deals played
The first N_off offered deals in ascending order (983000-985999, then 953000-955999 under 7.6 (ii)). Chunks of 50
offered deals, cut from the pinned ordered offered list; a chunk never mixes the two blocks (the last chunk of the
first block may hold fewer than 50). The population scale is computed from the union of the scheduled in-block ranges, never the gap.

### 8.3 Arms and pairs
- **Control** LHF2RR78AOa4 plays all three copies of every scheduled offered deal.
- **Treatment** LHF2RR78DCAOa4 plays every purchase-qualified pair (5.1, from the control's live log), plus a **skip
  check**: non-qualified pairs whose control ended at 15+ blinds with `int(sha256("r30skipB:<copy>:<deal>"), 16) %
  10 == 0`. **Skip gate:** every played offered-but-non-qualified pair must equal its own live control end to end
  (the zero fill of 5.4 depends on it).
- **Screen check:** within each block separately, the screened-out deals from that block's first to its last scheduled
  offered deal (never across the gap between blocks), with `int(sha256("r30screenB:<deal>"), 16) % 40 == 0`, at least 20 deals (every modulo-40 hit is kept; if fewer than 20,
  the remaining in-range screened-out deals with the lowest full hashes are added until 20), played in both arms, all three copies; each assigned to exactly one chunk of its own block (the chunk whose offered range covers it; one between two chunks'
  ranges goes to the earlier chunk; one before the first or after the last goes to the first or last chunk). The
  floor of 20 applies to each scheduled block; a block whose scheduled range holds fewer than 20 screened-out deals
  fails the schedule check before approval and stops Round 30 under S3. Gates: the control's live slot log never shows Director's Cut, no skip, no
  redemption, and the treatment equals the control end to end. Any failure: INVALID EVIDENCE.
- **List check (every played control game):** the live voucher slot at each visit entry equals the F1 list for that
  (deal, ante) while the game has skipped nothing and redeemed nothing. A mismatch fails the evidence gate.

### 8.4 Lists, checker, chunks, gates
As Round 29 section 8: after a chunk's control job, `round30_check.py lists-b` validates it and derives the treatment
list; its sha256 goes into the chunk's manifest row, committed from the Linux notes checkout before the treatment job.
Each chunk runs on one machine for both arms with the pinned build and that machine's pinned wheel, and its receipt is
bound to the control output and the treatment list. Stage A's gates (7.3: completeness, pins, the purchase gate and
prefix comparison, accounting, redemption rules, DC counters, substitutions) apply to every fresh game, plus 8.3's
screen and list checks. The verdict and any panel receipt require every scheduled chunk and screen check to pass.

### 8.5 Primary P_W = LHF2RR78DCAOa4 - LHF2RR78AOa4, wins, deal-paired
Per scheduled offered deal, the mean over three copies of the zero-filled win difference; P_W = the mean over the
N_off offered deals, with 95% half-width 1.96 x sd (ddof 1) / sqrt(N_off). The readout prints the actual sd, the
distribution of summed copy differences (-3 to +3), the count of non-zero deals, and the planned and achieved
half-widths. All-deal report: both interval ends multiplied by the scheduled offer share (offered / all deals in the
scheduled ranges), the screened-out deals entering as 0; the fixed positive factor leaves the verdict unchanged.
**Sensitivity (prespecified, descriptive, outside the verdict):** a Monte Carlo sign-flip randomization test over
offered deals (100,000 sampled sign flips, seed 20261130) of the mean; the normal interval and the power are described as approximations if non-zero deals are
fewer than 100.

### 8.6 Verdict, in this order (strict inequalities)
1. Any gate failure: INVALID EVIDENCE.
2. P_W, its interval, per-copy differences, rerolls per copy and H_B (8.7) are always reported.
3. **HARM** = the upper end of H_B's interval below 0: no promotion whatever P_W says.
4. **HURTS** = the upper end of P_W below 0 (when HARM and HURTS both hold, both labels are reported).
5. **HELPS** = the lower end of P_W above 0, no HARM, and every copy has at least `ceil(0.5 x R_c x N_off / 386)`
   rerolls (R_c from Stage A), frozen in the sizing record. A positive interval without it is INSUFFICIENT EXPOSURE.
   Passing the HARM guard leaves harm on blinds unresolved unless H_B's interval itself excludes it.
6. Otherwise NO MEASURED READING (NMR).

### 8.7 Secondaries (declared now, descriptive)
H_B = the deal-paired difference in blinds beaten before the Ante 8 Boss (same estimator as P_W); mean blinds beaten;
wins gained and lost per copy; **wins by original and selected Ante 8 boss and arm, rerolled games shown separately**,
with gains and losses in games that rerolled and games that did not (honesty condition 4); Ante 8 Boss win rate by arm
on listed-boss arrivals (the mechanism readout); purchase cost measures as 7.4; seconds per game; the obs-bit
diagnostic; the boss-list agreement with verified substitutions; the Obelisk line (standing rule).

### 8.8 Routes (fixed before data)
HELPS: LHF2RR78DCAOa4 becomes the next baseline; a descriptive 300-seed panel row on 100000-100299 (Mac, about 3 h).
(Sol r2 B5, verbatim:) "Use section 1's whole-rule estimate. The rule replaces a listed boss when it rerolls, and the
policy weights stay fixed. Show wins by original and selected boss and by arm. Report paired gains and losses for
rerolled games and games that kept the original boss. Attribute the estimated win difference to the full DC rule."
The report identifies the hidden Director's Cut bit as part of the treatment. HURTS, HARM, or NMR: the
baseline stays LHF2RR78AOa4, and the next lever goes to a choice-of-lever council. INVALID EVIDENCE or INSUFFICIENT
EXPOSURE: no route; diagnosis to the council.
**Deadline (Round 29 section 8, verbatim in substance).** At seven days from the first Stage B launch, if the full
stage is incomplete, report checked counts only and pause further launches. The council may close the stage as
incomplete or approve a dated extension for the original N_off and rules. The readout requires all scheduled pairs and
gates. An invalid or incomplete stage issues no promotion or panel admission.
**No interim looks:** per-chunk checks report validity and counts only, and the Stage B runner's end summary on Round 30
routes prints counts and timing only (pinned, as Round 29; the generic summary reports outcomes).

## 9. Machines, chunks, monitoring
- **Mac first** (owner, 21 Nov: idle and on charge). Before each Mac launch `ssh mac uptime`, no project job running,
  `pmset -g batt` on AC (logged). On battery: ask the owner and start the 5-minute timer; without a yes, move a whole
  unstarted chunk to Linux and log the reassignment. `scripts/machine.py` printed before each launch.
- **Linux:** the smoke's identity partner, the checker, and the fallback by whole chunk. One machine per chunk.
- **Coordination:** the shop26 Stage C thread also wants Mac time; Round 30's windows are posted to it before each stage.
- **Wake:** a heartbeat (T3 scheduled task bound to this thread, about 2 h, armed before the first long unit and
  logged) plus a background until-loop on the marker files.

## 10. Deal permissions (frozen)
| Deals | Arms | Launch flag | Notes |
|---|---|---|---|
| 980000-980999 (smoke and Stage A lists only) | LHF2RR78DCAOa4 (smoke, Stage A, skip lists), LHF2RR78AOa4 (rerun list) | `--round30-production smoke|A` + the committed lists | bypasses the Round 29 Stage B reservation only for those exact games; the Round 30 admission admits LHF2RR78DCAOa4 on every listed pair, not only Round 29's LHF-eligible ones; LHF acts live in it |
| 983000-985999 | LHF2RR78AOa4, LHF2RR78DCAOa4 only | `--round30-production B` + the sizing record + the chunk's lists | reserved for Round 30 at the freeze; every other arm refused |
| 953000-955999 | as 983000-985999 | as above, plus the dated 7.6 (ii) amendment | rejects all play from the freeze until the dated amendment admits the exact Stage B games; CLI and worker guards include both ranges; every Stage B job on a two-block schedule, in either block, requires the amendment's hash |
| 100000-100299 | LHF2RR78DCAOa4 | strict head manifest + the HELPS receipt | only after a logged Stage B HELPS verdict |
| everything else | LHF2RR78DCAOa4 refused | | |
981000-982499 stays reserved for Round 29 and is not used. Route constants `ROUND30_ARMS`, `ROUND30_ROUTE_ARMS` join
`tests/test_ao_rule.py`'s scan. `--round30-production` is mutually exclusive with the other rounds' production flags.
Admission and receipts follow Round 29 section 10 (head manifest, committed list hashes, per-worker arm/copy/deal check,
sizing record bound to the build, chunk receipts, HELPS receipt for the panel); a Stage B job also requires the passed
sizing record in the launch region, or the council's logged confirmation of that exact N_off in the council region.

## 11. Build, review, tests
- **Where:** branch `round30`, a build child (Opus 5.5 high, pstack poteto-mode) in its own worktree; notes and log rows
  from `round30-notes`. Merged by a plain merge after tests.
- **Files:** `native/` (the route, section 4); `scripts/dc_rule.py` (the predicate, purchase, reroll, Retcon mask,
  obs-bit hide and diagnostic, logging; imported only when the arm has `dc`); `scripts/rust_scripted_shop.py` (ARMS
  entry, the hooks, 3.5 accounting, the Round 30 permission checks); `scripts/rust_shop_panel.py` (Round 30 routes);
  `scripts/boss_list.py` (substitutions; lists for 983000-985999); `scripts/finalize_panel.py` (list outputs);
  `scripts/round30_check.py` (gates, lists, sizing, readout, panel check); `tests/test_round30.py`.
- **Baseline integrity (gates before the smoke):** the control's code path byte-identical (no diff to
  `lookahead_hand_rule.py`, `lhf_rule.py`, `rust_baselines.py`, any `V2_SOURCES` file outside the new route; obs v2,
  RR78 and LHF digests equal the recorded ones; golden network states unchanged). The Stage A control rerun proves it
  end to end.
- **Code review:** a fresh Sol reviewer of the build head (read-only), fix rounds by a fresh Opus child, at most three;
  r3 blocks only on a defect that would make a smoke, Stage A or Stage B result wrong.
- **Tests:** `notes/minimum_tests.md`; D1-D5 (section 4); purchase trigger cases (entry only, $34 vs $35, a later visit
  in the same ante, already owned, slot present but index masked); the reroll only at the Ante 8 Boss with a listed
  boss; the Retcon mask; the obs-bit hide and its isolated diagnostic; `dc` counters and the 3.5 invariant; the
  permission table row by row; checker fixtures (5.3 tests, zero fill, a screen failure, a list mismatch, a verified
  substitution vs a wrong DC event, a post-S* redemption reported vs a pre-S* one failing, an empty copy list);
  `tests/test_ao_rule.py` with the new constants.

## 12. Cost, disk, power, risks
- **Cost (Mac, W = 12; f = 1.42 until Stage A measures it):** smoke about 0.1 h per machine; Stage A 599 games at
  about 103-129 worker-seconds (archived LHF-world means: offered controls 103.0, buyers 117.2, non-buyers at 15+ blinds
  129.1; Sol r1), about 2.5 h; Stage B: T(N_off) from 7.6, about 11-16 h in the launch region. Panel 3 h if HELPS.
- **Power, realistically (Opus r1 B1, should-fix 4; the figures below use v1's δ = 0.01025 unless stated).** The power check's scenario M used Round 29's flip rate. The
  nearer precedent, shop19 AOV (same finals, a voucher bought keeping $25), flipped wins at 2.64% of redeeming games
  (1.22 flips per baseline win, against 0.26 for Round 29). Applied to DC's 482 non-reroll buyers: N_sized about 800 /
  950 / 1,450 for flip rates 1.36% / 2.64% / 6.34% (v1's δ; about 11% more at v2's δ), T about 12.8 / 15.2 / 23.1 h. The
  launch region binds at s_A about 0.10, so the council region is a likely outcome. At N sized for δ with the true sd
  equal to s_plan, power is about 56% at a net +0.30 points and about 29% at +0.20 (64% at +0.30 if the true sd is
  s_A). Caveats: AOV's vouchers have effects of their own, games could redeem more than once, and its baseline was AO.
  Sol r1 also noted that the power check's scenario M let a flip go in either direction regardless of the baseline
  outcome; it is an illustration only, and sizing uses the measured s_A.
- **Disk:** about 0.5 MB per game: smoke 0.03 GB, Stage A 0.3 GB, Stage B about 1.5-2.5 GB; job copies about 0.1 GB code
  and 22 MB models each. Close-out per protocol step 7.
- **Risks:** a net effect below the gross F4 (the test may end NMR); divergence noise in buyers (s_A sets N_off); few
  rerolls (S1, the exposure floor); cash-scaling jokers (Bull, Bootstraps) lose $10 of value at the Ante 8 Boss after a
  reroll (reported); the shared `native/` change with shop26 (section 4); Mac availability.

## 13. What this round does not do
No training, no reward term, no change to the network's weights, no reroll before Ante 8, no Retcon, no list beyond
Vessel, Acorn and Heart, no use of the 300-seed panel to pick or tune anything.

## 14. Questions for the council (r3)
1. Are Sol r2 B1 (= Opus r2 N1, the RR step invariant), Sol r2 B4 and Sol r2 B5 resolved by the v3 text (section 16)?
2. Any defect introduced by the v3 changes that would make a smoke, Stage A or Stage B result wrong?
(r2 answers on record: the hidden bit is acceptable as a frozen design, both seats; no $35 oversampling, both seats.)

## 15. Council r1 (23 Nov 2026) and changes in v2
Sol r1 DISAGREE (B1-B5), Opus r1 DISAGREE (B1-B2); both reproduced F4 (+0.3955527), 533 / 51 and 13 / 13 / 25.
- **Sol B1 / Opus B1-B2 (sizing, hours, regions):** δ from the fresh share (7.6); T priced over every game type with
  c, c0, t, u, q_buy, q_skip, M and f = max(1.42, measured); S3 now stops only in the stop region or on a council
  cancel or failed second-block check; the council region split into first-block and capacity-shortfall cases with
  the second block named now and checked by dated amendment before use; the council never sees W_A.
- **Sol B2 (prefix comparison):** 5.3 rewritten: one predicate, the purchase gate, live pre-action steps and an
  executed-action stream for fresh games, and the archive comparison by `NextRound` visit groups; control rerun
  sample without overlaps (7.2).
- **Sol B3 (scripted transition):** 3.5 (live transition, refresh, AOV-style cap exemption, no termination), D3 on the
  low-level route, D5 the cap boundary, smoke assertions on the real purchase and reroll.
- **Sol B4 (permissions and gates for any approved schedule):** 7.6 (ii), 8.2 union scale, 8.3 screen assignment, 8.4
  gates carried, 10's second-block row and guards, the deadline in substance.
- **Sol B5 (claims):** section 1's verbatim wording; F4 described as a gross scenario with no claimed bound or sign;
  8.8 describes the mechanism with the boss tables.
- **Should-fix taken:** Opus 1 (redemption scope), 2 (step accounting), 3 (the voucher-bit fact and isolation), 4
  (realistic power), 5 (budget fill), 6 (honesty 5 citation), 7 (W_A in-sample), 8 (δ logged), 9 (readout prints,
  deadline), 10 (screen floor 20), 11 (boss list for the new block), 13 (s_A noise); Sol: substitutions fail-closed
  with the reader list (6), smoke coverage, one ranked extension, artifact identity and finalizer by reference (7.1,
  7.3), deal-level distribution and sensitivity (8.5), the obs choice frozen with the diagnostic isolated (3.4).
- **Not taken:** Opus 12 (section 14 item 3); Sol Q1 (visible bit), see 3.4.

## 16. Council r2 (23 Nov 2026) and changes in v3
Sol r2 DISAGREE: Sol r1 B1, B2, B3 and Opus r1 B1, B2 resolved; Sol r1 B4 partly and B5 not; new B1 (the row invariant
drops RR78's scripted steps: 200 of 220 B00 games would fail). Opus r2 DISAGREE: all round-1 items resolved except
that its own r1 should-fix 2 formula is the defect, new N1 = the same RR invariant (v2's formula fails 2,356 of 3,000
control and 1,169 of 1,282 LHF archive rows; the corrected one fails none). The thread confirmed the existing gate
(`shop25_check.py:557`) includes `rr_steps`.
- **Sol r2 B1 / Opus r2 N1:** 3.5's invariant replaced by Sol's text verbatim (rr_steps in, the nonexistent aov_steps
  out, dc_steps reconciled, RR and RR+DC fixtures).
- **Sol r2 B4:** 7.6 (ii)'s last sentences replaced by Sol's text verbatim (the second block checked and the whole
  schedule pinned before sizing approval or any Stage B game); section 10 requires the amendment hash for every job on a
  two-block schedule.
- **Sol r2 B5:** 8.8's write-up sentence replaced by Sol's text verbatim (attribute to the full DC rule; no claim that
  play against the listed bosses is unchanged); the report names the hidden bit.
- **Should-fix taken:** Sol r2: the Stage B skip gate stated in 8.3; schema normalization for archive comparisons
  (5.3); the counts-and-timing-only runner summary pinned (8.8); "Monte Carlo" sign flips (8.5); the screen-floor
  extension rule (8.3); the engine draw described as least-used eligible bosses and equal quarters as F4's assumption
  (1); the honesty-5 reminder scheduled before the first Stage B game (0). Opus r2: 1 (too few offered deals stops,
  in Sol's text), 2 (M estimated then recomputed), 3 (screen range per block), 4 (953000-955999 held from the freeze,
  shop26 told), 5 (section 12 labelled with v1's δ).

## 17. Council r3 (23 Nov 2026, last round) and the freeze (v4)
Opus r3 AGREE on v3 (sha256 f28e6a50...): all round-2 items resolved (the RR invariant passes all 3,000 control and
1,282 LHF archive rows, with RR steps in 2,356 and 1,169 of them); no new blocking item. Sol r3 DISAGREE on v3: round-2
items resolved; new B1, a provisional second-block screen count could stop an affordable two-block schedule under S3.
After three rounds the council did not converge, so AGENTS.md (Autonomy) says to take the more conservative option and
log why. **Sol r3 B1's text is applied verbatim** (7.6, as its own bullet ahead of the regions): it is the only open
objection, it keeps every limit (the exact T <= 30 h still gates, the council must still confirm, the block checks must
pass), and it only stops a provisional estimate from closing the round early; Round 29 likewise applied Sol's last
text. Opus r3's AGREE covers v3 (f28e6a50) only. The v4 edits are Sol r3's verbatim text; rules the thread wrote from
Sol r3's and Opus r3's should-fix prose (chunk boundaries, screen-check assignment, the per-block screen floor with an
S3 stop, the exact M in the council brief); and wording (the 7.6 layout, D1's fixture deals, the honesty-4 row). The
per-block floor changes M, so T, and adds a schedule check that can stop Round 30; no seat reviewed that text, which
is the reason it is listed here.
- **Should-fix taken at the freeze:** Sol r3: the screen floor of 20 per scheduled block, with a schedule check before
  approval (8.3); chunk boundaries from the pinned ordered offered list, never mixing blocks, and a fixed assignment rule
  for screen checks between chunk ranges (8.2, 8.3); the second block rejects all play from the freeze until the dated
  amendment (10). Opus r3: 1 (as Sol's), 2 (the council brief carries the amendment's exact M and T, 7.6 (ii)), 3 (the
  DC step counter is its own counter, never added to AO swaps, and a native route outside `env.step` must count steps
  and the cap as a scripted step: 3.5 already requires the live transition and the separate `dc_steps` term), 4 (the
  opening note), 5 (the freeze notice to shop26 confirms both blocks).
- **Freeze-time actions:** the sha256 and commit in a campaign-log row; 983000-985999 reserved and 953000-955999 held in
  the handoff (the code reservation is a build item, section 10); the dated freeze-time rescan of 983000-985999 with
  the Track D method on both machines (8.1), logged before any Round 30 game; shop26 told.
