# Round 32 plan: the shop-records facts pass (v1, DRAFT for the plan council)

Pre-registration for Round 32 (campaign protocol step 2). It starts from the council's agreed text,
`round32/lever_decision.md` items 1-12, which binds this plan wherever the two differ. Phase 0 facts:
`round32/facts/phase0_code.md` and `round32/facts/phase0_data.md` (script `phase0_joins.py`, output
`phase0_joins.out`). Campaign log: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.

## 0. Summary

Round 32 replays the baseline **LHF2RR78AOa4** (the three shop13c finals, obs v2, greedy, AO v1, engine pinned) on
**1,655 spent games** (599 deals of 980000-980999) and records every shop and pack decision: shelves, pack contents,
cash, board, deck, hand levels, the action, and a decision-state artifact. Nothing new acts in the games. Identity
checks come first. Phase 1 counts, for **20 frozen candidate rules** (10 classes x 2 ante windows, section 3), how
often each rule could have acted where the baseline did not, in which games, and which later losses lie within reach.
Phase 2 estimates a capped same-state effect only for rules that pass the Phase 1 exposure ceiling. Each rule ends
**passes**, **failed** or **unresolved** with a reason (section 6). The output is a class table for the next lever
council. It is facts, not a verdict.

| Stage | What | Machine | Cap |
|---|---|---|---|
| Build | capture, admission, identity tooling, lists, tests; fresh Sol code review | Linux | none (no games) |
| I | identity: 30 on/off pairs (Linux, then Mac), archive replay of every Phase 1 game | Linux, Mac | inside Phase 1's cap |
| Phase 1 | capture 1,655 games in the frozen order; class counts | Mac (Linux fallback) | 6 active Mac h or 22 Linux h; 1 GB |
| Phase 2 | capped same-state estimate for passing rules | Mac | 6 active Mac h; 1 GB |

## 1. Definitions

- **Copy**: one of the three shop13c finals, s1, s2, s3 (G4: sha256 164f0d2c..., e0a25f7e..., 68de30e4...,
  `scripts/shop20_check.py:80-82`). **Deal**: a game seed. **Copy-deal**: one game.
- **The world**: the Round 29 LHF2RR78AOa4 world on 980000-980999, 3,000 games, 105 wins
  (`round30_check.world()`). A game's **source type** is *played treatment* (Round 29 played LHF2RR78AOa4) or *control
  fill* (the LH2RR78AOa4 control game, Round 29's validated zero fill).
- **Cell**: (ante, Small / Big / Boss). A game's **loss cell** is the cell of the blind it lost.
- **Next blind**: every shop and pack decision is keyed to the next blind actually played (item 3). "Ante" for a
  decision means the ante of that blind; the shop after the Ante 4 Boss is an Ante 5 decision.
- **Decision point**: (a) every state at which the network acts in the `shop` or `pack_opening` phase, before its
  action; (b) the **post-scripted exit**: the state after RR78 and AO have finished and before NextRound executes. RR78's
  intermediate shelves are recorded (section 2) but are not decision points.
- **Offer instance**: one card or pack on a shelf, identified by its engine `sort_id`. Its **fate** is bought, rerolled
  away, or left at exit (joined across steps by `sort_id`).
- **Public state** (scorer inputs): the board in order with editions, stickers and counters; consumables; vouchers
  owned; hand levels and play counts; cash, interest cap, reroll price; the shelf; the opened pack's contents; the
  public card pool (deck, hand and discard as an unordered multiset, Round 24's `pillar_pool`); ante, blind, the
  current boss; tags. The per-round targets of The Idol, Mail-In Rebate, Ancient Joker and Castle count as public only
  while that joker is on the board (council question Q5).
- **Hidden state** (never a scorer input): the RNG streams, the deck order, unopened pack contents, future shelves,
  the per-round targets when the joker is not held, and the pool flags until the council rules (Q5).
- **Continuation inputs**: the public state above plus the analysis RNG seed. Phase 2 builds each continuation with
  `Game.from_dict` on the public state with the deck replaced by the public pool and the RNG by `fresh_rng(seed)`
  (Round 24's `sanitize`, `scripts/round24_clear.py:39-53`). Everything the fresh RNG later generates (draws, shelves,
  pack contents, bosses not yet shown) is deal-independent.

## 2. Phase 1 capture

### 2.1 Games and order
- The frozen list is `round32/lists/sample.tsv` (sha256 42037e3a5220b0973cdb30e94391b2c9752680675408c9c681910a7debd5f41a):
  every copy on the 500 deals with the smallest SHA-256 of `round32-shop-records-v1:<deal>`, plus every other
  copy-deal whose world game reached the Ante 8 Boss. 1,655 games on 599 deals (544 / 542 / 569); 341 Ante 8 Boss
  arrivals (105 won, 236 lost; 186 inside the 500 deals). Each row binds its archive checkpoint file and that file's
  sha256 (474 files, all equal to `archive/round29/sha256.txt`). `phase0_joins.py` rebuilds it byte for byte.
- **Run order** (item 10): rows 1-341 are the Ante 8 Boss arrivals (hash order of their deal, s1-s3 within a deal),
  then rows 342-1,655, the other games of the 500 deals in hash order. Workers take games in this order; a capped
  stop accepts the longest prefix of complete deals in the second part.
- **Weights** (item 2): Ante 8 Boss arrivals 1, every other game 2, totals divided by the known 3,000 (the weights sum
  to 2,969). On an accepted prefix of k complete deals of the second part with the full arrival census, each
  non-arrival game carries 1,000 / k. The ratio-calibrated 2.0236 is a sensitivity. Intervals resample deals with their
  copies together (2,000 bootstrap draws, seed 32).

### 2.2 Records
Per game, beside the existing streams (`events` with `step`, `hand_events`, `blinds`, `hands`, `game_end`, `ao_log`,
`lh_log`, `lhf_exec`, `rr_log`, `rr_track`, the row) and the per-step `trace` (step, action, post-step engine hash,
covering every RR78, R and AO helper step, `phase0_code.md` G1), plus a **post-reset hash**:
1. **Decision rows**, one per decision point: copy, deal, step, visit, phase, ante and cell of the next blind, cash,
   interest cap and the interest this cash would earn, reroll price and free rerolls, joker slots used and free,
   consumable slots used and free, the shelf (each offer: `sort_id`, key, set, cost, edition, stickers), the opened
   pack (kind, contents, picks left), the action taken (table index, type, entity, cards, rule label) and the mask
   class of every table entry (section 2.3).
2. **Shelf rows** at visit entry, after every reroll (network and RR78), at the network's proposed exit, and at the
   post-scripted exit.
3. **R rows**: every pair of every R check (`q_fired.evals[k].pairs` after `fire_rr` returns, arrays dropped) and
   the ineligible counts; RR78's stop reason per firing; AO's reason and swaps per firing.
4. **Decision-state artifact**: `round32-state-v1`, one record per decision point, keyed by (copy, deal, step, phase,
   point kind). Two parts in separate files: **public** (section 1) and **hidden** (RNG, deck order, hidden fields).
   Within a game, parts equal to the previous state's (deck pool, hand levels, board, consumables) are stored once by
   content hash. A scorer loader reads the public part only and refuses a record without its public-part hash.
5. **Offer fates**: for every offer instance, the steps it was on the shelf, the cash at each, and its fate.

No valuation or simulator call runs during capture (item 4). Reads are limited to the `&self` reads measured neutral
in `phase0_code.md` C2; `action_table`, `observation`, `Game.check` and `preview_play` are never called by the
recorder.

### 2.3 The mask classes (from reads only)
For every table entry and every engine-legal action at a decision point: **engine-illegal** (off in
`last_mask.type_mask` or `entity_masks`), **engine-legal, absent from the table** (types 21 and 22, sells at
`round_eval`, subsampled combos), **in the table, wrapper-masked** (base mask True, `env.action_masks()` False), and
**rule-excluded** (R's `inel_*` classes, RR78 stops). The build tests each class on a fixture shop (C3, `probe2.py`).
Known so far (Phase 0): RedeemVoucher is in the table and legal whenever affordable and was never chosen; a
card-targeting Tarot has table entries only where a hand exists (a blind or an opened Arcana or Spectral pack), not
in the shop (`scripts/compat_env.py:309-321`, inferred from `_card_actions` with no hand; the build confirms it).

## 3. Candidate rules (frozen with this plan, before any Phase 1 data)

Each **candidate rule** is a class (below) restricted to one **window**: **mid** (decisions whose next blind is in Antes
4-6) or **late** (Antes 7-8). Phase 0 shows why: a rule whose first action falls at Antes 1-3 cannot reach the floor
within its horizon even with perfect saves (bound 0.10 / 0.15 / 0.23 points; `phase0_data.md` D6), and a rule allowed
to act from Ante 4 acts first there in most games, which puts the Ante 8 Boss (7.87 of the 12.49 ceiling points) out
of its reach. The two windows of one class are separate rows; they are not additive (a game can qualify in both).

**Qualifying decision.** A rule *qualifies* at a decision point when its trigger holds there **and the baseline did not
take the rule's action**: for a purchase or pack rule, the offer instance named by the trigger left the shelf unbought
(rerolled away or left at exit) or the opened pack's pick differed; the qualifying point is the last decision point at
which that instance was on the shelf and the trigger held. For a restraint rule, it is the baseline's own step. A
game's **first actionable decision** is its earliest qualifying decision in the window. **Appears in a copy** means
the copy has at least one qualifying decision (not that the baseline acted).

**Shared terms.** *Top hand* T*: the hand type with the most `played` in the public hand table, ties by higher level,
then the engine's hand order. *Affordable*: cost <= cash. *Free consumable slot*: consumables held < slots.

| # | Class (item 7 order) | Trigger (public predicates at a decision point) | First action | Pick / use rule (Phase 2 may fill execution details that keep the trigger) |
|---|---|---|---|---|
| K1 | Top-hand Planet | shelf holds the Planet of T*, affordable, free consumable slot | buy it | use it at once |
| K2 | Celestial pack (left) | shelf holds a Celestial pack, affordable | open it | pick the Planet of T* if offered, else the Planet of the highest-level hand; use at once |
| K3 | Celestial pick (opened) | baseline opened a Celestial pack whose contents include the Planet of T*, and it picked another card or skipped | pick the Planet of T* | use at once |
| K4 | Deck-fixing Tarot | shelf holds a Tarot from list L_T (Magician, Empress, Hierophant, Lovers, Chariot, Justice, Strength, Hanged Man, Death, Devil, Tower, Star, Moon, Sun, World), affordable, free consumable slot | buy it | hold; use at the first hand of the next blind on the targets of rule U_T (cards of T*'s most common rank or suit; Hanged Man removes the lowest non-T* cards) |
| K5 | Arcana pack | shelf holds an Arcana pack, affordable (left), or an opened Arcana pack the baseline skipped | open it / pick | pick the first L_T Tarot by the list order and use it per U_T; else skip |
| K6 | Standard pack | shelf holds a Standard pack, affordable (left), or an opened Standard pack | open it / pick | pick an enhanced, sealed or edition card whose rank or suit fits T*, else skip |
| K7 | Spectral pack | shelf holds a Spectral pack, affordable (left), or an opened Spectral pack | open it / pick | pick by the fixed list L_S in order (Black Hole, Familiar, Grim, Incantation, Talisman, Deja Vu, Trance, Medium, Cryptid, Aura), targets per U_T; never Ankh, Hex, Wraith, Immolate, Ectoplasm, Ouija or Sigil; else skip |
| K8 | Voucher | shelf holds a voucher, cost <= cash - 25 | redeem it | none |
| K9 | Interest keep | the baseline's network Reroll or BuyCard takes cash from >= 25 to < 25 | do not take it (exit instead) | none |
| K10 | Free-slot joker | post-scripted exit, a joker slot is free, an affordable joker is on the shelf | buy the joker R's estimator ranks first | none (AO v1 orders it) |

Joker trades on a full board are **reported** against R's existing per-exit headroom (R's per-pair rows), not a
candidate rule (item 7).

For a pack the baseline left unopened (K2, K5, K6, K7), the contents are unobserved: Phase 2 draws them from the
analysis RNG inside the sanitized continuation (section 5), never from the real deal. For an opened pack the contents
are observed and public.

## 4. Identity (stage I), before any record is read

Item 5 verbatim in substance:
- **(a) Archive replay.** Every Phase 1 game's records equal its Round 29 world record on every common field: played
  treatment games against the LHF file with their LHF fields and streams; control fills by the Round 31 comparator
  pattern (LHF summaries absent or zero, no F activity) (`scripts/round31_check.py` about line 140). Checked per game as
  it lands; a mismatch stops the pass.
- **(b) On/off at the build head.** The 30 games of `round32/lists/identity30.tsv` (sha256 ae6d7371...; the first 10
  deals in hash order, covering every required feature: network buy, network reroll, RR78 reroll with and without a
  trade, pack open and pick, a real AO swap, an Ante 8 loss, a win, both source types). Each is played with capture off
  and on, on Linux; then on the Mac before Mac production. Equal: post-reset hash, every resolved action and post-step
  engine hash including RR78, R and AO helper steps, and every stream after removing only pinned timing, capture-flag
  and replay-only fields (a frozen list in the checker).
- **(c) Coverage**, per game: a decision row at every decision point, a shelf row at entry, after every reroll (every
  RR78 reroll has its shelf), at the proposed exit and post-scripted exit; content rows at every pack decision; shelf
  transitions reconciled for purchases, redemptions, pack opens and picks, rerolls and exits; bought rows equal BuyCard
  events one to one; every artifact record's public part loads and its hidden part is absent from the scorer loader.

## 5. Phase 2: capped same-state estimate (only for rules passing the Phase 1 gate)

**Continuation policy P32** (named, fixed, public; the same in both arms):
- Hand play: Round 24's preview-best-play `policy_step` (`scripts/round24_clear.py:75-93`), no consumable use except
  the rule arm's own pick/use rule for its card.
- Each intervening shop: cash out; AO v1's order (`joker_order_rule.target`, applied with engine swap actions on the
  bare `Game`); then NextRound with no purchase, sale, reroll or pack. Every blind is selected (no skips).
- Runs on a bare `Game` from the sanitized public state (section 1), as Round 24 does. The build confirms AO v1 can be
  applied without `env.step`; if not, P32 drops the AO step in both arms and says so (an amendment before Phase 2).

**Arms at a qualifying decision.** Treatment: the rule's first action and its pick/use rule, then P32. Control: the
baseline's actual decision at that point and, after a network exit proposal, the scripted RR78 and AO behaviour as
recorded, then P32 (item 8). An exit uses no purchase as the control; a purchase before a network or RR78 reroll uses
a control that rerolls and can spend its remaining cash.

**Credit.** A losing cell is credited only through the estimated change in reaching and clearing that same blind; a
path that ends earlier is a failed reach-and-clear. Horizons: the next Boss and the following ante's Boss. Every
target cell used for credit (Small, Big or Boss) must first pass AUC >= 0.70 on observed boards: the control arm's
estimated reach-and-clear against the archived outcome, over the sampled loss and clear states with that target. A
target cell that fails the AUC is outside validated reach.

**Banks and draws.** Bank A (credit) and bank B (direction check), each D draws per arm, deal-independent seeds
`round32-p2-<bank>:<draw>`. D is set after the first 20 states in sampling order are timed: the largest of 256, 128,
64, 32 whose forecast for the full sample fits 0.8 x the remaining Phase 2 cap; if D = 32 does not fit, the state caps
shrink in proportion before any effect is read. Logged before any effect is computed.

**Sampling.** At most 600 qualifying loss states and 600 matched clear states (triggered games that cleared the target
cell, winners included) in total. The 600 + 600 are split equally across passing rules (leftover from a rule with
fewer states goes back equally to the others). Within a rule, strata are copy x target cell, allocated in proportion
to weighted counts with at least min(available, 5) per non-empty stratum, selected in hash order of
`round32-phase2-v1:<rule>:<copy>:<deal>`. Inclusion probability = sampled / available in the stratum; each state's
weight is its Phase 1 design weight over that probability. Winners: every triggered winner is scored when its rule's
clear quota allows; otherwise the unscored triggered winners are reported with a bound (each counted as a full loss).
`isolation_state` is asserted around every continuation; refusals and missing values are counted.

## 6. Gates and statuses (item 9)

For each candidate rule, the first actionable decision per game is frozen from Phase 1 records before any effect is
estimated, and that game counts once, against its archived terminal loss cell.
- **Phase 1 gate (exposure ceiling).** The rule appears in all three copies and on at least 10 distinct deals, and
  E_max >= 0.363 win-rate points (0.363029; 10.89 wins per 3,000). E_max = sum over losing cells within validated
  reach of 100 x (N / 3,000) x 1 x conversion; N weighted per section 2.1; conversion is half the archived fraction of
  that cell's clears that went on to win, and 1 at the Ante 8 Boss (`phase0_data.md` D2). Before Phase 2, "within
  reach" means within the horizon (validation comes in Phase 2); E_max over every later loss cell is reported beside it.
- **Plan floor.** E = the same sum with 1 replaced by Phase 2's mean signed paired change in that cell's
  reach-and-clear probability (bank A, weighted per section 5). E >= 0.363, reported undiscounted and at a heavier
  discount (x 0.5), with deal-level intervals and every triggered winner the change could weaken.
- **Status (item 9, Sol r3, verbatim):** "A class passes when both gates and the winner-risk check pass. A class fails
  only when adequate coverage establishes that its all-later-loss E_max is below the floor. Every other non-passing
  class is unresolved. Report the specific reason, including recurrence, unvalidated horizon, Phase 2 effect below the
  floor, winner risk, or incomplete coverage. A direct spent-deal pilot on horizon grounds is eligible only when
  exposure outside validated reach could close the remaining gap. If Phase 2 gives a usable E, add at most the ceiling
  from outside validated reach to that E when checking the gap. The winner-risk check still applies. Keep unmeasured
  effects outside validated reach out of the reported E."
- **Winner-risk check**: fails when the weighted count of triggered winners whose bank-A clear probability falls under
  the rule, times their mean drop, erases E.
- **Direction**: a rule's bank-B sign must match bank A's for E to count.

## 7. Costs, machines and disk

| Item | Mac | Linux | Source |
|---|---|---|---|
| Phase 1 replay, archive rate | 4.30 h (1.04 h after the 341 arrivals) | 17.59 h | 172,118 worker-s, `phase0_joins.out` D7; Mac x 1.08 / 12; Linux x 2.70 x 1.09 / 8 (1.09 inherited, unsourced) |
| Identity on/off (60 games) | about 0.16 h | about 0.65 h | same rates |
| Recorder overhead | under 2% (inferred) | same | `phase0_code.md` C7 |
| Phase 1 forecast | about 4.5 h (cap 6) | about 18.3 h (cap 22) | |
| Phase 2 | set by D (section 5) | not planned | cap 6 Mac h |

- **Reprice** after the identity batch from measured on/off time, bytes and replays; stop at the earlier of the hard
  cap and 1.5 x the new forecast (item 10). If the Linux forecast passes 22 h, Phase 1 runs on the Mac or reports the
  shortfall. No cap rises without a reviewed amendment. A capped outcome is unresolved wherever incomplete coverage
  could change a gate. Extension to the other 500 deals only per item 10.
- **Machines.** The Mac when idle and on charge (AGENTS.md: pmset AC line in a mac-claim row; on battery ask Agam with
  a 5-minute timer, else Linux), coordinated with the shop26 Stage C thread. Linux runs the on/off batch first.
- **Expected disk use.** Records about 21 KB gzip per game (Round 31 rate with trace) = about 35 MB; decision-state
  artifact 150-480 MB (`phase0_code.md` C7a: 4.6 KB gzip per full state, about 50-65 states per game, within-visit
  dedup); shelf, R and fate rows about 30 MB (inferred); identity outs about 2 x 30 games, under 25 MB. Total under
  0.6 GB per machine beyond the job copy (cap 1 GB). Job copies per `notes/decisions/disk/move_home.md` (a Mac APFS
  clone; Linux worktree). No checkpoints (no training). `scripts/disk_report.py` before and after.

## 8. Stop rules, monitoring, recovery

- An identity mismatch (section 4 a or b) stops the pass; nothing is read. A coverage failure (4 c) stops that field;
  a blocked field never counts as zero exposure. A resume under different capture flags, models or list refuses. An
  `isolation_state` assert stops Phase 2. The Mac on battery pauses its job.
- Systemd user units for every long job; outputs resume per game (`--out`). A heartbeat (T3 `schedule_task`, bound to
  this thread, about 2 h) is armed before the first long unit and deleted at close.
- Close with "nothing to act on" only when every rule is failed; unresolved rules are published with their reasons
  (item 11).

## 9. Build (pstack poteto-mode), then a fresh Sol code review

Files (`phase0_code.md` C8): `scripts/round32_capture.py` (capture object, rows, the two-part artifact writer);
`scripts/rust_scripted_shop.py` (Round 32 admission for exactly `sample.tsv`'s copy-deals, a `capture=None`
parameter at the C1 hook points, the post-reset hash; no rule module changes); `scripts/rust_shop_panel.py` (Round 32
route records, side files, resume refusal); `scripts/round32_dispatch.py`; `scripts/round32_check.py` (archive
replay, on/off comparator, coverage); `scripts/round32_classes.py` (section 3's triggers as pure functions of the
public state, the qualifying-decision walk, Phase 1 counts and gates); `tests/test_round32.py`. Tests (the minimum):
admission refuses outside the list and the reserved ranges; reads are neutral (`isolation_state` unchanged around
every capture call); on/off identity on one fixture game with an RR78 reroll and an AO swap; coverage; the four mask
classes on a fixture shop; each trigger on hand-made states; `tests/test_ao_rule.py` with the new route constant.
Pinned files stay unchanged (`tests/test_round30.py:147-156`).

## 10. Disclosure: what was read before this freeze

The Round 29 world's aggregate facts (loss cells, shop action counts by ante and copy, cash quantiles, timing) in
`phase0_data.md` and the lever council notes; Round 31's pilot and shadow records (hand-phase snapshots, no shelves);
the Phase 0 probes of 6 and 5 engine steps on deal 980000. No shelf, offer or pack content of any game has been read;
none was recorded.

## 11. Questions for the plan council

- **Q1 Windows.** Two windows per class (mid Antes 4-6, late 7-8) as separate, non-additive rows, or one window per
  class? Item 12 asks for "one row per class".
- **Q2 Qualifying decision.** The offer-fate definition in section 3 (the last point the unbought instance was on the
  shelf), and "appears in a copy" meaning the trigger held, not that the baseline acted.
- **Q3 Unopened packs.** Drawing contents from the analysis RNG in the sanitized continuation (section 3), or
  declaring left-pack rules unscorable (then unresolved).
- **Q4 Phase 2.** P32 (no-buy intervening shops, preview-best-play hands), D from the first 20 timed states, the equal
  split of 600 + 600 across passing rules, and winner coverage.
- **Q5 Hidden fields.** The Idol / Mail-In Rebate / Ancient / Castle targets public only while that joker is held;
  pool flags hidden or public.
- **Q6 Rule texts.** K1-K10's triggers and pick/use rules, the lists L_T and L_S, and whether a class is missing.
