# shop06 on jackdaw 0.2.3: pre-registration (per-blind recorder G1; Popcorn / Ice Cream ban AF)

Status: frozen when its sha256 and commit are in `preregistration.sha256` and the campaign log (after the Sol freeze
review); until then a draft. Written 11 Nov 2026 by the shop06 build thread (mcp:38af4b58) from the plan
`notes/decisions/shop06_plan.md`, approved by the owner as written at 142e065 ("1 a 2 b", 11 Nov 2026;
`notes/decisions/owner_questions.md` "shop06 plan approval"; Sol plan reviews r1 OBJECT fixed, r2 AGREE, r3 AGREE on the
amendment, `notes/decisions/advisor/rust_port/shop06_plan_sol_r{1,2,3}.md`), the facts `notes/decisions/shop06_facts.md`
and owner round 7 with its follow-up (7a/7b). The freeze goes through a fresh GPT-6.1-Sol freeze review (plan section 4
step 4; AGREE with no open objection passes, at most 3 rounds, then the owner). At the freeze this file's sha256 and
commit go into `preregistration.sha256` and the campaign log (`notes/decisions/jackdaw_rust_upgrade_campaign.tsv`)
**before any panel deal (100000-100299) is played by this pass**. Every later change is a dated amendment row written
before it takes effect; a change of substance (arms, copies, deals, rule, keys, antes, verdict rule, exposure gate,
evaluation route, budget) goes to the owner first. Times: the log in UTC, the owner in SGT. No training, no reward term.

## Question and hypothesis (plan section 1, unchanged)

- **Question.** Does the shop head's late buying limit the late game? This pass tests one narrow piece of it and records
  what the failures look like.
- **G1 (description, no hypothesis).** When a game ends, how far short of the blind's target does the agent fall, with
  what hands and discards left, and what board?
- **G2 hypothesis.** In Antes 4-7 the agent acquires the fading jokers Ice Cream and Popcorn (92% and 83% of the
  affordable offers it saw; facts 1d). If those buys cost blinds, forbidding them (everything else its own choice) raises
  blinds per game on the paired panel. A NO MEASURED READING or HURTS does **not** show that hand play or the deal is the
  limit; it only rejects this restriction (Sol plan r1.8). Gros Michel is not banned (owner follow-up 7b).

## Verbatim from the plan (`notes/decisions/shop06_plan.md` sections 2-3, lines 23-108, as approved at 142e065)

## 2. G1: the per-blind recorder

**What it records** (one row per blind entered, into `blinds.csv` beside the existing `runs.csv` / `events.csv`):
deal, copy, the blind's identity **latched at blind entry** (ante, slot Small/Big/Boss, blind index = 3 x (ante - 1) +
slot, the boss's key), the target (blind chips), and, captured at the blind's end **before CashOut** (CashOut resets
hands and discards; a beaten Boss queues the ante increment): chips scored, hands played and left, discards used and
left, money, and the outcome: beaten / lost / truncated (600-step cap) / dead end. Boards, **in order**, at blind entry
and at blind end: each joker's key, edition, sell value and its full ability data as the snapshot gives it (raw state,
not a computed joker value). A `game_end` record per game holds the final ordered board. `hands.csv`: one row per
executed PlayHand, read from the engine's last-score record right after that step only (it persists between steps):
the poker hand type and the score; this replaces the Planet proxy for the played-hand mix (facts gap 6). Reads go
through `snapshot_of` (no replay, no random draw).

**How.** A passive wrapper in the style of `HandEventWrapper` (`scripts/rust_shop_panel.py`): it reads the state after
each step and passes every call through unchanged. It sits in every arm of `rust_shop_panel.py` from now on.

**Gates (G1 is valid only if all pass; a failure means fixing the recorder, no strategy reading):**
1. Identity: shop04c_s1 arm A with the recorder gives the same `runs.csv` rows (all 300 unique panel deals) and the
   same ordered shop and hand events as `shop_baseline/shop04c_s1+ownshop` (the `panel_compare.py` pattern), and the same
   blinds as `per_seed.csv`. Ten traced non-panel games (796xxx) give the same (step, action, state hash) trace with the
   recorder on and off.
2. Completeness: every blind entered has exactly one row with its identity; a game that ends in a blind has a last row
   "lost"; a game cut by the step cap or a dead end has its outcome recorded as such (it may end in a shop); wins end on
   the Ante 8 Boss "beaten".
3. Keys only: the `game_end` board's keys equal `runs.csv` `jokers_at_end` on every game (editions and live values are
   not checked by this gate).
4. Source values: acceptance asserts on hand-built 796xxx states that each recorded field equals the snapshot field it
   comes from, including the boundary cases (Boss beaten -> next ante; CashOut; truncation in a shop; a loss on the last
   hand).

**Readout (descriptive; decides nothing):** for the blind that ends each game: chips scored / target (distribution by
ante and Boss vs not), hands and discards left, board composition; the same for blinds passed narrowly. Played-hand mix
by ante. Joker counts on the recorded boards, to replace the reconstruction of `board_facts.py`. The recorder runs in
every row of this pass (G1 and the AF rows).

## 3. G2: the fading-joker ban (arm "AF")

**The rule (frozen in the pre-registration).** In Antes 4-7, ante read as `round_resets.ante` exactly as shop05's rule
(so the shop after the Ante 3 Boss is in, the shop after the Ante 7 Boss is out; both boundaries tested), in the `shop`
and `pack_opening` phases, mask every action that would acquire `j_popcorn` or `j_ice_cream`:
BuyCard of such a shop card and PickPackCard of such a pack card. If the mask would leave no legal action, the rule steps
aside for that decision: the original legal mask is used unchanged and the step-aside is counted (an originally empty
mask is a dead end, counted separately). Everything else (selling, buying anything else, rerolls, leaving) stays
the agent's own greedy choice. Implemented once, in the shared rule style of `scripts/shop_search_rule.py`, so a later
training route cannot drift from the panel route.

**Counters (per game, recorded, on AF's own trajectory):**
- **removed**: decisions where the rule removed at least one legal action (step-asides excluded).
- **changed**: decisions where the greedy action under the ordinary legal mask (every existing guard applied, before AF;
  the "baseline choice") differs from the greedy action under the effective mask after AF and any fallback (the "AF
  choice"). Both are argmax over legal entries only, from the same observation and action table, by one forward pass
  whose logits are masked twice (no second policy call, no random draw). A step-aside is never "changed". Each changed
  decision logs step, visit, both action indices, types and keys, and the removed entries.
- **step_asides**; **dead_ends** (as above).
- **prior_sales** (descriptive, not an intention): distinct joker-sale steps earlier in the same visit as a changed
  decision, each counted once even before several changed decisions; a visit runs shop -> pack -> shop as in
  `shop_search_rule.py`; logged with the sold key, the joker count and the acquisition offers then visible. AF leaves
  sales legal, so a sale followed by a blocked buy is part of the treatment; these games are reviewed before any HELPS.

**Exposure gate (applied before the primary tool's label is adopted; the tool itself knows nothing about exposure).**
A copy is exposed when at least 30 of its 300 games (>= 30) have at least one changed decision. If any copy is below 30,
the whole G2 verdict is **INADEQUATE EXPOSURE**: the statistics are reported descriptively and no HELPS, HURTS or NO
MEASURED READING is declared.

**Primary verdict (shop05's rule, unchanged; only when every copy passes the exposure gate).** AF minus A, paired per
deal within copy; for each deal the mean of the three copies' differences; CI = mean +/- 1.96 x (sample sd of those 300
per-deal means) / sqrt(300), as `logs/shop01c_primary.py:65-67` computes it:
`logs/shop01c_primary.py --arm shop04c --suffix +shopAF --base shop04c --data data/jackdaw_0.2.3/per_seed.csv`
(the default `--data` is the old 42404f6 dataset). Control rows: the recorded plain greedy rows `shop04c_sK`. Their
equality with arm A was proven on all 900 games in shop05's acceptance (`shop05/preregistration.md`, arm-A check); this
pass rechecks s1 only (G1 gate 1) and records that the s2/s3 model, engine and flags provenance is unchanged.
- **HELPS:** exposure gate met on all three copies, all three pairs present, CI above 0, and the review below clean ->
  write up; propose training or teacher work **to the owner** (no training without approval).
- **HURTS:** CI below 0 -> reject the ban; write up.
- **NO MEASURED READING:** CI includes 0 -> stop this arm; write up; report to the owner.
- The interval is over these 300 deals for these three copies, not over future copies. No other rule is tried on the
  panel in this pass, and the antes and joker list are not changed after results.

**Review before acting on HELPS (not stop rules):** churn (joker sales per game, round trips, as F8 and
`step1_sales_review.py`); what replaced the banned jokers (keys, xMult count on the recorded boards); dead ends,
truncations (600-step cap), step-asides; any gain through an engine loophole does not count.

**Secondary (descriptive, never decides):** per-ante pass rates; money at shop entry by ante; wins; the shortfall
readout for AF vs A, **paired on s1 only** (the only copy with a recorded A row); s2 and s3 AF shortfalls described
alone. Recording A for s2/s3 would be a budget change and is not in this pass.


## Clarifications of the implementation (version 1; tested; none changes the rule or the verdict)

AF (`scripts/fading_ban_rule.py`, VERSION 1; arm "AF" in `scripts/rust_scripted_shop.py`):
- **Keys.** A table entry acquires key K when it is BuyCard with `entity_target` into `shop_cards`, or PickPackCard with
  `entity_target` into `pack_cards`, and that card's center key (read as `rust_scripted_shop.item` reads it for
  events.csv) is `j_popcorn` or `j_ice_cream`. Several table rows that pick the same pack card are all masked. Selling a
  held Popcorn or Ice Cream, and any other route by which they arrive (a random-joker effect, a card held from Antes
  1-3), is untouched.
- **Scope.** `round_resets.ante` in 4..7 and phase `shop` or `pack_opening` of the decision's snapshot. A Buffoon pack
  opened from a skip tag outside a shop visit is in scope when its ante is.
- **Masks.** The "ordinary legal mask" is the mask `play_seed` hands the model in arm A (the wrapper's legal mask with
  every existing guard, including shop05's Bell guard; arm AF has no other restriction). Removed = legal entries the
  rule clears. Status per decision: out of scope / none removed / removed / step-aside (the cleared mask would be empty:
  the original mask is used) / dead end (the original mask is empty).
- **Choices.** Only on a decision with status "removed" does AF call `greedy_pair`: one `policy.get_distribution` with
  the effective mask, `get_actions(deterministic=True)` (the AF choice, executed), then `apply_masking(ordinary mask)`
  on the same distribution and `get_actions(deterministic=True)` (the baseline choice). This is `predict`'s own path
  (eval mode, `obs_to_tensor`, no-grad, the policy's custom heads, argmax over masked probabilities, the same ties).
  Every other decision of every arm calls `model.predict` exactly as before. A policy with a sell rule is refused.
- **Counters per game** (runs.csv): `af_removed`, `af_changed`, `af_step_asides`, `af_dead_ends`, `af_prior_sales`,
  and `af_invariant_violations` (a changed decision whose baseline choice was not a removed entry; impossible by
  construction, counted, never asserted during a panel). Changed decisions go to `af_changes.csv` (seed, step, visit,
  phase, ante, dollars, both action indices, types and keys, the removed entries); prior sales to `af_sales.csv` (seed,
  sale step, visit, sold key, jokers held before the sale, the shop and pack keys visible, the changed decision's step).
  A visit starts when the phase enters `shop` or `pack_opening` from outside those phases and survives
  shop -> pack_opening -> shop (as `shop_search_rule.VisitCounter`, with pack visits from tags counted as visits).
  Changed decisions with the rule tag "AF" also appear in events.csv's `rule` column.

G1 recorder (`scripts/blind_recorder.py`, VERSION 1, every arm of `rust_shop_panel.py`):
- **Blind entry**: the first decision state in `selecting_hand` with no blind open. Identity from that state's snapshot:
  `ante` = `round_resets.ante`, `slot` = `game.blind_on_deck` (Small, Big, Boss), `blind_index` = 3 x (ante - 1) +
  slot number (Small 1, Big 2, Boss 3; 1..24), `blind_key`, `boss`, `target` = `blind.chips`; entry money, hands left,
  discards left and the ordered board.
- **Blind end**, read in the same step (before any CashOut): `outcome` beaten when the step leaves `selecting_hand` for
  anything but `game_over` (RunWrapper's own blinds-beaten predicate) or the run is won (`info["run/won"]`); else, when
  the episode ends inside the blind: dead_end (`info["run/dead_end"]`, no engine step), truncated (cut by the step cap),
  lost. End values: `chips` = `game.chips`, `hands_played`, `hands_left`, `discards_used`, `discards_left`
  (`current_round`), `dollars_end` (before the cash-out payout), the ordered end board. A joker that saves the run gives
  a beaten blind with chips below target.
- **Hands**: one row per executed PlayHand from the engine's `last_score` section right after that step (`null` = 1 if
  the engine left none); **game end**: one row per game (outcome won / lost / truncated / dead_end, end phase, ante,
  whether it ended inside a blind, the ordered final board and its keys).
- **Board**: per joker in order: key (center), edition type, `sell_cost`, stickers, the full `ability` object.
- **Provenance**: the cache identity of every arm carries `recorder: {version: 1, ...}`, and arm AF's carries
  `af: fading_ban_rule.CONFIG`; a checkpoint line from another identity, or one without the five streams (`blinds`,
  `hands`, `game_end`, `af_changes`, `af_sales`), is refused. Chunks merge every stream. `record()` refuses to write
  into an existing `shop_baseline` folder unless `--overwrite` (not used in this pass).

## Acceptance before any panel row (plan steps 1-2; done before the freeze)

All on the Mac, in scratch clones of `~/jru/wt_launch` (d7b0e73) plus a bundle of this branch, interpreter
`~/jru/venvs/py-rust023` (official 0.2.3 wheel), models through a `runs/` symlink; `~/jru/wt_launch` itself untouched.
Script: `notes/decisions/rust_port/shop06/build/mac_tests.sh`. Logs: Mac `~/jru/shop06_work/`.
- **Tests** at a690e6d (after Sol code r1): `test_shop06_check.py`, `test_shop06_af.py`, `test_shop06_recorder.py` and the affected suites
  (`test_rs_shop_panel.py`, `test_panel_compare.py`, `test_shop05_panel_arms.py`, `test_shop05_search_rule.py`,
  `test_spectral_layer.py`, `test_shop_offers.py`): **136 passed, 4 skipped** (the known "needs the native module"
  skips, `test_spectral_layer.py` 438 and 549, as in shop05), exit 0 (`tests_a690e6d.out`). Covered: recorder on/off on
  ten 796xxx deals with shop04c_s1 (same (step, action, state hash) traces, rows, events, hand events); every recorded
  scalar field against a fresh `to_dict()` of the step it names (entry identity, pre-CashOut end values, a beaten Boss
  whose ante has already moved on, hands from `last_score`, game-end keys = `jokers_at_end`) on six shop04c_s1 games;
  entry, end and game-end boards in full (key, edition, sell value, stickers, nested ability) against boards built
  independently in the test, on forced games with a foil Popcorn and an eternal holo Ice Cream (whose live ability
  values change on the recorded boards); a forced loss on the last hand (hands left 0, chips below target) and a
  forced win (Ante 8 Small, Big, Boss = blinds 22-24 beaten, game end "won", gates pass); truncation by the cap in a
  shop and in a blind, dead ends in a blind and in a shop; an AF job resumed from its checkpoint returns all five
  streams and the AF counters unchanged and plays nothing; AF on real Popcorn / Ice Cream / Gros Michel cards in the
  stored Ante 5 shop and in an opened Buffoon pack, ante 3 / 4 / 7 / 8, a prior sale, changed decisions whose AF
  choice is a sale or a pack opening logged with that card's key; `greedy_pair` equal to two
  `predict` calls on every decision of three 796xxx games with shop04c_s1 (RNG and training mode unchanged) and on tie
  cases; exposure exit codes; merge, resume refusal and the no-overwrite guard.
- **Found and fixed before the freeze:** Sol code r1 (OBJECT): changed-decision logs now name the key of any targeted
  AF or baseline choice (sell, use, redeem, open, buy, pick), not only acquisitions; the recorder's boards, loss and
  win are checked as above. Mac tests: at 908bdf6 a step cap landing on the SelectBlind step left the
  entered blind without a row; since 53cce76 a blind entered on the game's last step gets its row (closed as truncated).
- **Gates on real games:** `shop06_check.py gates` on the 20 timing games (796801-796820, one win): PASS (304 blind
  rows, 632 hand rows).
- **Models:** shop04c_s1-3 `final.zip` match `notes/decisions/rust_port/shop05/start_models.sha256`; all three are
  `ShopHeadPolicy` with `sell_rule` None (so `greedy_pair` applies).
- **Code review:** fresh GPT-6.1-Sol council: r1 OBJECT (two blocking: changed-decision keys; full-board and forced
  loss/win acceptance), both fixed in f1e047b / a690e6d; r2 AGREE with no open objection on d2089fe
  (`notes/decisions/advisor/rust_port/shop06_code_sol_r{1,2}.md`). Earlier read-only review-diff:
  `notes/decisions/rust_port/shop06/build/review_diff_r1.md`. Only documentation changed after the tested a690e6d.

## The runs (plan step 5; owned by the run thread "shop06 runs"; Mac, official 0.2.3 wheel)

- **Checkout and interpreter:** `~/jru/wt_launch` reset to the frozen commit by a bundle fetch (clean before each pass);
  `~/jru/venvs/py-rust023/bin/python` (jackdaw 0.2.3 official wheel, sha256 cded1ff5...; the panel route of shop04c's
  recorded rows and shop05 step 1). Models: `runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_s{1,2,3}/final.zip`, sha256
  checked against `notes/decisions/rust_port/shop05/start_models.sha256` before each pass.
- **Commands** (after the freeze; from `~/jru/wt_launch` at the frozen commit, clean; PY =
  `~/jru/venvs/py-rust023/bin/python`; W workers from `scripts/machine.py` at launch (9 on 11 Nov), `--worker-threads 1
  --chunks 4`). Two passes per row, as shop05 step 1, because `--record` itself runs only the blinds-level arm-A check:
  1. **G1 play:** `$PY scripts/rust_shop_panel.py --agents shop04c_s1 --arms A --workers W --worker-threads 1 --chunks 4
     --out runs/shop06_panels/g1_<stamp> --fresh --offer-log` (300 games, no `--record`).
  2. **G1 gates:** gate 1 `$PY scripts/panel_compare.py --results runs/shop06_panels/g1_<stamp>/results.json --baseline
     data/jackdaw_0.2.3/shop_baseline --agents shop04c_s1 --arm A` (against `shop04c_s1+ownshop`, compared, never
     replaced); gates 2-3 `$PY scripts/shop06_check.py gates --results runs/shop06_panels/g1_<stamp>/results.json`.
     Any failure stops the pass: no recording, no strategy reading, no AF row; the recorder is fixed, an amendment row
     and a new code review come before any rerun, and the owner is told.
  3. **G1 record:** the pass-1 command without `--fresh`, with `--record --ownshop-name +ownshopG1` (every game from
     the checkpoint, none played; `--record` re-runs the arm-A check against per_seed.csv) -> folder
     `shop_baseline/shop04c_s1+ownshopG1` (blinds, hands, game_end beside the usual files). No per_seed row changes.
  4. **AF play** (only after 1-3 passed): `$PY scripts/rust_shop_panel.py --agents shop04c_s1 shop04c_s2 shop04c_s3
     --arms AF --workers W --worker-threads 1 --chunks 4 --out runs/shop06_panels/af_<stamp> --fresh --offer-log`
     (900 games).
  5. **AF record:** the pass-4 command without `--fresh`, with `--record --entry "entry 46"` -> rows
     `shop04c_sK+shopAF` in `data/jackdaw_0.2.3/` (per_seed, eval_summary, eval_histogram) and folders
     `shop_baseline/shop04c_sK+shopAF` (with af_changes.csv and af_sales.csv). Existing folders are never overwritten
     (`record()` refuses).
- **Heartbeat and wake:** before pass 1 starts, a T3 heartbeat (`schedule_task`, about 2 h, bound to the run thread)
  and a completion wake on each pass's exit; deleted when the results are written up. `--out` resumes per game after a
  crash or reboot; a resume is logged as an amendment row (no substance change).
- **Stop rules.** None on results (nothing trains). A crash capture or a refused action stops the pass for diagnosis;
  games already played stay in the checkpoint.

## Verdict tools (frozen with this file)

- Exposure first: `scripts/shop06_check.py exposure --agents shop04c_s1 shop04c_s2 shop04c_s3` on the recorded
  `+shopAF` folders (>= 30 games with `af_changed > 0` per copy; any copy below -> INADEQUATE EXPOSURE, statistics
  descriptive).
- Primary (only when every copy is exposed): `~/jru/venvs/py-rust023/bin/python logs/shop01c_primary.py --arm shop04c
  --suffix +shopAF --base shop04c --data data/jackdaw_0.2.3/per_seed.csv`.
- Review before acting on a HELPS: churn (joker sales per game, round trips, as `step1_sales_review.py`), replacements
  (keys bought instead; xMult count on recorded boards), dead ends, truncations, step-asides, invariant violations, and
  the prior-sales games; any gain through an engine loophole does not count.
- Readouts (descriptive): `scripts/shop06_check.py readout` (G1 on shop04c_s1+ownshopG1; AF per copy; `--pair-with`
  the G1 results for s1 only).

## Budget (measured; actual costs recorded)

- Measured (step 2; 20 non-panel deals 796801-796820, shop04c_s1 arm A, 10 workers): with the recorder (53cce76)
  14.0 s wall, 78.1 s CPU; without it (d7b0e73) 13.7 s, 73.5 s: the recorder costs about 6% CPU and changed no game
  (same summaries). About 3.9 CPU-s per game.
- Expected at 9 workers (`scripts/machine.py` on the Mac, 11 Nov): G1 play about 3 min; AF play (900 games) about
  8-10 min; record passes play nothing (seconds). Under the plan's 44-minute estimate. Actual times go in the log.

## Not in this experiment

Unmasking joker reordering (next pass, owner round 7 Q6); the owner's late buys (Constellation, Campfire, Baseball Card,
Blueprint) as features or rules; saved-state continuations; a board x hand-player 2x2; any other rule on the panel; a
logit-penalty form of the ban; any training. A HELPS returns to the owner as a proposal.

## Disclosures

- Exposure proxy before the runs (Sol plan r3.2): games per copy with an Ante 4-7 Popcorn or Ice Cream acquisition in
  the recorded arm-A events: 74, 74 and 84 of 300 (an upper-bound opportunity proxy, not the frozen counter).
- The recorder's field names were read from the engine source and first exercised by the Mac acceptance tests above.
- The G1 row and the AF rows play the panel deals the shop04c copies were already evaluated on (the recorded arm-A rows
  are the control); no new deals are drawn.
