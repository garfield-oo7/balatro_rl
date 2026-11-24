# Round 32 plan: the shop-records facts pass (v1, DRAFT for the plan council)

Pre-registration for Round 32 (campaign protocol step 2). It starts from the council's agreed text,
`round32/lever_decision.md` items 1-12, which binds this plan wherever the two differ. Phase 0 facts:
`round32/facts/phase0_code.md`, `round32/facts/phase0_data.md` (script `phase0_joins.py`, output `phase0_joins.out`),
and two probes in `round32/facts/` (`ao_bare.py`, `rr_intermediate.py`). Campaign log:
`notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.

## 0. Summary

Round 32 replays the baseline **LHF2RR78AOa4** (the three shop13c finals, obs v2, greedy, AO v1, engine pinned) on
**1,655 spent games** (599 deals of 980000-980999) and records every shop and pack decision: shelves, pack contents,
cash, board, deck, hand levels, the action, and a decision-state artifact. Nothing new acts in the games. Identity
checks come first. Phase 1 counts, for **26 frozen candidate rules** (13 classes x 2 ante windows, section 4), where
each rule could have acted and the baseline did not, and which later losses lie within reach. Phase 2 estimates a
capped same-state effect only for rules that pass the Phase 1 exposure ceiling. Each rule ends **passes**, **failed**
or **unresolved** with a reason (section 7). The output is a rule table for the next lever council. It is facts, not
a verdict.

| Stage | What | Machine | Cap |
|---|---|---|---|
| Build | capture, admission, identity tooling, lists, rules, tests; fresh Sol code review | Linux | no games |
| I | identity: 30 on/off pairs (Linux, then Mac); archive replay of every Phase 1 game as it lands | Linux, Mac | inside Phase 1's cap |
| Phase 1 | capture 1,655 games in the frozen order; rule counts and the Phase 1 gate | Mac (Linux fallback) | 6 active Mac h or 22 Linux h; 1 GB |
| Phase 2 | capped same-state estimate for rules passing the Phase 1 gate | Mac | 6 active Mac h; 1 GB |

## 1. Question and hypothesis

**Question.** Which shop and economy decisions could the baseline have made differently, often enough and with enough
effect on reaching and clearing the blinds it lost, to be worth a spent-deal pilot?

**Hypothesis.** The baseline's shop leaves value on the shelf in a few decision classes: hand levels (Planets,
Celestial packs), deck fixing (Tarots, Arcana, Standard and Spectral packs), vouchers (never redeemed in 3,000
archived games although legal whenever affordable, `phase0_code.md` G3), and cash management (the interest line). If a
class is real, its frozen rule qualifies in all three copies on at least 10 deals with an exposure ceiling of at least
0.363 win-rate points, and its Phase 2 same-state effect keeps that above the floor. If no rule passes, the shop
lever moves elsewhere (a learned shop, or training), and the table says why each rule failed or stayed unresolved.

**How it moves the project.** The win rate is about 3%. The next lever council gets ranked, costed shop rules with
measured exposure and effect instead of guesses (item 12).

## 2. Definitions

- **Copy**: one of the three shop13c finals, s1, s2, s3 (sha256 164f0d2c..., e0a25f7e..., 68de30e4...,
  `scripts/shop20_check.py:80-82`). **Deal**: a game seed. **Copy-deal**: one game.
- **The world**: the Round 29 LHF2RR78AOa4 world on 980000-980999, 3,000 games, 105 wins
  (`round30_check.world()`). A game's **source type** is *played treatment* (Round 29 played LHF2RR78AOa4) or *control
  fill* (the LH2RR78AOa4 control game, Round 29's validated zero fill).
- **Cell**: (ante, Small / Big / Boss). A game's **loss cell** is the cell of the blind it lost.
- **Next blind**: every decision is keyed to the next blind actually played (item 3). A decision's "ante" is that
  blind's ante; the shop after the Ante 4 Boss is an Ante 5 decision.
- **Decision point**: (a) every state at which the network acts in the `shop` or `pack_opening` phase, before its
  action; (b) every **RR78 post-reroll shelf** (the state after each RR78 reroll, before R's next check); (c) the
  **post-scripted exit**: the state after RR78 and AO have finished, before NextRound executes. Kind (b) points serve
  the purchase rules only. 6,416 of the 14,973 RR78 rerolls in the sample are followed by another reroll in the same
  firing (`facts/rr_intermediate.py`); without kind (b) their shelves would carry zero exposure.
- **Offer instance**: one card or pack on a shelf, identified by its engine `sort_id`. Its **fate** is bought, rerolled
  away (by the network or by RR78), or left at exit, joined across steps by `sort_id`.
- **Public state** (scorer inputs): the board in order with editions, stickers and counters; consumables; vouchers
  owned; hand levels and play counts; cash, interest cap, reroll price; the shelf; an opened pack's contents; the
  public card pool (deck, hand and discard as an unordered multiset, Round 24's `pillar_pool`); ante, blind, the
  current boss; tags. The per-round targets of The Idol, Mail-In Rebate, Ancient Joker and Castle count as public only
  while that joker is on the board (question Q5).
- **Hidden state** (never a scorer input): the RNG streams, the deck order, unopened pack contents, future shelves,
  the per-round targets when the joker is not held, and the pool flags unless the council rules otherwise (Q5).
- **Continuation inputs**: the public state plus an analysis RNG seed. Phase 2 builds each continuation with
  `Game.from_dict` on the public state with the deck replaced by the public pool and the RNG by `fresh_rng(seed)`
  (Round 24's `sanitize`, `scripts/round24_clear.py:46-53`). Everything the fresh RNG generates later (draws, shelves,
  pack contents, bosses not yet shown) is deal-independent.

## 3. Phase 1 capture

### 3.1 Games, order, weights
- The frozen list is `round32/lists/sample.tsv` (sha256 42037e3a5220b0973cdb30e94391b2c9752680675408c9c681910a7debd5f41a):
  every copy on the 500 deals with the smallest SHA-256 of `round32-shop-records-v1:<deal>`, plus every other
  copy-deal whose world game reached the Ante 8 Boss. 1,655 games on 599 deals (544 / 542 / 569); 341 Ante 8 Boss
  arrivals (105 won, 236 lost; 186 inside the 500 deals). Each row binds its archive checkpoint file and that file's
  sha256 (474 files, each equal to `archive/round29/sha256.txt`). `phase0_joins.py` rebuilds it byte for byte.
- **Run order** (item 10): rows 1-341 are the Ante 8 Boss arrivals (hash order of their deal, s1-s3 within a deal),
  then rows 342-1,655, the other games of the 500 deals in hash order. A capped stop accepts the longest prefix of
  complete deals in the second part.
- **Weights** (item 2): Ante 8 Boss arrivals 1, every other game 2; totals divided by the known 3,000 (the weights sum
  to 2,969). On an accepted prefix of k complete deals with the full arrival census, each non-arrival game carries
  1,000 / k. The ratio-calibrated 2.0236 is a sensitivity. Intervals resample deals with their copies together (2,000
  bootstrap draws, seed 32).

### 3.2 Records
Beside the existing streams (`events` with `step`, `hand_events`, `blinds`, `hands`, `game_end`, `ao_log`, `lh_log`,
`lhf_exec`, `rr_log`, `rr_track`, the row) and the per-step `trace` (step, action, post-step engine hash, covering every
RR78, R and AO helper step, `phase0_code.md` G1), the capture adds a **post-reset hash** and:
1. **Decision rows**, one per decision point: copy, deal, step, visit, phase, point kind, ante and cell of the next
   blind, cash, interest cap and the interest the cash would earn, reroll price and free rerolls, joker and consumable
   slots used and free, the shelf (per offer: `sort_id`, key, set, cost, edition, stickers), the opened pack (kind,
   contents, picks left), the action taken (table index, type, entity, cards, rule label), and the mask class of each
   table entry (section 3.3).
2. **Shelf rows** at visit entry, after every reroll (network and RR78), at the network's proposed exit and at the
   post-scripted exit.
3. **R rows**: every pair of every R check (`q_fired.evals[k].pairs` after `fire_rr` returns, arrays dropped) and the
   ineligible counts; RR78's stop reason per firing; AO's reason and swaps per firing.
4. **Decision-state artifact** `round32-state-v1`, one record per decision point, keyed by (copy, deal, step, point
   kind). Two parts in separate files: **public** (section 2) and **hidden** (RNG, deck order, hidden fields). Within a
   game, a part equal to the previous record's (pool, hand levels, board, consumables) is stored once by content hash.
   The scorer loader reads the public part only and refuses a record without its public-part hash.
5. **Offer fates**: for every offer instance, the decision points where it was on the shelf, the cash at each, and its
   fate.

No valuation or simulator call runs during capture (item 4). The recorder takes the table and the masks the loop and
the helpers already hold (the loop's `rw.action_table`, `inner.last_mask`, the base mask and the network mask `m`) and
otherwise only the `&self` reads measured neutral in `phase0_code.md` C2; it never calls `action_table`,
`observation`, `Game.check` or `preview_play`.

### 3.3 Mask classes (from reads only)
For each table entry and each engine-legal action at a decision point: **engine-illegal** (off in
`last_mask.type_mask` or `entity_masks`); **engine-legal, absent from the table** (types 21 and 22, sells at
`round_eval`, subsampled combos); **in the table, wrapper-masked** (base mask True, network mask False); **rule-excluded**
(R's `inel_*` classes, RR78 stops). The build tests each class on a fixture shop (`phase0_code.md` C3). Known from Phase
0: RedeemVoucher is in the table and legal whenever affordable and was never chosen (G3). A card-targeting Tarot gets
table entries only where a hand exists (a blind, or an opened Arcana or Spectral pack), not in the shop (inferred from
`scripts/compat_env.py:309-321`; the build confirms it).

### 3.4 Descriptive readouts (items 2, 3, 7)
Reported for the 1,500-game sample (rates) and the exact Ante 8 Boss census, by copy and by next-blind ante 2-8, with
the named cells (Ante 5 Big and Boss, 6 Big and Boss, 7 Big and Boss, 8 Boss) and clears and wins as comparisons:
offers seen and their fates by set and pack kind; cash and interest at each point kind; reroll spending (network and
RR78) and what each reroll's new shelf held; pack contents and picks; voucher offers; the mask classes seen; R's per-exit
headroom (pairs, passing pairs, best pair) as the joker-trade report (item 7).

## 4. Candidate rules (frozen with this plan, before any Phase 1 data)

A **candidate rule** is a class (below) restricted to one **window**: **mid** (next blind in Antes 4-6) or **late**
(Antes 7-8). Phase 0's bound (`phase0_data.md` D6): a rule whose first action falls at Antes 1-3 cannot reach the
floor within its horizon even with perfect saves (0.10 / 0.15 / 0.23 points). The Ante 8 Boss holds 7.87 of the 12.49
ceiling points and is within reach only of a first action at an Ante 7 or 8 decision. We expect a mid-window rule to
act first early in its window in many games, which would put the Ante 8 Boss out of its reach; for offer-driven rules
this is an expectation, not a measurement. The two windows of one class are separate rows and are not additive (a game
can qualify in both); Q1 asks the council whether item 12's "one row per class" allows this.

**Qualifying decision.** A rule *qualifies* at a decision point when its trigger holds there **and the baseline did not
take the rule's action**:
- purchase rules (K1, K2, K4, K5, K7, K9, K11, K13): the offer instance named by the trigger left the shelf unbought
  (rerolled away or left at exit); the qualifying point is the last decision point at which that instance was on the
  shelf and the trigger held;
- opened-pack rules (K3, K6, K8, K10): the baseline's pick (or skip) differed from the rule's; the qualifying point is
  that pack decision;
- the restraint rule (K12): the baseline's own step.

A game's **first actionable decision** for a rule is its earliest qualifying decision in the window. **Appears in a
copy** means the copy has a qualifying decision (the trigger held and the baseline did not act), not that the baseline
acted.

**Shared terms.** *Top hand* T*: the hand type with the most `played` in the public hand table, ties by higher level,
then the engine's hand order. *Affordable*: cost <= cash. *Free consumable slot*: consumables held < slots. *U_T* (Tarot
targets): cards of T*'s most common rank (for rank-changing or enhancing Tarots) or suit (for suit Tarots); Hanged Man
destroys the lowest-rank cards outside T*'s ranks; Death copies the highest card of that rank onto the lowest.

| # | Class (item 7 order) | Trigger (public predicates at a decision point) | Action | Pick / use rule (Phase 2 may fill execution details that keep the trigger) |
|---|---|---|---|---|
| K1 | Top-hand Planet | shelf holds the Planet of T*, affordable, free consumable slot | buy it | use it at once |
| K2 | Celestial pack, left | shelf holds a Celestial pack, affordable | open it | pick the Planet of T* if offered, else the Planet of the highest-level hand; use at once |
| K3 | Celestial pick, opened | an opened Celestial pack holds the Planet of T* | pick it | use at once |
| K4 | Deck-fixing Tarot | shelf holds a Tarot in L_T, affordable, free consumable slot | buy it | hold; use at the first hand of the next blind on U_T |
| K5 | Arcana pack, left | shelf holds an Arcana pack, affordable | open it | pick the first L_T Tarot in list order, use on U_T; else skip |
| K6 | Arcana pick, opened | an opened Arcana pack holds an L_T Tarot | pick it | use on U_T |
| K7 | Standard pack, left | shelf holds a Standard pack, affordable | open it | pick an enhanced, sealed or edition card whose rank or suit fits T*; else skip |
| K8 | Standard pick, opened | an opened Standard pack holds such a card | pick it | as K7 |
| K9 | Spectral pack, left | shelf holds a Spectral pack, affordable | open it | pick by L_S in order, targets per U_T; else skip |
| K10 | Spectral pick, opened | an opened Spectral pack holds an L_S card | pick it | as K9 |
| K11 | Voucher | shelf holds a voucher, cost <= cash - 25 | redeem it | none |
| K12 | Interest keep | the baseline's network Reroll or BuyCard takes cash from >= 25 to < 25 | do not take it; exit instead | none |
| K13 | Free-slot joker | a joker slot is free and an affordable joker is on the shelf | buy the joker R's estimator ranks first | none (AO v1 orders it) |

- L_T = Magician, Empress, Hierophant, Lovers, Chariot, Justice, Strength, Hanged Man, Death, Devil, Tower, Star, Moon,
  Sun, World (the card-targeting Tarots that change rank, suit or enhancement).
- L_S, in order: Black Hole, Familiar, Grim, Incantation, Talisman, Deja Vu, Trance, Medium, Cryptid, Aura. Never Ankh,
  Hex, Wraith, Immolate, Ectoplasm, Ouija or Sigil.
- Joker trades on a full board are **reported** against R's per-exit headroom (section 3.4), not a candidate rule.

For a pack the baseline left unopened (K2, K5, K7, K9), the contents are unobserved and are not a scorer input:
Phase 2 opens the pack inside the sanitized continuation, so the analysis RNG draws its contents, deal-independently
(Q3). For an opened pack the contents are observed and public.

## 5. Identity (stage I), before any record is read

- **(a) Archive replay.** Every Phase 1 game's records equal its Round 29 world record on every common field: played
  treatment games against the LHF file with their LHF fields and streams; control fills by the Round 31 comparator
  pattern (LHF summaries absent or zero, no F activity; `scripts/round31_check.py` about line 140). Checked per game as
  it lands; a mismatch stops the pass.
- **(b) On/off at the build head.** The 30 games of `round32/lists/identity30.tsv` (sha256 ae6d7371...; the 10
  lowest-ranked deals, covering every required feature: network buy, network reroll, RR78 reroll without and with a
  trade, pack open and pick, a real AO swap, an Ante 8 loss, a win, both source types). Each is played with capture off
  and on, on Linux, and on the Mac before Mac production. Equal: the post-reset hash, every resolved action and
  post-step engine hash including RR78, R and AO helper steps, and every stream after removing only the pinned timing,
  capture-flag and replay-only fields (a frozen list in the checker).
- **(c) Coverage**, per game: a decision row at every decision point; a shelf row at entry, after every reroll (every
  RR78 reroll has its shelf), at the proposed exit and the post-scripted exit; content rows at every pack decision;
  shelf transitions reconciled for purchases, redemptions, pack opens and picks, rerolls and exits; bought rows equal
  BuyCard events one to one; every artifact record's public part loads and the scorer loader cannot read its hidden part.

## 6. Phase 2: capped same-state estimate (only for rules passing the Phase 1 gate)

**The two arms differ only by the rule's action.** Both start from the sanitized public state at the qualifying
decision point, with the same analysis seed:
- **Treatment**: the rule's action (with its pick/use rule), then the shop rule S32 on the shelf it faces, then exit.
- **Control**: the baseline's action at that point, then S32, then exit. The baseline's action is NextRound when the
  instance was left at exit; one reroll when it was rerolled away (network or RR78), so the control "rerolls and can
  spend its remaining cash" (item 8) through S32 on the new shelf; the baseline's pick or skip for an opened-pack rule;
  the baseline's Reroll or BuyCard for K12.
- RR78's and the network's later steps in that visit are not replayed in either arm: under the fresh RNG their shelves
  do not exist (Q7).

**Continuation policy P32** (named, fixed, public; both arms; from the end of that visit onward):
- **Hands**: Round 24's preview-best-play `policy_step` (`scripts/round24_clear.py:75-93`); no consumable use except
  a Tarot the rule arm holds under its own use rule.
- **Each later shop, rule S32**: cash out; while a joker slot is free, buy the affordable shelf joker in the first shelf
  position; no reroll, pack, voucher, Planet or Tarot; AO v1's order; NextRound. Every blind is selected (no skips).
  S32 spends money, so rules that move cash (K11's economy vouchers, K12) are not zero by construction (Q4).
- **AO v1 on a bare `Game`**: `joker_order_rule.board_ctx`, `classify`, `noop_reason`, `target` and `swap_plan` read the
  public snapshot, and the swaps are engine `SwapJokersLeft` actions. Probe (`facts/ao_bare.py`, 260 sanitized Round 24
  shop-exit states): 254 of 254 reorderable boards reached AO's target order, 6 were no-op boards. If the build cannot
  apply AO v1 in P32, Phase 2 stops and Agam is asked (AGENTS.md: only the owner waives the reorder).

**Credit.** A losing cell is credited only through the estimated change in reaching and clearing that same blind; a
path that ends earlier is a failed reach-and-clear. Horizons: the next Boss and the following ante's Boss. Each target
cell used for credit (Small, Big or Boss) must first pass AUC >= 0.70 on observed boards: the control arm's estimated
reach-and-clear against the archived outcome, over the sampled loss and clear states with that target. A target cell
that fails is outside validated reach.

**Banks and draws.** Bank A (credit) and bank B (direction), D draws per arm each, seeds `round32-p2-<bank>:<draw>`. D
is set after the first 20 states in sampling order are timed: the largest of 256, 128, 64, 32 whose forecast for the
whole sample fits 0.8 x the remaining Phase 2 cap; if 32 does not fit, the state caps shrink in proportion. Logged
before any effect is computed. **Rough price** (inferred): Round 24 spent about 20 Mac core-seconds per exit for one
blind (observed board plus candidate trades, 256 bank-A draws; `round24/results/results.md:15`); P32 runs up to about 6
blinds, 2 arms, 2 banks, so perhaps 100-500 core-seconds per state at D = 256 and 3-14 Mac hours for 1,200 states at 12
workers. D will likely land at 64 or 128.

**Sampling.** At most 600 qualifying loss states and 600 **matched clear states** (games where the same rule qualified,
from the same copy and with the same target cell, that cleared it; winners included) in total. The 600 + 600 are split
equally across passing rules; a rule with fewer states returns the rest equally to the others. Within a rule, strata
are copy x target cell, allocated in proportion to weighted counts with at least min(available, 5) per non-empty
stratum, selected in hash order of `round32-phase2-v1:<rule>:<copy>:<deal>`. Inclusion probability = sampled /
available in the stratum; each state's weight is its Phase 1 design weight over that probability. Every triggered
winner is scored when its rule's clear quota allows; otherwise the unscored triggered winners are reported with a bound
(each counted as lost). `isolation_state` is asserted around every continuation; refusals and missing values are
counted.

## 7. Gates and statuses (item 9)

For each candidate rule, the first actionable decision per game is frozen from Phase 1 records before any effect is
estimated, and that game counts once, against its archived terminal loss cell.
- **Phase 1 gate (exposure ceiling).** The rule appears in all three copies and on at least 10 distinct deals, and
  E_max >= 0.363 win-rate points (0.363029; 10.89 wins per 3,000). E_max = sum over losing cells within reach of
  100 x (N / 3,000) x 1 x conversion; N weighted per section 3.1; conversion is half the archived fraction of that
  cell's clears that went on to win, and 1 at the Ante 8 Boss (`phase0_data.md` D2). In Phase 1 "within reach" means
  within the horizon; Phase 2's AUC check then removes target cells that fail validation. E_max over every later loss
  cell is reported beside it.
- **Plan floor.** E = the same sum with 1 replaced by Phase 2's mean signed paired change in that cell's
  reach-and-clear probability (bank A, weighted per section 6). E >= 0.363, reported undiscounted and at x 0.5, with
  deal-level intervals.
- **Winner risk**, in the same win-rate points: W = 100 x (sum over scored triggered winners of weight x max(0, -change
  in reach-and-clear of the winner's target cell)) / 3,000, plus the bound for unscored triggered winners. The check
  fails when E - W < 0.363. The same quantity over matched non-winner clears (times their cell's conversion) is
  reported.
- **Direction**: bank B's sign of E must match bank A's, else E is not usable.
- **Status (item 9, Sol r3, verbatim):** "A class passes when both gates and the winner-risk check pass. A class fails
  only when adequate coverage establishes that its all-later-loss E_max is below the floor. Every other non-passing
  class is unresolved. Report the specific reason, including recurrence, unvalidated horizon, Phase 2 effect below the
  floor, winner risk, or incomplete coverage. A direct spent-deal pilot on horizon grounds is eligible only when
  exposure outside validated reach could close the remaining gap. If Phase 2 gives a usable E, add at most the ceiling
  from outside validated reach to that E when checking the gap. The winner-risk check still applies. Keep unmeasured
  effects outside validated reach out of the reported E." Here "class" reads as "candidate rule".

## 8. Costs, machines and disk

| Item | Mac | Linux | Source |
|---|---|---|---|
| Phase 1 replay, archive rate | 4.30 h (1.04 h after the 341 arrivals) | 17.59 h | 172,118 worker-s recomputed in `phase0_joins.out` D7; Mac x 1.08 / 12; Linux x 2.70 x 1.09 / 8 (the 1.09 is inherited and unsourced; the identity batch reprices it) |
| Identity on/off (60 games) | about 0.16 h | about 0.65 h | same rates |
| Recorder overhead | under 2% (inferred) | same | `phase0_code.md` C7 |
| Phase 1 forecast | about 4.5 h (cap 6) | about 18.3 h (cap 22) | |
| Phase 2 | set by D (section 6) | not planned | cap 6 Mac h |

- **Reprice** after the identity batch from measured on/off time, bytes and replays; stop at the earlier of the hard
  cap and 1.5 x the new forecast (item 10). If the Linux forecast passes 22 h, Phase 1 runs on the Mac or reports the
  shortfall. No cap rises without a reviewed amendment. A capped outcome is unresolved wherever incomplete coverage
  could change a gate. Extension to the other 500 deals only per item 10.
- **Machines.** The Mac when idle and on charge (AGENTS.md: pmset AC line in a mac-claim row; on battery, ask Agam with
  a 5-minute timer, else Linux), coordinated with the shop26 Stage C thread. Linux runs the on/off batch first.
- **Expected disk use.** Records about 21 KB gzip per game (Round 31 rate with the trace), about 35 MB; decision-state
  artifact 150-480 MB (`phase0_code.md` C7a: 4.6 KB gzip per full state, about 50-65 states per game, plus about 9 RR78
  shelves, within-visit dedup); shelf, R and fate rows about 30 MB (inferred); identity outs under 25 MB; Phase 2
  outputs under 50 MB (inferred). Under 0.6 GB per machine beyond the job copy (cap 1 GB). Job copies per
  `notes/decisions/disk/move_home.md` (Mac APFS clone; Linux worktree). No training, so no checkpoints.
  `scripts/disk_report.py` before and after.

## 9. Stop rules, monitoring, recovery

- An identity mismatch (section 5 a or b) stops the pass; nothing is read. A coverage failure (5 c) stops that field; a
  blocked field never counts as zero exposure. A resume under different capture flags, models or list refuses. An
  `isolation_state` assert stops Phase 2. The Mac on battery pauses its job.
- Every long job is a systemd user unit; outputs resume per game (`--out`). A heartbeat (T3 `schedule_task` bound to
  this thread, about 2 h) is armed before the first long unit and deleted at close.
- Close with "nothing to act on" only when every rule is failed; unresolved rules are published with their reasons
  (item 11).

## 10. Build (pstack poteto-mode), then a fresh Sol code review

Files (`phase0_code.md` C8): `scripts/round32_capture.py` (capture object, rows, the two-part artifact writer);
`scripts/rust_scripted_shop.py` (Round 32 admission for exactly `sample.tsv`'s copy-deals, a `capture=None` parameter
at the C1 hook points, the post-reset hash; no rule-module change); `scripts/rust_shop_panel.py` (Round 32 route
records, side files, resume refusal); `scripts/round32_dispatch.py`; `scripts/round32_check.py` (archive replay, on/off
comparator, coverage); `scripts/round32_rules.py` (section 4's triggers as pure functions of the public state, the
qualifying-decision walk, Phase 1 counts and gates); `tests/test_round32.py`. Minimum tests: the admission refuses
outside the list and the reserved ranges; reads are neutral (`isolation_state` unchanged around every capture call);
on/off identity on one fixture game with an RR78 reroll and an AO swap; coverage; the four mask classes on a fixture
shop; each trigger on hand-made states; `tests/test_ao_rule.py` with the new route constant. Pinned files stay unchanged
(`tests/test_round30.py:147-156`). Phase 2's code (P32, S32, the arms, the AUC) is built after Phase 1, reviewed
before it runs, and frozen against this section.

## 11. Disclosure: what was read before this freeze

From the two Phase 0 notes' "Files read" lists:
- The Round 29 world's records for all 3,000 games (`archive/round29/out`): outcomes, loss cells, shop and pack action
  counts by ante and copy, cash, interest, timing; and RR78's evaluation rows, which name the count of joker offers and
  the best-scored trade at each Ante 4-8 exit (a partial shelf read: joker offers only).
- Round 31's pilot, smoke and shadow records (hand-phase snapshots; no shop shelves).
- Round 30's smoke voucher-slot rows (433 slots, 24 games, 980000 range) for the voucher legality check.
- Round 24's shop-exit snapshots (952000 range; 142 for sizes, 260 for the AO probe), with their shelves.
- Two Phase 0 probes of 6 and 5 engine steps on deal 980000, which read its first shop shelf.
- No shelf, offer or pack content of any Phase 1 game beyond the RR78 joker-offer counts above has been read. No
  rule's exposure has been measured.

## 12. Questions for the plan council

- **Q1 Windows.** Two windows per class (mid Antes 4-6, late 7-8) as separate, non-additive rows, or one window per
  class? Item 12 asks for "one row per class".
- **Q2 Qualifying decision.** Section 4's offer-fate definition (the last point the unbought instance was on the
  shelf, RR78 post-reroll shelves included), and "appears in a copy" meaning the rule qualified, not that the baseline
  acted.
- **Q3 Unopened packs.** Contents drawn by the analysis RNG inside the sanitized continuation, or left-pack rules
  declared unscorable (then unresolved).
- **Q4 Phase 2 policy.** P32 with S32 (buy the first affordable joker while a slot is free; nothing else) and the
  preview-best-play hands; D from the first 20 timed states; the equal split of 600 + 600; winner coverage.
- **Q5 Hidden fields.** The Idol / Mail-In Rebate / Ancient / Castle targets public only while that joker is held; the
  pool flags hidden or public.
- **Q6 Rule texts.** K1-K13's triggers and pick/use rules, L_T, L_S and U_T, and whether a class is missing or should go.
- **Q7 The rest of the visit.** Both arms take their action at the qualifying point, then S32 on the shelf they face,
  then exit; the baseline's later RR78 and network steps in that visit are not replayed. Is that the right construction
  for "the arms differ only by the rule's action"?
