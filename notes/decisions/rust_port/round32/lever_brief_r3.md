# Round 32 choice-of-lever council: brief round 3, the last (both seats)

Written 24 Nov 2026 by the Round 31 close-out thread. Round 2 (`round32/lever_brief_r2.md`): Sol DISAGREE (blocking 4,
8, 9; `advisor/round32_lever_sol_r2.md`), Opus DISAGREE (blocking 9 with its wording in 8 and 11;
`advisor/round32_lever_opus_r2.md`). Every other item is agreed by both. Below, items 1, 6 and 7 stand as in round 2;
every other item is rewritten from the two round 2 notes, taking both seats' text where they fit and the more
conservative side where they differ. After this round, if the seats still disagree, the coordinator takes the more
conservative option and logs why (AGENTS.md "Autonomy").

Root: `/home/lostcase/.t3/worktrees/balatro_rl/round31-notes`, branch `round31`.

## The text to agree

1. **The lever** (round 2, agreed). A facts pass, no verdict: observe LHF2RR78AOa4 (AO v1; three shop13c finals, obs
   v2, greedy, engine pinned) on spent Round 29 deals, with its own reviewed LHF admission for the frozen copy-deal
   list. Nothing new acts in the games.
2. **Sample.** Every copy on the 500 deals with the smallest SHA-256 of `round32-shop-records-v1:<deal>`, plus every
   other copy-deal that reached the Ante 8 Boss in the Round 29 world: 1,655 games on 599 deals (544 / 542 / 569;
   both seats reproduced). Freeze the keyed list and archive bindings. Descriptive all-game rates use the 1,500-game
   sample; Ante 8 Boss counts are exact. Combined estimates over the 3,000-game world use design weights (Ante 8 Boss
   arrivals 1, every other sampled game 2) and divide totals by the known 3,000; the ratio-calibrated weight (2.0236,
   Opus) is reported as a sensitivity. Uncertainty resamples by deal with the copies together.
3. **Antes and cells.** Log every shop and pack decision in Antes 1-8; read out Antes 2-8. Key each decision to the
   next actual blind (across ante changes and skips). Named loss cells: Ante 5 Big and Boss, Ante 6 Big and Boss, Ante
   7 Big and Boss, Ante 8 Boss, with clears and wins as comparisons.
4. **Records.** Round 2's list (shelves at entry, after every reroll including RR78's, at the network's proposed exit
   and after the last scripted step; pack contents; offer identity and exit reason; cash, sale values, interest cap and
   paid, reroll price; ordered board with editions and counters; deck summary; hand levels; consumables; vouchers; the
   action and its decision point with each scripted rule's stop reason; every R pair; menu information), **plus** a
   versioned, deduplicated decision-state artifact keyed to the captured step and offer instance, sufficient to
   recreate each supported comparison offline: the public card-level pool, legality and targeting state, and the
   continuation inputs a supported estimator needs (Round 24's snapshot and pool rebuild is the pattern). Never unopened
   pack contents or live RNG as scorer inputs; the scorer uses deal-independent draws and public information. The
   engine-illegal / wrapper-masked / rule-excluded distinction comes from reads only, and the build tests that. A class
   that cannot be reconstructed within the capture budget is recorded as unscorable and its missing coverage carries
   into the gates. No valuation or simulator call during the observation replay.
5. **Identity before any record is read.** (a) Archive replay of every Phase 1 game against its Round 29 world record
   (played pairs against the LHF file with their LHF fields and streams; control fills by the Round 31 archive
   comparator pattern: LHF summaries absent or zero, no F activity). (b) On/off at the build head on Linux: 30 pairs
   chosen in hash order, taking the first game that covers each required feature (network buy, network reroll, RR78
   reroll without and with a trade, pack open and pick, real AO swaps, an Ante 8 loss and a win, both archive source
   types), then filling to 30 in hash order; reset, every resolved action and post-step engine hash equal, including
   RR78 and AO helper steps; every stream equal after removing only pinned timing, capture-flag and replay-only fields;
   repeated on the Mac if production runs there. (c) Coverage: shelf rows at every shop decision, content rows at every
   pack decision, shelf transitions reconciled for purchases, voucher redemptions, pack opens and picks, rerolls
   (every RR78 reroll has its shelf) and exits, and bought rows match BuyCard events one to one.
6. **Phase 0** (round 2, agreed). The joins existing records allow, the mask check, and the eligible action classes,
   public predicates and gates frozen before Phase 1 data exist.
7. **Analysis priority** (round 2, agreed). Deck-building and hand-level classes (Planets, Tarots, Celestial, Arcana,
   Standard and Spectral packs, vouchers) and the reroll economy first; then economy obstacles; joker trades reported
   against R's existing per-exit headroom.
8. **Phase 2 (capped same-state estimate).** For each class that passes item 9's Phase 1 gate, freeze one executable
   action rule (when it acts, which offer it takes, how it uses a card or picks from a pack) and compare it with the
   baseline decision at the same point. An exit uses no purchase as the control; a purchase before a network or RR78
   reroll uses a control that rerolls and can spend its remaining cash, so the displaced action is in the comparison.
   Both arms continue from the cloned state under one named fixed public policy, including the shops between the
   decision and the credited blind (the pre-registration names it), with AO v1, the same public draw bank, and the
   direction verified on an independent bank. A losing cell is credited only when Phase 2 estimates reaching and
   clearing that same blind from the qualifying decision; a path that ends earlier counts as a failed reach-and-clear.
   The next boss and the following ante's boss are the horizons the estimator models; each horizon used for credit
   must first reach AUC 0.70 on observed boards (AUC ranks observed clears over losses; it does not validate the
   effect of a changed choice). At most 600 qualifying loss states and 600 matched clear states in total, stratified
   by copy and target cell, with winner coverage or a bound on unscored winners; the first 20 timed; the
   `isolation_state` assert kept; simulator refusals and unsupported or missing values counted.
9. **Gates.** For each candidate action rule, freeze the first actionable decision per game before any effect is
   estimated, and count that game once, against its archived terminal loss cell.
   - **Phase 1 gate (exposure ceiling):** the class appears in all three copies and on at least 10 distinct deals, and
     E_max >= **0.363 win-rate points**, where E_max = sum over losing cells of 100 x (N / 3,000) x 1 x conversion,
     counting only losses whose cell lies within the estimator's reach from the qualifying decision (item 8's
     horizons). N is the weighted count of qualifying losses in the cell (item 2's weights); conversion is half the
     archived fraction of that cell's clears that went on to win, or 1 at the Ante 8 Boss.
   - **Plan floor:** E = the same sum with 1 replaced by Phase 2's mean signed paired change in that cell's
     reach-and-clear probability, the Phase 2 subsample weighted back to the qualifying games by its prespecified
     sampling fractions. E >= 0.363 points, reported undiscounted and at a heavier discount, with deal-level
     uncertainty and every triggered winner the change could weaken; withheld when plausible winner losses erase the
     gain.
   - **Failed or unresolved:** a class is *failed* only when E_max counted over every later losing cell, whatever the
     horizon, is also below 0.363 points. Otherwise, if it fails only the within-reach ceiling, it is *unresolved: pays
     beyond the estimator's horizon*; the next lever council may send it straight to a spent-deal paired pilot but may
     not claim a Phase 2 effect for it. A class is also unresolved when missing coverage could change either gate.
10. **Costs and order.** Play the Ante 8 extras first, then the 500 deals in hash order, so a capped stop leaves a
    prefix in hash order. Phase 1 (identity batch plus capture) at most 6 active Mac hours, or 22 active Linux hours as
    fallback; Phase 2 at most 6 active Mac hours; at most 1 GB of outputs per machine beyond the job copy. Reprice after
    the identity batch including all identity replays, output growth and recorder overhead; stop at the earlier of the
    hard limit and 1.5 x the new forecast. If the Linux forecast passes 22 hours, Phase 1 runs on the Mac or reports
    the shortfall; no cap is raised without a reviewed amendment. **Extension** to the other 500 deals (about 1,345
    games) is considered only when a class's estimate lands within +/-30% of a gate, needs a logged amendment written
    before it runs, and fits 4 active Mac hours or 15 Linux hours on the new forecast; otherwise the class is reported
    unresolved. Mac power rule applies.
11. **Stop rules and close.** Round 2's stop rules (identity mismatch stops the pass and nothing is read; a coverage
    failure stops that field; a resume under different capture flags or models refuses; an `isolation_state` assert
    stops Phase 2). A blocked field never counts as zero exposure. The pass closes with "nothing to act on" only when
    every class is failed and none is unresolved; unresolved classes are published with the reason.
12. **After.** The next lever council gets one row per class (exposure by copy and cell, E_max within reach and over
    all later cells, Phase 2 effect, E, winners at risk, status failed / unresolved / passes, pilot cost) and picks at
    most one action rule for a spent-deal paired pilot with an early harm stop. After the pilot passes its frozen gates,
    recheck the deal ledger and shop26 Stage C's reservations; subject to that, a powered fresh test draws from
    983000-985999 and admits only its frozen list in that lever's reviewed build. The fixed 300-deal panel stays the
    headline.

## Your task

For each item: **AGREE**, or give replacement text and say whether the objection is blocking. This is the last round.
Recompute anything you rely on.

**Limits.** Read-only: no code edits, no commits, no games, no Mac access; at most 2 cores; scratch only under
`/tmp/round32_lever_<seat>/`.

**Output.** Sol: `notes/decisions/rust_port/advisor/round32_lever_sol_r3.md`; Opus:
`notes/decisions/rust_port/advisor/round32_lever_opus_r3.md` (under the root above; do not commit). End with one line
`VERDICT: AGREE` (no open blocking objection) or `VERDICT: DISAGREE` (listing the blocking items).
