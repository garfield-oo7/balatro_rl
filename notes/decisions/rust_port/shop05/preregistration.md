# shop05 on jackdaw 0.2.3: pre-registration (money-aware shop search)

Written 11 Nov 2026 by the shop05 build thread (mcp:cafed2a4) from the approved plan `notes/decisions/shop05_plan.md`
(Sol plan council r2 AGREE, 082a69e; section 4b is binding), the facts `notes/decisions/shop05_facts.md` and the owner's
round-6 answers with their planning correction (`notes/decisions/owner_questions.md`, round 6). Approval: the owner
delegated it to a fresh GPT-6.1-Sol freeze review ("Don't need my approval, go through a sol review", 11 Nov; reviews
`notes/decisions/advisor/rust_port/shop05_freeze_sol_r*.md`; AGREE with no open objection passes, at most 3 rounds, then
the owner). At the freeze this file's sha256 and commit go into `preregistration.sha256` and the campaign log
(`notes/decisions/jackdaw_rust_upgrade_campaign.tsv`) **before any AM or AR row is played**. Every later change is a
dated amendment row written before it takes effect; a change of substance (arms, seeds, rule, cap, verdict rule, branch,
evaluation route, budget) goes to the owner first. Times: the log in UTC, the owner in SGT.

## Question and hypothesis

**Question.** Does making the agent keep acting in the shop while it holds idle money (Antes 4-7, money at or above the
$25 interest cap after a reroll) raise blinds beaten?

**Hypothesis** (Sol, shop04 results r1). The late-game bottleneck is finding upgrades while holding ample cash, not
rare-card exposure. For: about 60% of games end at Antes 5-6; the agents hold $63-66 at the Ante 5 shop and about $100
at Ante 7 (`notes/decisions/rust_port/shop04/results/failure_readouts.txt`). Against a simpler story: when an affordable
upgrade by shop C's judgement was on display, the agent bought it 86-92% of the time (offers check on shop03); that
check saw only the offers the agent's own choices displayed. This pass measures the outcome first, without training
(step 1), and trains only if that test helps (step 2).

**What the rule is called.** AM is *a bounded requirement to take another shop action*, not "forced rerolls": the agent
may satisfy it with a buy, a sale, a consumable use or a pack. A HELPS is not proof that rerolls alone helped; the
action-kind readout stays. Never a reward term: the rule is an action-mask constraint, disclosed as part of the recipe.

## The rule

### Verbatim from the plan (`notes/decisions/shop05_plan.md` section 2, lines 22-40, as approved at 082a69e)

<!-- BEGIN VERBATIM shop05_plan.md section 2 -->
Define for a shop decision: `ante in 4..7`, `price` = the current reroll price (base $5, +$1 per paid reroll this
round; 0 when a free reroll is available), `rich` = `dollars - price >= 25` (dollars, not spendable dollars: interest is
computed on dollars; facts H3), `k` = number of actions the agent has taken in this shop visit while the rule bound.

- **AM, mask form (drives the branch).** The rule binds when `ante in 4..7 and rich and k < 5`. While it binds,
  NextRound (leave shop) is masked out; every other legal action stays legal. The agent picks freely (reroll, buy, sell,
  use, open a pack). Each action taken while it binds increments `k`. With `k = 5` the rule releases for the rest of the
  visit. Not active in pack_opening. If NextRound is the only legal action, the rule does not bind (no dead end).
- **AR, swap form (secondary, descriptive).** At test time only: when the model picks NextRound while
  `ante in 4..7 and rich and r < 5` (`r` = rule rerolls this visit), a Reroll is executed instead. Hook after
  `model.predict` (`scripts/rust_scripted_shop.py:1003`, facts A3, H2). Cannot be trained (PPO would store an action
  that never ran), so it never drives a decision.
- Cap 5: from $63 at the $25 floor, money allows exactly 5 rerolls at base price ($5+6+7+8+9); from $100, 8 (facts H3).
  One cap for every row; no second cap.
- Review triggers (not stop rules) in AM rows: sells of jokers taken while the rule binds; more than 10% of rule-bound
  actions being sells is reported and examined game by game before any branch decision is acted on.
- Recording: every rule-bound action in the events.csv `rule` column (`AM` / `AR`), a per-visit count of rule-bound
  actions, the rule's parameters in `identity()`, and the offers shown after every reroll as keys and costs only
  (`offers=` passed to `play_seed`; facts B; not valued by shop C, which would cost 2.7x a panel).
<!-- END VERBATIM -->

### Clarifications of the implementation (version 1, `scripts/shop_search_rule.py`; tested; none changes the rule)

- The `offers=` hook named in the verbatim text is historical: `offers=` runs the shadow shop C valuation
  (`rust_scripted_shop.py:967-988`). Production uses the tested light path `--offer-log` / `offer_log=` (keys, costs,
  sort_ids; no valuation), as Sol plan r1.6 required. AR swaps only when a Reroll is legal; otherwise the model's
  NextRound stands. AM also does not bind when NextRound is not offered at all (nothing to mask). The review trigger is
  applied as stated under step 1 below: every rule-bound joker sale is examined and reported, and the 10% share is an
  extra aggregate flag (Sol plan r1.3).
- The rule as the code implements it, restated in full (same rule, with the implementation's details):

For a shop decision: `ante in 4..7`; `price` = the current reroll price (base $5, +$1 per paid reroll this round; 0 while
a free reroll is available, `current_round.free_rerolls > 0`; D6 Tag's reduced base is read from `current_round.reroll_cost`);
`rich` = `dollars - price >= 25` (dollars, not spendable dollars: interest is computed on dollars, and Credit Card's
credit line is not cash); `k` = the number of actions taken in this shop visit while the rule bound.

- **AM, mask form (drives the branch).** The rule binds when `ante in 4..7 and rich and k < 5` and a legal action other
  than NextRound exists. While it binds, NextRound (leave shop) is masked out; every other legal action stays legal. The
  agent picks freely (reroll, buy, sell, use, open a pack). Each action taken while it binds increments `k`. With
  `k = 5` the rule releases for the rest of the visit. Not active in pack_opening. If NextRound is the only legal action
  (or is not offered), the rule does not bind (no dead end).
- **AR, swap form (secondary, descriptive).** Test time only: when the model picks NextRound while `ante in 4..7 and
  rich and r < 5` (`r` = rule rerolls this visit) and a Reroll is legal, a Reroll is executed instead. It cannot be
  trained and never drives a decision. **No promotion of AR if AM fails; no change of cap.**
- **Cap 5**, one cap for every row (from $63 at the $25 floor, money allows exactly 5 rerolls at base price $5+6+7+8+9;
  from $100, 8).
- **Counter semantics (Sol plan r1.3, tested).** `k` resets once per real shop visit (the phase enters `shop` from outside
  `shop`/`pack_opening`); it survives shop -> pack_opening -> shop; OpenBooster taken while bound counts once; nothing
  binds or counts inside the pack; it survives money dropping below eligibility and rising again. Same code
  (`VisitCounter`, `am_binds`, `am_mask`, `ar_swap`) in the panel arms (`rust_scripted_shop.ShopController`, arms AM and
  AR) and in training (`shop_search_rule.SearchLayer` around `NativeVecEnv`), one counter per vector env, reset at every
  new episode (autoreset) and implicitly by a crash recovery (episodes restart). Ordinary rewards and step accounting for
  every executed action; rule actions count toward the engine's 600-step cap.
- **PPO contract (training).** The mask is applied before the policy samples (`env_method("action_masks")` returns the
  restricted mask), so the stored action and log-probability are those of the executed action; the layer asserts that
  NextRound is never taken while bound. Training AM is off unless `--am-rule` is given.
- **Disclosures (Sol plan r1.3).** The money test guarantees only that the *available reroll* keeps $25, not that every
  allowed buy does: buys may go below $25 or into Credit Card debt. $25 is the fixed default interest cap, not raised by
  vouchers (Seed Money, Money Tree). A gain through an engine loophole does not count.
- **Recording.** Every rule-bound action has `rule` = `AM` (or `AR`) in events.csv; per visit `rule_actions` in
  visits.csv; per game `am_bound`, `am_visits_bound` and the kinds `am_reroll`, `am_buy`, `am_sell_joker`,
  `am_sell_consumable`, `am_use`, `am_open`, `am_other` (`ar_*` for AR) in runs.csv; the rule's configuration in every
  AM/AR identity (`search`); in training, `am/*` per episode in TensorBoard and the manifest's `search_layer` (config and
  module sha256). **Offers** (light log, `--offer-log`, `offers.csv`): every card, pack and voucher each shop decision
  shows, as key, set, cost, sort_id, edition, slot, with seed, step, visit and the action that led there (`after` =
  "<type>:<rule>"); bought rows carry the same identity. No valuation, no shadow shop C. Keys and costs alone never
  support a claim of "upgrades found".

## Crash guard (every arm, both routes; version 1)

Under a forced-selection boss (The Cerulean Bell), a **card-targeted UseConsumable** entry (ordinary targeted entries
and the expanded Aura entries) is masked when the forced card is not among its targets and `len(distinct targets) + 1 >
max`, `max` = `min(consumable_target_info max, 5)`, Aura 1. Untargeted entries are never touched; the table, its indices
and RNG draws are unchanged; no forced card means no change. Python `balatro_wrappers.bell_guard`, native
`table::wrapper_mask` (`balatro_native.BELL_GUARD_VERSION` = 1). Proven: for all 21 stock card-targeted Tarots and
Spectrals plus Aura and Mars on the shop04 crash state, the mask bit equals the engine's acceptance on both routes
(`tests/test_shop05_bell_guard.py`); natural fixtures 3,588 records unchanged (Mac); the injected-fixture reference
changed only in its Bell-overflow case (44 UseConsumable bits 1 -> 0). Every panel identity carries `bell_guard: 1`,
every training manifest the module's guard version.

**Disclosure.** shop05's control is not bit-for-bit shop04c's recipe: it differs in Bell states (the Ante 8 boss) only.
Step 2's primary is clean (both arms carry the guard); "shop05c minus shop04c" mixes 1M more steps with the guard.

## Acceptance before any step-1 row (plan step 2; done before the freeze)

Arm A of shop04c_s1/s2/s3 replayed on the 300 panel deals with the guard in, into a new folder with no cached games
(`rust_shop_panel.py --fresh --offer-log`, no `--record`), from `~/jru/wt_launch` at 7f63346 on the official 0.2.3 wheel;
compared with the recorded rows (`data/jackdaw_0.2.3/shop_baseline/shop04c_sK+ownshop/`, kept unchanged) by
`scripts/panel_compare.py`: exactly deals 100000-100299 once each per copy on both sides (900 (copy, deal) pairs), every
recorded runs.csv column, every events.csv and hand_events.csv column in order per deal, every visits.csv column except the
timing fields `valuation_seconds` and `decision_seconds`, no rows outside the range, arm A's `rule_actions` 0, model
sha256, engine and flags equal. Result: see "Work before the freeze". Any difference would have stopped the pass.

## Step 1: AM at test time on the shop04c finals (no training)

- **Models:** `runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_sK/final.zip`, K = 1, 2, 3 (sha256 in
  `start_models.sha256`). These copies were never trained with AM: step 1 asks whether AM at inference helps *these
  copies*. A failure does not show that a trained AM cannot help.
- **Deals and route:** panel deals 100000-100299, greedy, jackdaw 0.2.3 official wheel (`~/jru/venvs/py-rust023`), from
  `~/jru/wt_launch` at the frozen commit (clean). Arms: A (the accepted replay, recorded as the plain rows' equal), AM, AR.
- **Commands** (after the freeze; 12 workers from `scripts/machine.py`; from `~/jru/wt_launch` at the frozen commit,
  clean). Two passes, because `--record` itself runs only the blinds-level arm-A check:
  1. Play: `~/jru/venvs/py-rust023/bin/python scripts/rust_shop_panel.py --agents shop04c_s1 shop04c_s2 shop04c_s3
     --arms A AM AR --workers 12 --worker-threads 1 --chunks 4 --out runs/shop05_panels/step1_<stamp> --fresh
     --offer-log` (no `--record`; one job per copy and arm, 2,700 games).
  2. Check arm A: `scripts/panel_compare.py --results runs/shop05_panels/step1_<stamp>/results.json --baseline
     data/jackdaw_0.2.3/shop_baseline --agents shop04c_s1 shop04c_s2 shop04c_s3 --arm A` against the recorded shop04c
     files (as in acceptance). Any difference stops the pass (no recording) and goes to the owner.
  3. Record: the same command as pass 1 without `--fresh`, with `--record --entry "entry 45"`. Every game is taken from
     pass 1's checkpoint lines (identity equal, offers included) and none is played (tested:
     `tests/test_panel_compare.py::test_record_pass_resumes_every_game_with_its_offers_and_plays_nothing`). `--record`
     runs the existing arm-A check (blinds equal to the plain rows on all 900), then writes rows `shop04c_sK+shopAM`
     and `shop04c_sK+shopAR` into `data/jackdaw_0.2.3/` (per_seed, eval_summary, eval_histogram) and events, visits,
     runs, hand events and offers (`offers.csv`) for every arm under `shop_baseline/`.
  The old `shop_baseline/shop04c_sK+ownshop/` files are rewritten by pass 3 (same rows, plus the new `rule_actions` visit
  column and `offers.csv`); the originals stay in git at 7f63346 (and every earlier commit since shop04's results) and
  were proven equal to the new arm A in acceptance and in pass 2.
- **Passive recording continues in every panel** (Sol plan r1.7): events.csv keeps every shop-phase action with its key
  (OpenBooster, PickPackCard of Spectral packs included), `HandEventWrapper` keeps hand-phase SellJoker / UseConsumable
  with keys and editions, crash capture stays armed. Nothing of shop04's recording was removed.
- **Primary (decides the branch):** AM minus A, paired per deal within copy, copies-mean with 95% CI 1.96 x sd /
  sqrt(300): `~/jru/venvs/py-rust023/bin/python logs/shop01c_primary.py --arm shop04c --suffix +shopAM --base shop04c
  --data data/jackdaw_0.2.3/per_seed.csv --out notes/decisions/rust_port/shop05/results/step1_primary.txt`. Rows:
  treatment `shop04c_sK+shopAM`, control `shop04c_sK` (the plain greedy row, equal to arm A on every deal by the arm-A
  check). The tool now refuses duplicate deals and any set other than exactly deals 100000-100299 (input validation;
  same output on valid data, checked on both shop04 contrasts). **HELPS:** all three pairs present and the CI above 0.
  **HURTS:** CI below 0. Otherwise **NO MEASURED READING**, reported as its interval. Missing-copy rule as shop04: a
  copy's pair absent (job failed, not rerun) is named and left out; HELPS needs all three pairs. Per-copy differences
  are reported. The interval is over panel deals for these three copies, not over future training copies.
- **Secondary (descriptive, never decides):** AR minus A (same tool, `--suffix +shopAR`); per-ante pass rates; money at
  shop entry and rerolls per visit by ante; rule-bound actions per visit and their kinds; the share of rule-bound visits
  where an offer shown after a rule reroll was bought (offers.csv `after` = "5:AM" and a bought row with that sort_id);
  panel wins; dead ends, truncations (600-step cap) and pack openings per arm.
- **Review triggers (before any branch decision is acted on; not stop rules):** every rule-bound joker sale is examined
  game by game and reported; a share of rule-bound actions that are sales above 10% is an extra aggregate flag. Action
  kinds, packs, dead ends and truncations are reviewed before a HELPS is acted on; a gain through an engine loophole does
  not count.
- **Branch rule.** Primary HELPS -> step 2 (after the review triggers are reported). NO MEASURED READING or HURTS -> stop,
  write up, bring it to the owner; no training. AR, the cap and the antes are not changed after seeing step-1 results.
- **Heartbeat and wake:** before pass 1 starts, a T3 heartbeat (`schedule_task`, about 2 h, bound to the thread that
  runs step 1) and a completion wake signal on the panel's exit; the heartbeat is deleted when step 1 is written up.
- Advisor round on the result (campaign protocol step 6); lab-notebook entry 45 interim.

## Step 2 (only on step-1 HELPS): trained AM vs plain continuation

**Disclosure (Sol plan r2 (a)).** Step 2 is a gate-selected continuation evaluated on the same reused panel deals; it is
not independent confirmation on unseen deals.

| | shop05c_sK (control) | shop05m_sK (AM trained) |
|---|---|---|
| start | `runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_sK/final.zip` (sha256 in `start_models.sha256`) | same |
| step counter at start (read from the zip) | s1 3,003,392; s2 3,002,992 (shop04c_s2's recovery in shop04: resumed from 2,552,432, about 46k steps and its TRAIN2x deals restarted); s3 3,003,392 | same |
| trainer flags (as the lane composes them) | `--init-from <start> --shop-actions --discard-menu --actions 640 --seed-in-prefix --native --native-threads 4 --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2 --timesteps START+1000000 --seed K --run-name shop05c_sK` | the same plus `--am-rule`, `--run-name shop05m_sK` |
| training seeds | 1, 2, 3 | 1, 2, 3 |

- **Correction found while building** (plan step 5 said START 3,002,432 and `--timesteps 4002432` for all copies, from
  facts E "by the same convention"): the trainer anchors checkpoint milestones at the start zip's own counter
  (`train_ppo_baseline.py` `milestone_anchor`), and the three shop04c finals end at different counters. With one nominal
  START the lane's gates would wait for checkpoint names that never exist. So START is each copy's own counter and
  TOTAL = START + 1,000,000 (the plan's "1M steps each"); whole rollouts of 2,560 steps, so a copy ends at START +
  1,000,960 (391 rollouts) unless interrupted. Milestones START + k x 50k; gates at START + 250k / 500k / 750k
  (s1, s3: 3,253,392 / 3,503,392 / 3,753,392; s2: 3,252,992 / 3,502,992 / 3,752,992). `reevaluate.ROWS` registers the
  finals and these checkpoints (`SHOP05_START`).
- **Engine:** native route, shop05 module balatro_native `_native.abi3.so` sha256
  `c3ba911872c3b3e3dad8a04c1cf29b1a2deefe6d670e7cf0fbd63771d4f99a71`, built once from a clean clone of 03a772d (native
  tree 3407e4f1, unchanged at the frozen commit), venv `~/jru/shop05_work/module/venv` (jackdaw 0.2.3+scoreapi.597d581,
  `_core` 1daf7510, the campaign's), recipe `module/build.sh`. The shop04 campaign venv (c25bdbf6) is not used. Every
  manifest records the module sha256, guard version, repo commit, native tree, not dirty, `init_from` sha256 and, for
  shop05m, `search_layer`.
- **Training deals:** `--seed-in-prefix` as shop04: env i of copy K deals `TRAIN<K>x<i>_<counter>`, the counter from 0 in
  each new run folder; both arms of copy K play the same deal names and diverge after the first differing action.
- **Machine, lanes, launch:** MacBook only; three lanes K = 1, 2, 3; lane K trains shop05c_sK, then shop05m_sK.
  Launch from `~/jru/wt_launch` at the frozen commit: `bash notes/decisions/rust_port/shop05/build/launch_mac.sh <frozen
  sha>` (preflight: HEAD = frozen commit, clean, module sha c3ba9118, run folder `runs/jackdaw_0.2.3+scoreapi.597d581`,
  start models and drift states against `start_models.sha256`, no lock, one launcher). Lane script
  `scripts/shop05_mac_lanes.sh` (shop04's with the changes listed in its header). Crash recovery of lane K:
  `RECOVER=1 bash .../launch_mac.sh <frozen sha> K` after the amendment row; it resumes the latest milestone checkpoint
  into the same run and runs every gate not yet passed. Watcher: `notes/decisions/rust_port/shop05/build/watch_lane.sh K`
  per lane attempt, plus a T3 heartbeat (`schedule_task`, about 2 h, bound to the run thread).
- **Stop rules (per seed, run by the lane; shop04's):** S1-S3 at the three gates from the run's own reference window
  START + (20k, 50k] (training blinds 1.5 below the reference; agent steps per episode above 1.5x; truncations above 1% of
  episodes since the previous check); update health at the gates within the first 500k (mean approx_kl of the last 12
  updates above 0.02, or clip fraction above 0.15; fewer than 12 recorded updates is a broken check); the inverse trunk
  gate at each gate and on the final model. A fired rule stops that seed (`<RUN>_gate_<name>.fired`, folder
  `<RUN>_sK_stopped_<step>`), then diagnosis, an advisor round and the owner; the seed is reported and counts against
  robustness, never replaced quietly. A fired file blocks later starts of that arm until an amendment and `.waived`.
- **Monitoring (not stop rules):** per-episode `am/*` (shop05m); rule-bound sells per episode; entropy and critic curves
  against shop04c's; hand-play drift; pack openings, rerolls and card buys per the protocol's early-warning signs.
- **Primary verdict (step 2):** M_on minus C_off: `shop05m_sK+shopAM` minus `shop05c_sK`, paired per deal, copies-mean
  CI, same tool: `logs/shop01c_primary.py --arm shop05m --suffix +shopAM --base shop05c --data
  data/jackdaw_0.2.3/per_seed.csv`. HELPS / HURTS / NO MEASURED READING and the missing-copy rule as step 1.
- **Attribution (secondary, frozen cells, Sol plan r1.5 and r2 (b)).** Rows: **M_on** `shop05m_sK+shopAM` (rust_shop_panel
  `--arms AM`), **M_off** `shop05m_sK` (plain greedy row, `reevaluate.py`), **C_on** `shop05c_sK+shopAM`, **C_off**
  `shop05c_sK`. Contrasts, each with the copies-mean CI: C_on - C_off (test-time rule on the control), M_on - C_on
  (training at fixed rule), M_off - C_off (training without the rule at test), M_on - M_off (the rule on the trained
  copy), and the per-deal interaction (M_on - M_off) - (C_on - C_off), computed, not assumed zero. A small script
  (`results/attribution.py`) reads per_seed.csv and asserts each contrast reads the
  intended agent names and exactly deals 100000-100299 per copy, duplicates refused. Frozen with this file:
  `notes/decisions/rust_port/shop05/results/attribution.py`; on shop04's rows (`--m shop04s --c shop04c --rule +shopAS`)
  it reproduces `shop04/results/attribution.txt` number for number and computes an interaction of 0 on every deal
  (`results/attribution_proof_shop04.txt`).
- **Other secondaries:** shop05c minus shop04c (arm A; "more training", guard disclosed); checkpoint rows at 250k / 500k /
  750k: `shop05c_sK@<tag>` plain (mask mode off) and `shop05m_sK@<tag>` plain (off) plus `+shopAM` (on), stated per row;
  **win panel** on deals 400000-402999 for M_on and C_off finals (rust_shop_panel `--arms AM` / `--arms A`, `--out` a new
  folder, never `--record`, exported with `scripts/export_win_panel.py`), Wilson 95% interval per copy, pooled counts
  descriptive only, 5% interim milestone, never chooses a model; hand-play drift; entropy and critic curves; rule-bound
  sells; failure readouts as shop04 (per-ante pass rates, money at entry, rerolls per visit). Nothing selects a copy or a
  checkpoint.
- Advisor round after each finished run and evaluation (protocol step 6), a completion wake signal per lane and the
  heartbeat.

## Budget (measured where possible; actual costs recorded)

| Job | Estimate |
|---|---|
| Acceptance replay (done) | 900 games, about 4 min on 12 workers |
| Step 1: arms A, AM, AR x 3 copies | 2,700 games, about 15 min on 12 workers |
| Step 2 training (if HELPS): 6 copies x 1M, 3 lanes | about 1 h (throughput smoke: see "Work before the freeze") plus gates |
| Step 2 panels: plain rows (6 finals + 18 checkpoints), AM rows (6 finals + 9 shop05m checkpoints), arm A check | about 13,000 games, about 1 h |
| Step 2 win panel: 2 cells x 3 copies x 3,000 | 18,000 games, about 2 h on 12 workers |

## Work before the freeze and what it found

- **Facts step** (plan step 0): Mac `~/jru/wt_launch` restored after a byte-identity check (48 files); Ankh case answered
  (`facts/ankh_100153.txt`: 4 of 5 slots used, no Negative); shop04 entropy and critic curves healthy
  (`facts/curves_readout.txt`); jackdaw bug draft corrected, Sol r1 OBJECT -> r2 AGREE, ready for the owner to post.
- **Build** (plan step 1): blast radius (`blast_radius.md`); tests first; review-diff (`review_diff_r1.md`, fixes 66d562b);
  Sol code review r1 AGREE (`advisor/rust_port/shop05_code_sol_r1.md`, two hardening items fixed in 7f63346). Linux:
  shop05 tests and cargo pass; Mac (trial module = the shop05 module): natural fixtures 0 differences, 151 native tests pass.
- **Regression suites for the other arms** (the ShopController and play_seed hooks run for every arm):
  `tests/test_rs_shop_panel.py`, `test_shop_offers.py`, `test_spectral_layer.py`, `test_rs_shop_decisions.py`,
  `test_rs_scripts.py`, `test_rs_first_campaign.py`. Run on the Mac (Linux took over 3 h on the shop-decisions file
  alone; its partial results agree: shop_panel 7, shop_offers 3, spectral_layer 26 passed, then stopped) from a clean clone
  at d24145f with the official-wheel venv `~/jru/venvs/py-rust023` (Python 3.13), 23:04:42-00:27:18Z, logs in Mac
  `~/jru/shop05_work/suites/`. Per-file pytest summaries: rs_scripts 8 passed; spectral_layer 22 passed, 4 skipped
  (expected: "needs the native module (Mac campaign venv)", lines 438 and 549; all 26 pass on Linux, above); shop_offers
  3 passed; rs_shop_panel 7 passed; rs_shop_decisions 21 passed (1h22m); rs_first_campaign 3 failed, 20 passed.
  Diagnosis of the 3 failures: (a) two (`test_control_verdict_leaves_out_a_pair_whose_control_stopped`,
  `test_shop04_primary_with_the_arm_suffix_pairs_and_leaves_out_a_stopped_copy`) were caused by this build: the new
  exact-deal-range check in `logs/shop01c_primary.py` (default `--panel-offset 100000`) refused those tests' deliberately
  non-panel identifiers 796701-797000. Fix: the two tests pass `--panel-offset 796701`; no script change. (b) one
  (`test_lane_fails_closed_when_a_required_milestone_is_missing`) predates this build and is Mac-only: the test sets
  `PY=/bin/true`, which macOS does not have (`/usr/bin/true` only), so the check exits 127. After the fix: Mac 22 passed,
  1 failed (that test only); Linux (`~/.cache/jdvenvs/py-rust023`) 23 passed.
- **Acceptance** (plan step 2; campaign log 21:05:13Z): PASSED. `~/jru/wt_launch` at 7f63346 (clean), 12 workers,
  900 games in about 5 min (21:00:09-21:05:13Z). `panel_compare.py`: IDENTICAL for shop04c_s1, s2, s3 (21 runs columns,
  all event and hand-event columns in order, 19 visit columns; exactly the 300 deals once each; `rule_actions` 0;
  model, engine and flags equal; new identity key `bell_guard` 1). Mean blinds 13.92 / 14.17 / 14.37, wins 4 / 3 / 1, as
  recorded. With the offer log on (47,766 / 52,234 / 50,259 offer rows), so logging changes no game. Output:
  Mac `~/jru/shop05_work/acceptance/armA_20261110T210009Z/`.
- **Throughput and lane smoke** (4b; 21:05:59-21:13:24Z): the step-2 lanes from a separate clone at fb019fb
  (`~/jru/shop05_work/smoke/wt`, start models linked read-only, hashes checked), three lanes side by side, both arms,
  102,400 steps per copy, gates every 50k (`LANE_STEPS=102400 GATE_EVERY=50000`). shop05c 573 / 589 / 583 steps/s,
  shop05m 528 / 535 / 533 (the layer costs about 9%); about 30-32 min per 1M-step copy, about 1 h 5 min per lane (two
  arms) plus gates. All six copies: every gate passed (untrunk, health, stop at both milestones, untrunk final),
  `lane_done`; milestones named from each copy's own anchor (s1, s3 3,053,392 / 3,103,392; s2 3,052,992 / 3,102,992);
  manifests: module c3ba9118, native tree 3407e4f1, not dirty, guard 1, `init_from` = the shop04c_sK hash, shop05m with
  `search_layer` (cap 5). **Observed in the shop05m smoke** (training, sampled actions, about 100k steps from the shop04c
  finals): 14.7 rule-bound actions per episode, of which rerolls 6.6, buys 4.1, joker sales 2.6, uses 1.1, pack openings
  0.3, in 4.7 bound visits. Joker sales while bound are the review trigger above, and the aggregate flag has
  already fired in this smoke (2.6 of 14.7, about 18% of bound actions, above 10%; sampled training, not the greedy
  step-1 panel). Step 1's readouts say so, examine and report the sales game by game and the loophole risk before any
  branch decision is acted on, and never describe AM as rerolls alone. Smoke runs live only in the smoke clone; none supplies weights or a
  row to any result (their deal names `TRAIN<K>x*` are the production ones; the production copies replay them from
  counter 0).

## Not in this experiment

No scored shop, late-game starts, Spectral arm or pack rules, Ghost Deck, reward change, port-backlog work, pushes, posting
of the bug report by an agent, Fable sub-agents.

## Disclosures

- Panel deals 100000-100299 have been played by every earlier agent of this project and were used to choose this pass's
  direction (shop04 results); step 2 reuses them.
- Build games: AM/AR tests used one injected Ante 5 shop state (from shop04s_s2 deal 100153's replay) with stub policies,
  seeds 796961 and 796981-796982; a Linux training smoke of 8,192 steps from shop02_s1 with `--am-rule` (deal names
  `TRAIN9x*`, run moved to `/tmp/shop05_smoke/`); the Mac lane smoke above; none supplies weights or a row to any
  result. The acceptance replay played the panel deals with arm A only.
