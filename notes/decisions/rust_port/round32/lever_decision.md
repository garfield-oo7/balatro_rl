# Round 32 lever decision: the shop-records facts pass (council r1-r3, 24 Nov 2026)

**Decision.** Round 32 is a spent-deal shop-records facts pass on the baseline LHF2RR78AOa4. It records what every shop
and pack offered, the cash, board, deck and hand levels, and every decision, then ranks shop and economy levers for the
next lever council with a capped same-state estimate. It is facts, not a verdict: nothing new acts in the games.

**How it was decided.** AGENTS.md "Autonomy" (Sol + Opus council, at most 3 rounds, then the more conservative
option). Briefs `round32/lever_brief.md`, `lever_brief_r2.md`, `lever_brief_r3.md`; notes
`advisor/round32_lever_{sol,opus}_r{1,2,3}.md`.
- r1: both seats AGREE on a facts pass, scoped differently; Opus blocking O1-O3 (do not centre on joker offers; the
  light log is not enough; on/off identity first).
- r2: Sol DISAGREE (4, 8, 9), Opus DISAGREE (9 with 8 and 11).
- r3: **Opus AGREE** (five non-blocking sentences); **Sol DISAGREE, blocking item 9 only** (a class that passes the
  Phase 1 ceiling but falls below the plan floor had no status). After 3 rounds the more conservative option is taken:
  **Sol's r3 item 9 replacement, verbatim**, which also covers Opus's r3 point 2. The other r3 points are non-blocking and
  are folded in below: items 3, 8 and 10 (both seats gave the same point) and item 6's ante or state condition in a
  trigger (Opus only; compatible with Sol's r3 'freeze each candidate's trigger and first-action rule').

The pre-registration of Round 32 starts from this text. Items 1-12 are the r3 brief's items with these changes.

## The agreed text

1. **The lever.** A facts pass, no verdict: observe LHF2RR78AOa4 (AO v1; three shop13c finals, obs v2, greedy, engine
   pinned) on spent Round 29 deals, with Round 32's own reviewed LHF admission binding each copy-deal of the frozen
   list. Nothing new acts in the games.
2. **Sample.** Every copy on the 500 deals with the smallest SHA-256 of `round32-shop-records-v1:<deal>`, plus every
   other copy-deal that reached the Ante 8 Boss in the Round 29 world: 1,655 games on 599 deals (544 / 542 / 569; both
   seats reproduced; 186 of the 341 Ante 8 Boss arrivals fall inside the 500-deal sample). Freeze the keyed list and
   archive bindings. Descriptive all-game rates use the 1,500-game sample; Ante 8 Boss counts are exact. Combined
   estimates use design weights (Ante 8 Boss arrivals 1, other sampled games 2; on an accepted prefix of k complete
   deals with the full Ante 8 Boss census, 1,000 / k) and divide by the known 3,000; the ratio-calibrated 2.0236 is a
   sensitivity. Uncertainty resamples by deal with the copies together.
3. **Antes and cells.** Log every shop and pack decision in Antes 1-8; read out Antes 2-8; key each decision to the
   next actual blind. Named readout cells: Ante 5 Big and Boss, Ante 6 Big and Boss, Ante 7 Big and Boss, Ante 8 Boss.
   **Item 9's sums run over every blind cell with losses** (for example Ante 8 Big, 37 losses, and Ante 8 Small, 5),
   not only the named cells.
4. **Records.** Shelves at entry, after every reroll including RR78's, at the network's proposed exit and after the last
   scripted step; pack contents; offer identity and exit reason; cash, sale values, interest cap and paid, reroll price;
   ordered board with editions and counters; deck summary; hand levels; consumables; vouchers; the action and its
   decision point with each scripted rule's stop reason; every R pair; menu information. Plus a versioned,
   deduplicated decision-state artifact keyed to the captured step and offer instance, sufficient to recreate each
   supported comparison offline (public card-level pool, legality and targeting state, continuation inputs; Round 24's
   sanitizer separation of public pool and RNG is the pattern). Never unopened pack contents or live RNG as scorer
   inputs. The illegal / masked / rule-excluded distinction comes from reads only, tested in the build. Unscorable
   classes and reconstruction gaps carry into the gates. No valuation or simulator call during the observation replay.
5. **Identity before any record is read.** (a) Archive replay of every Phase 1 game against its Round 29 world record
   (Round 31 comparator pattern for both source types). (b) On/off at the build head on Linux: 30 pairs in hash order,
   the first game covering each required feature (network buy, network reroll, RR78 reroll without and with a trade,
   pack open and pick, real AO swaps, an Ante 8 loss and a win, both archive source types), filled to 30 in hash order;
   reset, every resolved action and post-step engine hash equal including RR78 and AO helper steps; every stream equal
   after removing only pinned timing, capture-flag and replay-only fields; repeated on the Mac if production runs there.
   (c) Coverage: shelf and pack-content rows at every decision; shelf transitions reconciled for purchases, voucher
   redemptions, pack opens and picks, rerolls (every RR78 reroll has its shelf) and exits; bought rows match BuyCard
   events one to one.
6. **Phase 0.** The joins existing records allow, the mask check, and, frozen before Phase 1 data exist: the eligible
   action classes, each candidate's trigger and first-action rule (Phase 0 may freeze an ante or state condition in
   "when it acts", so a class offered in most shops is not forced to qualify at Ante 1-2), its public predicates, and the
   gates. Record which questions the archive answers and which need the new capture.
7. **Analysis priority.** Deck-building and hand-level classes (Planets, Tarots, Celestial, Arcana, Standard and
   Spectral packs, vouchers) and the reroll economy first; then economy obstacles; joker trades reported against R's
   existing per-exit headroom.
8. **Phase 2 (capped same-state estimate).** For each class passing item 9's Phase 1 gate: one executable action rule
   (its frozen trigger; Phase 2 may fill in execution details that preserve the trigger, and a changed trigger means
   the gate is recomputed before any effect estimate) compared with the actual baseline decision at the same point,
   including downstream scripted behaviour after a network exit proposal. An exit uses no purchase as the control; a
   purchase before a network or RR78 reroll uses a control that rerolls and can spend its remaining cash. Both arms
   continue from the cloned state under one named fixed public policy (including intervening shops), AO v1, the same
   public draw bank, direction verified on an independent bank. A losing cell is credited only when Phase 2 estimates
   reaching and clearing that same blind; a path that ends earlier is a failed reach-and-clear. **A Small or Big blind on
   the way counts as within reach only when the estimator records that blind's reach-and-clear and passes the 0.70 AUC
   check for that target** (Round 24's code plays one blind; the extended continuation and its AUC are Phase 2
   deliverables). At most 600 qualifying loss states and 600 matched clear states, stratified by copy and target cell,
   each weighted by its Phase 1 design weight over its prespecified Phase 2 inclusion probability; winner coverage or a
   bound on unscored winners; first 20 timed; `isolation_state` assert; refusals and missing values counted.
9. **Gates.** Freeze the first actionable decision per game for each candidate before any effect is estimated, and count
   that game once, against its archived terminal loss cell.
   - Phase 1 gate (exposure ceiling): the class appears in all three copies and on at least 10 distinct deals, and
     E_max >= 0.363 win-rate points (0.363029; 10.89 wins per 3,000), E_max = sum over losing cells within the
     estimator's validated reach of 100 x (N / 3,000) x 1 x conversion (N weighted per item 2; conversion half the
     archived fraction of that cell's clears that went on to win, 1 at the Ante 8 Boss).
   - Plan floor: E = the same sum with 1 replaced by Phase 2's mean signed paired change in that cell's reach-and-clear
     probability; E >= 0.363 points, reported undiscounted and at a heavier discount, with deal-level uncertainty and
     every triggered winner the change could weaken.
   - **Status (Sol r3, verbatim):** "A class passes when both gates and the winner-risk check pass. A class fails only
     when adequate coverage establishes that its all-later-loss E_max is below the floor. Every other non-passing class
     is unresolved. Report the specific reason, including recurrence, unvalidated horizon, Phase 2 effect below the
     floor, winner risk, or incomplete coverage. A direct spent-deal pilot on horizon grounds is eligible only when
     exposure outside validated reach could close the remaining gap. If Phase 2 gives a usable E, add at most the
     ceiling from outside validated reach to that E when checking the gap. The winner-risk check still applies. Keep
     unmeasured effects outside validated reach out of the reported E."
10. **Costs and order.** **Capture all 341 Ante 8 Boss arrivals first (about 1.0 Mac hour), then the rest of the 500
    deals in hash order** (the same set of games; a capped stop then keeps the Ante 8 Boss census exact, weights per
    item 2). Phase 1 (identity batch plus capture) at most 6 active Mac hours, or 22 active Linux hours as fallback
    (archive-only projection 4.30 Mac or 17.59 Linux hours before identity and capture overhead); Phase 2 at most 6
    active Mac hours; at most 1 GB of outputs per machine beyond the job copy. Reprice after the identity batch,
    including all identity replays, output growth and recorder overhead; stop at the earlier of the hard limit and
    1.5 x the new forecast. If the Linux forecast passes 22 hours, Phase 1 runs on the Mac or reports the shortfall; no
    cap is raised without a reviewed amendment. A capped outcome is unresolved wherever incomplete coverage could
    change a gate. Extension to the other 500 deals only when a class lands within +/-30% of a gate, by a logged
    amendment written before it runs, priced on its measured workload within 4 active Mac or 15 Linux hours. Mac power
    rule applies.
11. **Stop rules and close.** An identity mismatch stops the pass and nothing is read; a coverage failure stops that
    field; a resume under different capture flags or models refuses; an `isolation_state` assert stops Phase 2. A
    blocked field never counts as zero exposure. Apply item 9's status rule before declaring "nothing to act on", which
    holds only when every class has failed; unresolved classes are published with their reasons.
12. **After.** The next lever council gets one row per class (exposure by copy and cell, E_max within reach and over all
    later cells, Phase 2 effect, E, winners at risk, status and reason, pilot cost) and picks at most one action rule for
    a spent-deal paired pilot with an early harm stop, applying item 9's direct-pilot eligibility. After the pilot
    passes its frozen gates, recheck the deal ledger and shop26 Stage C's reservations; subject to that, a powered fresh
    test draws from 983000-985999 and admits only its frozen list in that lever's reviewed build. The fixed 300-deal
    panel stays the headline.

## What the Round 32 thread does next

Protocol step 1 (pick-up), then step 2: a pre-registration from this text (Phase 0 joins on Linux first, then the
draft, its own Sol + Opus plan council and freeze, with expected disk use), then the build under pstack poteto-mode
(capture, admission, identity tooling), a fresh Sol code review, the identity batch, Phase 1, and Phase 2 only for
classes that pass item 9's Phase 1 gate.
