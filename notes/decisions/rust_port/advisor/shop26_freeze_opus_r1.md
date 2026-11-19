DISAGREE

Opus 5.5 seat, shop26 freeze council round 1, 19 Nov 2026. Read-only review of plan v4
(`notes/decisions/rust_port/shop26_plan.md`) and the Stage B draft pre-registration
(`notes/decisions/rust_port/shop26/stageB_prereg.md`), both at commit 035d337cb. HEAD moved to cc3af6993 (the build
thread's AO2 and estimator commit) during this review; neither document changed between the two commits
(`git diff --stat 035d337cb HEAD`). Code line numbers are from `git show 035d337cb:<path>` unless marked "build".
I did not read the Sol seat's file. Diagnostics: two one-core heredoc scripts over the shop13c and shop19 F AO firing
logs and jackdaw-data `generated.rs` (no files written).

## Short answer

**Question 1.** v4 applies all seven round-3 must-fixes (Sol M1-M6, Fable MF1) in substance, and the should-fixes both
seats sent to the plan or the freeze are either applied or listed in section 9 for the build freeze. One clause of Sol M6
(freeze *how* power is assessed before C1 readouts) is only partly carried. It does not block Stage B, but the Stage C
freeze must settle it. v4 itself introduced no blocking defect.

**Question 2.** The draft is close and mostly buildable. The seed, neutral snapshot, resolver, candidate order, margin,
cluster formula, recorder, control sample and section 13 mapping all check out against the code. Four pins are not
ready to freeze:
1. The protected key list pins copiers on targets that copy nothing.
2. `protect_live` departs from plan 3.2.
3. Which deals the extension and O2 cover is ambiguous.
4. K's choice and executor do not define two cases.

Each needs one line of replacement text. With FM1-FM4 applied I have no open objection.

## Question 1: round-3 items against v4

| Item | Status | Where in v4, and what I checked |
|---|---|---|
| Sol M1 AO2 comparator and protection | CLOSED | plan:75-95. Baseline = the order the AO arm plays; Antes 1-2 = live; AO's decision on non-copier and excluded boards; one resolver; protection before scoring from live or baseline; AO moving off a protected live target keeps live; neutral snapshot; ties keep the baseline; unsupported state uses the protected fallback, logged; compatible targets and contributions logged apart; common-board idle counts. The owner-board fixtures (Mail-In Rebate, Ante 1) are in plan:320-321. Its application in the prereg is FM1/FM2 |
| Sol M2 K eligibility | CLOSED | plan:100-119. One legality and cash test; cash only; Negative direct buy; S/D non-Eternal non-Negative non-copier sales; isolated preflight; offer by sort id; ineligible reason logged; shadow uses the same test; ranking, one trade, no advance after a no-trade; executor asserts; sold class; full-mask labels (plan:169-172); money jokers outside the sale rule; mask lift and forced removals reported |
| Sol M3 Blueprint cohort, fitting bank | CLOSED | plan:122-145, 173-180. Keys; three strata from eligible offers; every eligible game kept; Blueprint-only gates C1; extension at 150 total / 40 per lineage in the fitting range; extension deals feed fitting; probes held out; 1,000-deal sizing; 40 fitting Blueprint trades, 20 full-board pairs, 10 probe paths; probe and failed labels excluded; HOLD |
| Sol M4 meaning of the K contrasts | CLOSED | plan:134-137, 153-166. Both families' K arms; same index trade; V, Kf, Kk-Kf meanings; "none bounds teaching"; coverage first; STOP at V <= 0 with the four breakdowns; "unresolved" wording; per-stratum and actual all-scan |
| Sol M5 C1 gate | CLOSED | plan:219-244. Same reorder; 0.05 at update 195; 0.01 and 10x P at final; all-sale and direct-buy printed; Blueprint acquisitions and live-target entries above P; 30 / 25% resale; endings shown separately; collapse 0.33 pooled; HOLD; the routes (starts, the 100-game exposure floor, agreement checks, OT preferred, O on the same gates) |
| Sol M6 C2 | CLOSED except one clause | plan:261-293. Parent-selected Blueprint-only lists; both arms play them in full; continuation-effect scope; 20% overlap per lineage from P's legal cash-funded opportunity with a pre-exit buy; within-cell variance not estimated from one copy; 80% power path; 24 df; HELPS / HURTS / inconclusive; a harm check only under an amendment; full cohort; panel and ordinary-deal results reported before promotion. **Open clause:** Sol wrote "freeze the smallest conditional gain ... *and how to assess power at that gain*" before C1 readouts. v4 (plan:270-274) fixes only the gain at that time. Text in SF1 |
| Fable MF1 (kept) on Blueprint | CLOSED | plan:226-231 (Blueprint alone, Brainstorm printed only, 30 / 25% / half live-target, extra block 973000-973999 decided by the count), routes plan:235-238 (HOLD, exposure first, then starts), plan:357 (row 10), plan:366 (deals). 973000-973999 is reserved and unseen (`handoff.md:41-42, 135`) |
| Sol SF build-freeze list (5 bullets) | CLOSED as routed | plan:90-91 (search threshold), 307-309 (no step cost, price paid), 335-344 (the freeze list). Prereg section 13 maps each item. Two Sol SF4 items are missing from that table, "train the layer in both reorder arms" and "budget from the smoke workload incl. extension and AO fallback". Both are Stage C or run-thread items (SF6) |
| Fable S1 hidden/Stone; cash only | CLOSED via prereg | v4 still says "guards apply" (plan:102). Prereg:134-139 makes them exit gates and makes cash `game.dollars` only. That matches R (`replacement_rule.py:420-423`) |
| Fable S2 counts | CLOSED | Sol's 40 per lineage *in the fitting range* is stricter than Fable's 50 per lineage. 40 fitting trades in the bank; extension wholly to fitting (plan:404-405 explains the choice) |
| Fable S3 absolute floor | CLOSED | 0.01 (stricter than 0.005); probe minimum of 10 per lineage, otherwise HOLD |
| Fable S4 C2 precision | CLOSED in part | Sol M6's precision screen; "legal cash-funded opportunity" replaces "affordable"; all nine copies play the screen deals (plan:213-216). The power formula is not chosen: SF1 |
| Fable S5 HURTS guard | CLOSED | plan:280-282 |
| Fable S6 probe wording | CLOSED, one new wording defect | plan:175-176 says "never used for ... the selection of ... models or arms". The C1 gate selects the arm on probe states (plan:221-223). SF2 |
| Fable S7 Antes 1-2 | CLOSED | plan:75-76 (live order), plan:125 (flag over Antes 1-8), plan:151-152 (AO fallback limit named) |
| Fable S8 sha256 seed | CLOSED | plan:66-67; prereg:47-51 |
| Fable S9, S11 | Routed to the Stage C freeze | plan:342-344; prereg:323, 327-328 |
| Fable S10 tranche | CLOSED | plan:143-145; prereg:224-226. Sharpen in SF3 |
| Fable S12 owner question | CLOSED | Stated default recorded in `owner_questions.md:28`; v4 no longer cites "owner question 2" |
| Fable S13 | CLOSED or superseded | "both" stratum (Sol M3); common-board idle count (Sol M1) |

**New defects in v4:** none blocking. Wording only: plan:175-176 (SF2), plan:102 "guards apply" (settled by the
prereg), and the Routes paragraph, where "Any combination not listed here" sits in the middle of the list
(plan:237-238). Move it to the end.

## Question 2: the Stage B draft

**Verified as written.**
- (a) Seed. `sha256("shop26|{run.seed}|{game.round}")` gives a 64-bit seed; the draws and the board RNG follow R's
  pattern (`replacement_rule.py:270-274`). `seed_fields.out`: 5,811 of 5,811 exits have round == blinds_done and
  seed == str(deal). Only Antes 4-6 exits of the R arm are covered (SF8).
- (b) Neutral snapshot. Card Sharp reads `played_this_round > 1` (`batch_b.rs:148`). The engine's round start zeroes it
  (`flow.rs:101-102`). `ShopBoard` resets `current_round` (`rust_score.py:997-998`) but passes `hands` through
  (`rust_score.py:1019`; R passes `base["hands"]`, `replacement_rule.py:304`). So zeroing `played_this_round` on the
  copy is the right and sufficient fix. Its `hands_left` leaves out `round_bonus.next_hands` (`flow.rs:97`), as R's
  already does.
- (c) The 76 keys are correct (R 9 + E 22 + U 22 + G 23, `replacement_rule.py:102-137`). The list itself is FM1.
- (d) Resolver. It matches the engine (`mod.rs:299-322`): right neighbour or leftmost, never itself, chains, and the depth
  guard. Candidate order, "none" sorted first, ties to the earlier candidate, and margin
  `mean - 2.33 sd(ddof 1)/sqrt(32) > 0` all agree with plan:86-91. Taking the best-by-mean candidate and then testing
  the margin is the plan's rule.
- (e) K. The engine's BuyCard legality already includes capacity and a credit-inclusive spend test (`legal.rs:140-161`),
  so "row in the base mask *and* `dollars >= cost`" is the right direct test. The sale path is R's preflight
  (`replacement_rule.py:351-370`) with K's own cash, class and Negative tests. R's `ineligible` cannot be reused
  (reserve and `spendable_dollars`, `:334-348`), as the prereg says. Once-per-game firing matches plan:110-112. The
  open cases are FM4.
- (f) Recorder. It runs before every rule, never steps the game, and asserts isolation. Its prefix fields (step index,
  obs, mask, table hashes, state hash, table RNG) are taken at every exit with a copier offered or held, which
  includes K's first eligible exit. The control sample (100 per lineage by sha256 rank, equal events, row and hash) is
  deterministic and stronger than plan:128.
- (g) Order. Scan, union, AO2 union and controls, then the extension decision from counts, then O2, then the tranche,
  then the K arms. This puts the extension before any contrast and O2 before the K arms (plan:140-145, 148-152). FM3
  pins the deal scope.
- (h) Interval. `SE^2 = G/(G-1) * sum_g (sum_i (d_i - dbar))^2 / N^2` with `t(G-1)` is the standard cluster-robust
  variance of a mean (CR1 with K = 1). It clusters the up to 3 lineage pairs of each deal. Correct.
- (i) Tests. They cover plan 9's list and add the seed determinism, Credit Card, Kk lift and control identity tests.
  The Linux-only deviation is acceptable (AGENTS.md: both machines give the same numbers) with its own log row (SF7).
  The label recorder has no fixture (SF5).
- (j) Section 13. Every plan-9 item is mapped. The deferrals to the Stage C freeze (teacher batches, health windows,
  probe checkpoint, P instrumentation, C1 seeds, lane script) are all things Stage B does not use. Stage B needs the
  coverage floors frozen now, and they are (plan:177-180).

## MUST-FIX (block the Stage B freeze)

### FM1. Protect only targets a copier can actually copy (prereg section 3, "Protection")
**Evidence.**
- Of the 76 protected keys, 22 are `blueprint_compat` false (`count_protected.out`: R 6/9, E 10/22, U 15/22 compat).
- The prereg's own resolver counts a copier on such a target as **idle** (prereg:76-77). The engine agrees for the
  cases seen: end-of-round effects are not copied (`mod.rs:325-327`).
- My recount of the same logs: among AO's moves of a copier off a "protected" live target, 5 of 16 (shop13c: Egg 1,
  Credit Card 3, Sixth Sense 1) and 5 of 22 (shop19 F: Egg 3, Merry Andy 1, Golden 1) are moves off a non-compat
  target. Non-compat protected live targets: 5 of 133 (shop13c) and 22 of 233 (shop19 F).
- On those boards the draft's `protect_live` undoes AO's move, so AO2 pins a copier that copies nothing. That works
  against the idle-count gate (plan:150) and against plan 3.2's governing clause: protection is for "a target whose
  effect the first-hand scorer cannot value", and a non-compat target has no copied effect at all.
- The build already carries the full 76-key list (build `joker_order_rule.py` `protected_keys`, `PROTECTED_CLASSES`).

**Replacement text** (prereg:80-82):
> The protected keys are the keys of rule R's classes R, E, U and G (`replacement_rule.CLASSES`) that are
> `blueprint_compat` true in jackdaw-data `generated.rs` (54 keys: R 6, E 10, U 15, G 23), the same compat set the
> resolver uses. The list is frozen by its sha256 in `config_v2()`. A copier on a non-compat target is idle and is
> not protected.

### FM2. `protect_live` must play the live order, as plan 3.2 says (prereg:83-85)
- Plan 3.2 step 2 (plan:84-85) and Sol M1 both say: "If AO itself would move a copier off a protected live target,
  AO2 keeps the live order on that board."
- The draft replaces the baseline with the live order and then still scores candidates. The build does the same
  (build `decide_v2`: `if protect_live: base, base_a = list(sids), live_a`, then candidates are scored).
- The prereg says the plan wins on a conflict (prereg:7-8), so the frozen text would contradict itself.

**Replacement text:**
> If AO's baseline moves a copier off a protected live target, AO2 plays the live order on that board. No candidate
> is scored, and the row is logged with `protect_live = 1` and `chosen = live`.

(A council that prefers the draft's search must instead record it as a dated amendment row against plan 3.2. My
recommendation is the plan text: it is the conservative option, and it touches about 2% of copier firings.)

### FM3. Fix which deals the extension rule, O2 and the later contrasts read (prereg:217-223)
- "(plus the extension)" in the extension rule is circular: the decision is taken before the extension exists.
- "Either family" governs the 150 clause but not the 40 clause.
- The draft never says whether O2's 150-game floor, its interval and the idle counts include the extension block.

**Replacement text for steps 4-5:**
> 4. **Extension decision,** from counts alone and before any contrast is opened. The block 927000-929999 is scanned
> and replayed in the same way (union, AO2, controls chosen by the same rule) if, in either family, the three lineages
> together have fewer than 150 Blueprint-only eligible games in 922000-926999, or any lineage has fewer than 40
> Blueprint-only eligible games in 922000-925499.
> 5. **O2 and the reorder choice** on every deal played by this point (922000-926999, plus 927000-929999 if the
> extension was taken). The idle counts use the same deals. Every later contrast and gate uses the same deal set.

### FM4. K's choice with partial scoring failure, and the direct-buy asserts (prereg:153-163)
- "If every scoring fails" leaves undefined what happens when some candidate scorings fail.
- The executor asserts "dollars equal the preflight's" and "joker list equals the preflight's", but the direct path
  (prereg:142-143) runs no preflight.

**Replacement text:**
> A feasible trade whose post-trade board cannot be scored is dropped from the ranking and counted
> (`k_scorer_fail`). If none remains, K logs `no_trade_unsupported`, does not trade, and is spent. A direct buy also
> runs the isolated preflight (BuyCard only, offer by sort id) before execution; its post-trade dict supplies the
> asserted dollars (`dollars - cost`) and joker list for both paths.

## SHOULD-FIX

- **SF1 (Stage C freeze, before any C1 readout).** Sol M6's open clause. Add to plan 6 / the Stage C freeze:
  > Before any C1 readout, the council freezes the power method: the formula, the conservative range for
  > training-copy sd, and how C1's deal variability enters.

  Fable S4's formula is one candidate: copy-mean sd = sqrt(s_copy^2 + r^2/n), 15 against 15 at t(24). Add it to
  prereg section 13 as a Stage C item, with readout 5's "by copier" (Blueprint exposure for the routes, plan:217-218,
  239).
- **SF2 (plan 3.6 wording).** Replace "or the selection of labels, models or arms" (plan:175-176) with:
  > or the choice of labels, checkpoints or tuning. They are the held-out states the C1 gate is read on.
- **SF3 (tranche).** Add to prereg:224-226:
  > The tranche's mean paired difference is neither computed nor logged; only counts and the sd are.
- **SF4 (G rationale).** Keeping class G protected is defensible, but the stated reason is wrong (prereg:87-89). The
  copier copies the target's *current* main effect, and a growth joker's main effect grows during the blind (Green
  Joker +1 Mult per hand, `batch_b.rs:443-450`). The first-hand score therefore undervalues it. Say so.
- **SF5 (tests).** Add a label-recorder fixture: full-mask legality, sort ids matched, and a deterministic bank sha256
  on a sale-funded and a direct trade. The 10-deal smoke will almost never trade. Add one resolver fixture for a chain
  and a loop (`[Brainstorm, Blueprint, X]`, `[Blueprint, Brainstorm]`), checked against the engine's scored effect.
- **SF6 (shop26_check / logs).**
  - Assert that Kk and Kf execute the same trade (sold and bought sort ids, post-trade state hash).
  - Log the post-trade order K ranked with, and assert that the reorder then plays that order at the same exit.
  - Add plan 8's "blinds from blind rows match runs.csv" to prereg section 9.
  - Add Sol SF4's two missing rows to the section 13 table.
- **SF7 (machines).** Run the Linux tests under `taskset -c 0` and `nice` while shop25 runs, and say so in the
  deviation row.
- **SF8 (seed field).** The recorder logs `game.round` against `blinds_done` at every exit. Mismatches are counted, not
  fatal: the seed is defined on `game.round` either way, and the Round 24 fact covers Antes 4-6 only.
- **SF9 (AO2 guards).**
  - Pin AO2's behaviour on a face-down joker in Antes 1-2. AO raises there in Antes 3-8 (`joker_order_rule.py:365`).
    Recommend: no move, logged `facedown`.
  - Pin that the protected targets are read after any `protect_live` replacement. The build already does this.
- **SF10 (attribution, logging only).** Removing a copier from the list (prereg:117-119, build `contrib`) changes the
  joker count (Abstract Joker, Stencil) and can change Brainstorm's leftmost target. Compute the counterfactual with
  that copier's dict set `debuff: true` in place. Otherwise, label `contrib` approximate.

## What I did not verify

- That `public_view.public_key` captures every field the scorer reads. Stable-sort ties among equal keys keep the
  hidden deck order, so a gap would let hidden order leak. R's earlier test 2 is the evidence.
- Engine parity for non-compat jokers other than the ten protected live targets in the logs. Some non-compat key may
  still be copied by the engine, because the engine never reads the flag.
- The cost figures (15 worker-s per AO game, `handoff.md:137-138`) and AO2's per-firing cost at up to 720 orderings
  and 20+ candidates. The smoke measures them.
- `facts.md` beyond the lines cited (I grepped it); the buy-probability rebuild route (only its existence:
  `buy_probability.py:77-79`); and the build commit cc3af6993 beyond `decide_v2`, which I read only to confirm FM1 and FM2.
