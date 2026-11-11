# shop08 plan: learned joker reordering in the shop, trained by a +1M continuation (branch A)

Written 12 Nov 2026 by a planning sub-agent of the shop08 questions thread (mcp:6420cdba). Read-only on the Linux box at
76d00c5 (cat, grep, sed, git log); no Python, tests, builds or Mac access. Inputs: facts `notes/decisions/shop08_facts.md`
(Sol facts r1 OBJECT, fixed; r2 AGREE: `advisor/rust_port/shop08_facts_sol_r{1,2}.md`); owner round 9 and its follow-up
(`notes/decisions/owner_questions.md:350-352, 361-370`); the shop05 and shop07 pre-registrations and plans.

**Status: draft for the Sol plan council, then the owner's approval.** **The build waits for two owner answers:**
(1) round 9 follow-up 3a (`owner_questions.md:370`, still unanswered: branch A by the "otherwise A" clause fixed before
the LH result; LH's lower CI end +0.233 is not above +0.311, `shop08_facts.md:319-320`); (2) approval of this plan.
Nothing is built, trained or played before both.

Line numbers: `shop08_facts.md` at 76d00c5; code at 76d00c5 (`native/` unchanged since bffd3d8, `shop08_facts.md:7-10`).

## 1. What and why

- **What.** Let the agent move its own jokers in the shop, describe each move to the shop head, and train it for 1M more
  steps from the shop04c finals. Compare it with a plain 1M-step continuation from the same finals. Both arms are
  evaluated with AO (the scripted joker-order rule from shop07) firing at shop exit.
- **Why.** AO alone, a test-time rule on the shop04c finals, beat arm A by +0.311 blinds per game (CI +0.205 to +0.417;
  `owner_questions.md:330`). Joker order matters. The agent cannot move jokers today: joker swaps are masked on both
  routes (`shop08_facts.md:36-45`), and every swap row is all zero, so the shop head cannot tell swaps apart
  (`shop08_facts.md:47-52`). The owner asked to unmask joker moves for Blueprint (`design_ideas.md:111-112`) and chose
  learned reordering as branch A (`owner_questions.md:351`). Training is allowed: +1M steps per copy, 3 copies per arm,
  no reward terms (`owner_questions.md:350`). AO stays on at evaluation in every later arm (`owner_questions.md:352`).
- **How it moves toward wins.** About 60% of games end at Antes 5-6 with full boards (`shop07_plan.md:19-20`). A policy
  that orders its board, places copy jokers and buys with order in mind may clear more of those blinds. AO already
  fixes the order at most late exits, so the gain this pass can show is what training with swaps adds on top of AO.

## 2. Hypothesis and controls

**Primary hypothesis (one).** The whole trained recipe beats a plain +1M continuation. The recipe is: shop-only joker
swaps unmasked, a swap description in the shop rows, a per-visit swap cap, and +1M steps of continuation training from
the shop04c finals. Both arms are evaluated greedily on the 300 panel deals, with AO firing at shop exit after the
agent's own swaps. Measure: blinds beaten per game, treatment minus control, paired by deal.

**What the result measures (scope).** It measures the full recipe on top of AO, not isolated ordering skill
(`shop08_facts.md:107-114`). At eligible exits (Antes 3-8, greedy NextRound) AO moves the board into its S-maximal,
minimum-P set. A learned order survives only within that set, on AO's no-op boards (Baseball, Dagger, more than 6
jokers, fewer than 2) and outside AO's scope (Antes 1-2, order during a visit) (`shop08_facts.md:90-100`). Training
also updates the whole model (`shop08_facts.md:111-114`): buys, sales, exit timing, hand play and the boards AO receives
can all change. A HELPS says "this recipe, with AO at evaluation, beats plain continuation with AO". It does not say
"the agent learned to order jokers better than AO".

**Primary control.** Plain +1M continuation of the shop04c finals: 3 copies, the same start models, budget,
hyperparameters, native module, deal-stream convention and panel; swaps stay masked; evaluated with AO on
(`shop08_facts.md:299-303`; Sol facts r1 recommendation (a), `shop08_facts_sol_r1.md:25`). This is shop05's step-2
control recipe (`rust_port/shop05/preregistration.md:182-188`) under new run names.

**Secondary baseline (descriptive).** The recorded `shop04c_sK+shopAO` rows: "better than today's system". This
difference mixes the recipe with 1M more steps of training. It is never called the treatment effect
(`shop08_facts.md:301-303`).

## 3. Design

### 3.1 Arms and names

| | Control `shop08c_sK` | Treatment `shop08r_sK` |
|---|---|---|
| Start | `runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_sK/final.zip` (sha256 in `rust_port/shop05/start_models.sha256`) | the migrated zip `shop08r_init_sK.zip` made from that file (section 3.5), its sha256 frozen with the parent's |
| Trainer flags | shop05c's: `--shop-actions --discard-menu --actions 640 --seed-in-prefix --native --native-threads 4 --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2 --timesteps START+1000000 --seed K` (`rust_port/shop05/preregistration.md:186`) | the same plus `--shop-swaps` |
| Swaps | masked (as today) | type 15 in the `shop` phase, cap 10 per visit (3.2) |
| Evaluation | greedy, `--arms AO` and plain rows (AO off) | the same |

Training seeds 1, 2, 3 per arm. One flag, `shop_swaps`, switches every treatment change on both routes; with it off,
everything must behave exactly as today (section 4, gate A1).

### 3.2 Which swaps the agent gets, and the cap

- **Shop phase only, type 15 only.** The new flag unmasks `SwapJokersLeft` (type 15) entries only in phase `shop`.
  Type 16 (`SwapJokersRight`) stays masked. Hand-phase swaps (`selecting_hand`) stay masked, as the owner asked for shop
  reordering only (`shop08_facts.md:231-232`). Pack openings list no joker swaps (`shop08_facts.md:57`).
- **Why Left only.** n jokers give 2(n-1) entries, and each adjacent exchange appears twice, as Left(i+1) and Right(i)
  (`shop08_facts.md:54-56`). Unmasking both would double the probability mass on every exchange. Left(i) for
  i = 1..n-1 already reaches every adjacent exchange once, so every order is still reachable. AO's executor also uses
  type 15 only (`rust_port/shop07/preregistration.md:157`).
- **The 32-row limit.** Only table rows 0-31 reach the shop head; later indices get a logit of -1e8
  (`shop_head.py:139-140`; `shop08_facts.md:273-276`). Types are listed in id order, so type-15 entries come after the
  ten shop types and before type 16 (`native/crates/balatro_native/src/table.rs:142-159`). The flag unmasks a type-15
  entry only when its table index is below 32, so the mask and the logits agree. Each type-15 entry left masked for this
  reason is counted (`swap_over_cap`), per decision in training and per game in evaluation. Right entries come after the
  Left ones, so masking them does not move any Left entry; whether a Left entry falls past row 31 depends only on the
  number of shop-type entries before it. Acceptance (section 4, A4) measures how often that happens.
- **Per-visit cap: 10 agent swaps per shop visit.** Once the agent has made 10 swaps in a visit, type 15 is masked for
  the rest of that visit. 10 is jackdaw's own free-move limit, "enough to put five jokers in any order"
  (`shop08_facts.md:75`). Six jokers can need 15 moves; AO still sorts at the exit.
- **Cap arithmetic.** A game has at most 24 shop visits (one after each blind beaten before the last). 24 x 10 = 240
  swaps, plus the longest recorded game (189 steps, `rust_port/shop07/facts/reorder_code_facts.md:134-137`;
  `shop08_facts.md:78-80`) gives 429 steps, under the 600-step engine cap (`shop08_facts.md:77-81`). Swaps alone cannot truncate a game.
- **Reset semantics.** One counter per env, with shop05's `VisitCounter` semantics
  (`scripts/shop_search_rule.py:95-117`; `rust_port/shop05/preregistration.md:80-86`): it resets when the phase enters
  `shop` from outside `shop`/`pack_opening`; it survives shop -> pack_opening -> shop (a pack excursion does not reset
  it); it resets at every new episode (autoreset) and so after a crash recovery. Only agent swaps count. AO's scripted
  swaps never count and are never blocked by the cap (AO checks the base env's mask,
  `rust_port/shop07/preregistration.md:159-160`).
- **The empty-mask fallback.** Today, if clearing idle types leaves nothing legal, the whole base mask returns, idle
  types included (`balatro_wrappers.py:262-263`; `table.rs:242-244`). The flag does not change that code. The swap
  unmask is applied after the fallback and only adds type-15 entries under the cap, so it cannot reopen type 16,
  hand-phase swaps or swaps past the cap. A fallback that fires in the `shop` phase under the flag is counted; it is a
  validity failure in evaluation (section 4, V2). It is not expected, because a shop state should always offer NextRound; A5 includes a test.
- **One rule, both routes.** The stateless part (flag, phase `shop`, type 15, index below 32) goes into Rust
  `table::wrapper_mask` (new `EnvConfig` field; it has no flag or phase input today, `shop08_facts.md:40-41`) and into
  Python `RunWrapper.action_masks`. The cap is one Python module (`scripts/shop_swap_rule.py`, the `shop_search_rule`
  pattern), used by a training `VecEnvWrapper` around `NativeVecEnv` (like `SearchLayer`, `shop_search_rule.py:131-202`)
  and by `RunWrapper` in evaluation. Its config (version, cap, type, phase) goes into the training manifest and the
  panel cache identity.

### 3.3 The swap description (one new column)

Today a row is described only for types 5-14 (`rust_shop_view.py:328-329`; `shop.rs:709-711`). With the flag on, a
type-15 row i < 32 for Left(j) (joker j moves to slot j-1, `rust_port/shop07/facts/reorder_code_facts.md:21-22`) gets:

| Column(s) | Value |
|---|---|
| `SWAP` (new, index 62) | 1 |
| `JOKER` 21-35 | `encode_joker` of the moving joker j (position j/20 included; a sixth joker is described here, though it is absent from `obs["joker"]`) |
| `KEY` 58 | the moving joker's center key id (to the shared key embedding) |
| `ENTITY` 59 | (j + 1) / 10 |
| `AFFORD` 11 | 1 (every zero-cost row has 1, `rust_shop_view.py:337-338`) |
| `VALID` 61 | 1 |
| all others (TYPE 0-9, COST, SHOP, CONS, CARD, NCARDS) | 0 |

The displaced neighbour is not in the row; the head sees it in its context, which holds the five joker rows in board
order (`shop_head.py:123`). Type-16 rows, hand phases and rows past the table stay all zero. With the flag off the
width stays 62 and every row stays as today. N_FEATURES becomes 63 only under the flag, on both routes
(`shop_view.py:39-55`; `shop.rs:27-29`; `native_env.py:30, 51`).

### 3.4 What the treatment logs (agent swaps apart from AO swaps)

- Training (TensorBoard, per episode): swap share in `ACTION_SHARE_TYPES` (missing today, `train_ppo_baseline.py:68`);
  agent swaps, visits at the cap, `swap_over_cap`, fallback firings in the shop, and swaps undone (Left(j) then the
  reverse exchange in the same visit).
- Evaluation: agent swaps are events.csv rows (action `SwapJokersLeft`, rule ""; today the key is empty,
  `rust_port/shop07/facts/reorder_code_facts.md:114`) with the moving joker's key and sort_id added. AO swaps stay in `ao_firings.csv`
  (`rust_port/shop07/preregistration.md:170-173`). Per game in runs.csv: `agent_swaps`, `visits_with_swaps`,
  `visits_at_cap`, `swap_over_cap`, `net_changed_exits` (shop exits where the sort_id order before AO differs from the
  order at visit entry), and the existing `rule_swaps` and `engine_steps = agent_steps + rule_swaps` check. AO's board
  before/after per firing gives "AO kept / changed the agent's exit order".

### 3.5 Model migration (treatment start)

- **Load compatibility.** `shop_head.py:85` sizes `shop_row` from the module constant `N_FEATURES`. The build makes the
  width come from the observation space (`sp["shop_actions"].shape[1]`). Flag-off envs keep 62 columns, so shop04c, the
  control and every older model load unchanged. The migrated zip stores the 63-wide space, so `MaskablePPO.load(path,
  env=env)` (`train_ppo_baseline.py:371-381`) accepts it only with a flag-on env, and a flag-off env refuses it.
- **Column mapping.** `shop_row` reads `[cols 0-57, cols 59-61, key_emb(8)]` = 69 inputs (`shop_head.py:119`). At 63
  columns it reads `[cols 0-57, cols 59-62, key_emb(8)]` = 70. New weight `W'` (64 x 70) from old `W` (64 x 69):
  `W'[:, 0:61] = W[:, 0:61]`; `W'[:, 61] = 0` (the SWAP column); `W'[:, 62:70] = W[:, 61:69]`. Every other parameter is
  copied unchanged; the copy refuses any missing or unexpected key and any other shape difference (not `strict=False`;
  `shop_head.py:166-183` is a precedent for a different case, `shop08_facts.md:292-294`).
- **New-column init: zero.** With swaps masked, the migrated model then acts exactly as shop04c (gate A2). The starting
  swap logit does not come from this init: it comes from the old weights on the columns a swap row fills (`JOKER`,
  `KEY` embedding, `ENTITY`, `AFFORD`, `VALID`), plus the shared context. A swap row is a SellJoker row of the same
  joker without its type bit, so its starting logit is unknown and measured (gate A3, `shop08_facts.md:72-73, 260`).
- **Optimizer state.** `--init-from` loads weights, optimizer and step counter (`train_ppo_baseline.py:281-282`). The
  migration keeps the Adam state of every unchanged tensor as saved, maps the moments of `shop_row.weight` with the
  column map above, and sets the new column's moments to zero, with the same step count. So the two arms start from the
  same optimizer state except the new column; the control is not disadvantaged.
- **Step counter and provenance.** The migrated zip keeps `num_timesteps` = START (s1 3,003,392; s2 3,002,992; s3
  3,003,392, `rust_port/shop05/preregistration.md:185`), so milestones and gates line up with the control. The
  migration script is `scripts/shop08_migrate.py` (tested). Output hashes go into
  `notes/decisions/rust_port/shop08/start_models.sha256`, each line naming its parent shop04c hash.
- **Gates still work.** `shop02_checks.untrunk` compares only tensors outside the shop head and critic, after asserting
  equal key sets (`shop02_checks.py:169-182`); shop_row is in `TRAINABLE` (`:36`), so its new shape is not compared.
  A test confirms untrunk(shop04c, migrated) loads both zips.

### 3.6 AO inside training: OUT for this pass

AO is not run inside training in either arm. Reasons:
- One change at a time. Training with AO in the loop was its own option (round 9 Q3 option B, `owner_questions.md:351`).
  Adding it here would mix two treatments.
- Costs and untested semantics. Each AO swap through native `step_one` is a full agent step: -0.02 reward, it counts
  toward the 600 cap and `run/agent_steps`, and no API marks a step as scripted (`shop08_facts.md:134-137, 125-127`).
  A training layer would also have to handle a swap that ends the game, terminal observations and reset, reward
  aggregation, and a missing NextRound at the cap (`shop08_facts.md:277-279`). None of this is built or tested.
- Whether native `step_one` executes a masked swap is UNKNOWN (`shop08_facts.md:138-141`).

Disclosed consequence: in both arms the training env has no AO, and the evaluation has AO. The mismatch is the same
for both arms, as it was for shop07's AO on the shop04c finals. The treatment learns orders in a world where its exit
order stands; at evaluation AO replaces any S- or P-suboptimal exit order.

### 3.7 Deal streams

Both arms keep the existing continuation convention: `--seed-in-prefix`, env i of copy K plays `TRAIN<K>x<i>_<counter>`,
the counter from 0 in each new run folder (`rust_port/shop05/preregistration.md:203-204`). Continuation does not restore
episode counters, so both arms revisit the training deals shop04c began with (`shop08_facts.md:295-297`). Both arms of
copy K play the same deal names and diverge after the first differing action. Training deal names are `TRAIN`-prefixed
strings; panel deals are integer seeds 100000-100299 (`AGENTS.md:147-148`), so they never overlap. A new namespace
would be a second change to the recipe; this plan keeps the convention and discloses the reuse.

### 3.8 Launcher

`scripts/shop08_mac_lanes.sh`, a copy of `scripts/shop05_mac_lanes.sh` with these changes only:
- `RUN` is `shop08c` or `shop08r` (`:28` accepts only shop05 names today); logs under `logs/shop08/`.
- `shop08r` adds `--shop-swaps` and starts from `shop08r_init_sK.zip`; the lane asserts its step counter equals the
  shop04c zip's (START is read from the shop04c zip for both arms, `:119-121, 140-141`).
- `PY` is required, never defaulted (today it falls back to the official-wheel venv, `:30-35`). The lane refuses to start
  unless `PY` imports `balatro_native` and the module file's sha256 equals the frozen digest.
- TOTAL = START + 1,000,000; with 2,560-step rollouts a copy ends at START + 1,000,960 (391 rollouts;
  `rust_port/shop05/preregistration.md:189-196`). Gates at START + 250k / 500k / 750k and on the final model; untrunk
  always against the shop04c final (`:102-103`).
- Everything else as shop05: locks, `RECOVER=1` crash recovery from the latest milestone into the same run, fired-gate
  files, `ALLOW_RESTART`, `DRY=1`, `kill_tree`. A preflight `notes/decisions/rust_port/shop08/build/launch_mac.sh <frozen
  sha>` as shop05's (`rust_port/shop05/preregistration.md:206-212`). Lane K trains `shop08c_sK`, then `shop08r_sK`.

### 3.9 Native module

Any Rust change gives a new module digest (`shop08_facts.md:29-32`). As in shop05
(`rust_port/shop05/preregistration.md:197-199`), the module is built once, from a clean clone of the commit that fixes
the native tree, before acceptance; A1, A5 and A6 run on it; the pre-registration records its sha256 and that the
native tree is unchanged at the frozen commit. A Rust change after that (for example from the code review) means a
rebuild and a rerun of A1, A5 and A6. The one module serves both arms' training. It must reproduce today's behaviour
with the flag off (A1). Whether the
shop05 venv `~/jru/shop05_work/module/venv` still exists on the Mac is unknown (`shop08_facts.md:266`); build step 0
checks it. Evaluation stays on the official 0.2.3 wheel venv `~/jru/venvs/py-rust023` (`shop08_facts.md:26`).

## 4. Decision procedure (frozen before any training or panel game)

A later step is read only if every earlier step passes.

**A. Acceptance before the freeze (build thread, Mac, non-panel deals only).** Any failure stops the build and goes to
the owner; nothing is trained.
- A1 **Flag-off identity.** New module, flag off: E_fixtures natural fixtures 0 differences against the c3ba9118
  reference (shop05: 3,588 records, campaign row 312); cargo test and the native pytest suites pass; arm A of shop04c_s1
  on 20 non-panel deals (a fresh 797xxx range, checked unused in the campaign log) byte-identical in all recorder files
  to the pre-shop08 code (the `shop07_check.py same` pattern, `rust_port/shop07/preregistration.md:249-250`). Arm AO
  of shop04c_s1 on the same 20 deals, flag off, byte-identical to the pre-shop08 code, `ao_firings.csv` included: this
  ties the new code to the recorded `shop04c_sK+shopAO` baseline (Sol facts r1 (a), `shop08_facts_sol_r1.md:25`); if it
  fails, the secondary baseline is replayed under a new identity. The six mask tests listed in `shop08_facts.md:69`
  pass unchanged.
- A2 **Migration identity (old mask).** M0: every migrated tensor except `shop_row.weight` equals shop04c's
  (`torch.equal`); `shop_row.weight` equals it on the mapped columns and is zero at input index 61 (observation column 62, `SWAP`); step counter equals
  START; optimizer moments mapped as 3.5. M1: on every decision state of shop04c_sK's arm-A play of those 20 deals
  (all three copies), the migrated model, given the 63-wide observation but the old mask, picks the same greedy action
  as shop04c on the 62-wide observation, on every state; legal logits agree within 1e-5 (summation order may differ).
- A3 **New-mask measurement (descriptive, with two stop thresholds).** On the same states with the new mask: the share
  of shop decisions (2 or more jokers) where the greedy action becomes a swap; the mean probability mass on legal swap
  rows; how often the cap would be reached by greedy play on those games. If the mean swap mass per eligible shop
  decision is below 0.5% (training would rarely sample a swap) or greedy picks a swap on more than 25% of eligible shop
  decisions (likely ping-pong to the cap), the build stops and brings the numbers to the owner and Sol. Any change of
  initialisation is a plan amendment; the build thread does not invent one.
- A4 **Rows past 32.** On the same states, the share of eligible shop decisions with a Left entry at index 32 or more.
  Above 5%: plan amendment (the description would miss too many swaps); otherwise reported.
- A5 **Python/Rust parity.** On recorded and injected shop states (5, 6 and 7 jokers, Negative sixth joker, duplicates
  of one key, a pack excursion, a 32-row overflow): identical 63-column shop rows and identical masks on both routes,
  flag on and off; the cap sequence over scripted trajectories identical; one native swap step and one Python swap
  step from the same state give the same state hash (closes `shop08_facts.md:257`).
- A6 **Lane smoke.** Both arms, three lanes, 102,400 steps per copy, gates every 50k, in a separate clone (the shop05
  smoke, `rust_port/shop05/preregistration.md:284-298`). Records steps/s for both arms; every gate passes; manifests show
  the module digest, the flag, the swap-rule config and the `init_from` hash. Smoke runs never supply weights or rows.

**T. Training validity, per copy (lanes; shop05's rules, `rust_port/shop05/preregistration.md:213-219`).**
- Untrunk at each gate and on the final model, against the shop04c final; update health in the first 500k (mean
  approx_kl of the last 12 updates above 0.02, or clip fraction above 0.15); S1 (training blinds 1.5 below the run's
  reference window START + (20k, 50k]) and S3 (truncations above 1% of episodes since the previous check) unchanged.
- **S2 changed for both arms:** agent steps per episode above 1.5x the reference, counted **without agent swaps**.
  Reason: a policy that swaps about 2.3 times per visit adds about 55 steps to a 110-step game and would fire the
  unchanged S2 for doing what the treatment allows. The cap already bounds swaps (3.2). The control has no swaps, so its
  S2 is today's. Swaps per episode and visits at the cap are monitored at each gate (not stop rules). **This is a
  departure from "health gates as shop05".** The fallback, if Sol or the owner prefers it, is shop05's S2 unchanged
  (total agent steps): a treatment copy that fires it is stopped and counts against the recipe (open point 1).
- A fired rule stops that seed (`<RUN>_sK_stopped_<step>`), then diagnosis, an advisor round and the owner. The seed is
  reported and counts against the recipe; it is never replaced quietly. Its pair is absent from the primary, so HELPS
  is impossible (the tool needs all three pairs).
- Early-warning signs at 300k (monitoring, `notes/campaign_protocol.md:40-41`), plus: treatment swap share above 20% of
  shop actions, or swaps undone above half of all swaps. Reported, not stop rules.

**V. Evaluation validity (both arms, all six copies, AO on).** Any failure: INVALID RUN, stop, keep every file, no
verdict. A rerun needs a written amendment, a Sol review and a new cache identity.
- V1 Completeness: exactly deals 100000-100299 once each for every copy of both arms.
- V2 Masks: agent `masked_taken` 0; 0 dead ends; control agent swaps 0; treatment: 0 type-16 swaps, 0 hand-phase
  swaps, 0 swaps at index 32 or more, at most 10 agent swaps in any visit, 0 fallback firings in the shop.
- V3 AO, as shop07 (`rust_port/shop07/preregistration.md:89-94, 163-178`): 0 refused swaps, 0 rule assertion failures,
  every firing ends in the target order, `engine_steps = agent_steps + rule_swaps` on every game.
- V4 Truncations are counted per copy, not invalid by themselves. A truncated game keeps the blinds it reached
  (truncation ends the game, so a stall cannot raise blinds beaten). Every truncated treatment game is examined before
  any HELPS is acted on.

**E. Exposure (treatment).** Each treatment copy must have at least **30 of its 300 games with one or more agent swaps**.
Reasoning: 30 (10% of deals) is the bar shop06 and shop07 used (`shop06_plan.md:82-85`;
`rust_port/shop07/preregistration.md:95-97`); below it greedy play almost never uses the new actions, and a paired
difference could not come from learned reordering in play. Required readout beside it: games with at least one
`net_changed_exit` (the order at exit before AO differs from the order at visit entry), per copy. Below 30 on any copy:
**INADEQUATE EXPOSURE**. The primary difference is reported descriptively as "trained with swaps available, but greedy
play rarely swaps"; no HELPS, HURTS or NO MEASURED READING is declared.

**P. Primary.** `shop08r_sK+shopAO` minus `shop08c_sK+shopAO`, blinds beaten per game, paired by deal within copy; per
deal the mean of the three copies' differences; CI = mean +/- 1.96 x sd / sqrt(300) (`logs/shop01c_primary.py:22-23,
66-73`). Command, frozen: `$PY logs/shop01c_primary.py --arm shop08r --suffix +shopAO --base shop08c --base-suffix
+shopAO --data data/jackdaw_0.2.3/per_seed.csv --out notes/decisions/rust_port/shop08/results/primary.txt`
(`--base-suffix` is new, section 6 step 6).
- **HELPS:** validity passed, exposure met on all three copies, all three pairs present, CI above 0, review clean ->
  write up; bring the next step to the owner (e.g. swaps on in every later arm).
- **HURTS:** CI below 0 -> this recipe is worse than plain continuation with AO; write up; swaps stay masked in later
  arms unless the owner decides otherwise.
- **NO MEASURED READING:** CI includes 0 -> stop; write up; report to the owner.
- Missing-copy rule as shop05 (`rust_port/shop05/preregistration.md:160-162`). The interval is over these 300 deals and
  these three copies, not future copies. Every outcome goes back to the owner. No rule, cap, column or gate changes
  after results.
- **Review before acting on HELPS:** truncated games, swap loops (visits at the cap, swaps undone), joker sales next to
  swaps, dead ends; any gain through an engine loophole does not count (`AGENTS.md:35-36`).

**Secondary (descriptive, never decides).**
- `shop08r_sK+shopAO` minus `shop04c_sK+shopAO` ("better than today's system"; mixes the recipe with 1M more steps) and
  `shop08c_sK+shopAO` minus `shop04c_sK+shopAO` ("more training"), same tool with both suffixes.
- AO-off rows for both arms (`reevaluate.py` plain rows `shop08c_sK`, `shop08r_sK`) and the shop05 attribution cells
  (`rust_port/shop05/preregistration.md:225-234`): r_on - r_off, c_on - c_off, r_off - c_off (training without AO at
  test), and the per-deal interaction, computed, not assumed zero.
- Agent swaps per game by ante; visits with swaps; visits at the cap; AO firings that kept vs changed the agent's exit
  order; S before and after AO; copy jokers and their targets at blind entry; Blueprint and Brainstorm buys per
  affordable offer; per-ante pass rates; wins; shortfall at the last blind.

## 5. Threads

- The questions thread (mcp:6420cdba) owns this plan: Sol council, owner confirmation of 3a and approval, then it
  launches the build thread and settles once the launch is logged.
- **Build thread** "shop08 build" (Opus 5.5, medium effort): section 6 steps 0-8 and 10-11.
- **Run thread** "shop08 runs", launched by the build thread after the freeze: step 9 (lanes, panels, heartbeat, wakes);
  steers results back to the build thread; settles after its final steer.

## 6. Build steps (build thread; all compute on the Mac `ssh mac`, `~/jru/wt_launch`; Linux for git and edits only)

0. **Pick-up** (campaign protocol step 1, `notes/campaign_protocol.md:9-15`): start row in
   `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`; Mac state (`~/jru/wt_launch` clean at a known commit; shop04c
   finals present with their hashes; whether `~/jru/shop05_work/module/venv` exists); heartbeat armed.
1. **Blast radius** (skill `blast-radius`) on: `RunWrapper.action_masks` and Rust `wrapper_mask`/`EnvConfig`/`py_vec`;
   both describers and `N_FEATURES` readers (`shop_view.py`, `rust_shop_view.py`, `shop.rs`, `native_env.py`,
   `shop_head.py`); `evaluate.make_env`, `run_panel` and `reevaluate.evaluate_row` (flags by position,
   `rust_port/shop07/facts/reorder_code_facts.md:110`); the panel cache identity; AO's executor and the driver's `assert mask[a]`
   exception; AM's counter (swaps would count as actions, `shop07_facts.md:141`); the blind recorder; the
   six mask tests. Prove the one fact each change is safe because of, by running code.
2. **Tests first** (skill `tdd`): flag-off identity; Left-only, shop-only, index-below-32 mask; cap and reset semantics
   (pack excursion, new episode, AO swaps not counted); fallback never reopens type 16 or hand swaps; 63-column rows;
   migration column map and optimizer map; untrunk on a migrated zip; verdict tool suffixes.
3. **Code:** Rust flag, phase-aware mask, 63-column describer; Python mirror; `scripts/shop_swap_rule.py` and the
   training layer; trainer `--shop-swaps` (manifest, `ACTION_SHARE_TYPES`, swap counters); `make_env` kwarg,
   `reevaluate.ROWS` entries for the six finals only (no checkpoint rows this pass), panel identity; evaluation logging (3.4);
   `scripts/shop08_migrate.py`; `scripts/shop08_mac_lanes.sh` and the launch/watch scripts; S2 counted without swaps
   in `shop02_checks.py` (a new subcommand or option; old commands unchanged); a `shop08_check.py` for V, E and the
   readouts.
4. **Mac module** from a clean clone; E_fixtures, cargo test, native suites (A1); parity (A5).
5. **Migration and acceptance** A2-A4 on non-panel deals; migrated zips and hashes recorded.
6. **Verdict tool:** `logs/shop01c_primary.py` gains `--base-suffix` (default empty, so every earlier command prints
   the same output). Tests: exact 300-deal coverage, duplicates refused, all three copies, a missing pair named; the
   shop07 primary reproduced byte for byte (`shop08_facts.md:286-288`).
7. **Review:** `review-diff`, then a fresh GPT-6.1-Sol code review (xhigh, priority; AGREE with no open objection, at
   most 3 rounds, then the owner). Lane smoke A6.
8. **Pre-registration** `notes/decisions/rust_port/shop08/preregistration.md` (sections 2-4 verbatim, commands, module
   digest, migrated hashes, A1-A6 results, measured costs); fresh Sol freeze review; clean-clone regression of the
   affected suites on the Mac (the shop05 and shop07 suite lists, `rust_port/shop05/preregistration.md:263-277`); sha256
   and commit in a campaign-log freeze row. No training step and no panel game before the freeze.
9. **Runs** (run thread): `launch_mac.sh <frozen sha>`; lanes K = 1, 2, 3 side by side; completion wake per lane and a
   heartbeat (about 2 h). Then on the six finals: plain rows (`reevaluate.py`), the AO panel
   (`rust_shop_panel.py --agents shop08c_s1 shop08c_s2 shop08c_s3 shop08r_s1 shop08r_s2 shop08r_s3 --arms AO --fresh
   --out runs/shop08_panels/ao_<stamp>`, workers from `scripts/machine.py`), V and E checks, then the record pass
   (`--record`, no games played) into `data/jackdaw_0.2.3/`.
10. **Results:** verdict per section 4; Sol results review (campaign protocol step 6); lab-notebook entry, README row,
    results page, both URLs to the owner; failure readouts and the next hypothesis.
11. **Close:** heartbeat deleted; handoff rewritten; Mac `~/jru/wt_launch` restored clean; threads settled; questions
    round for the next pass in a new questions thread.

## 7. Cost (Mac)

| Item | Estimate | Basis |
|---|---|---|
| Training, 6 copies x 1M, 3 lanes side by side | about 1 h 5 min to 1 h 15 min wall plus gates | shop05 smoke 573-589 steps/s plain, 528-535 with a Python layer (about 9%), about 30-32 min per 1M copy (`shop08_facts.md:27-29`; campaign row 316). The cap layer is assumed to cost about what AM's did; A6 measures it |
| Lane smoke (A6) | about 10 min | shop05 smoke 21:05:59-21:13:24Z (`rust_port/shop05/preregistration.md:284`) |
| Panels | AO arm about 8 min per 3 copies (about 16 min for 6); plain rows about 5 min per 3 copies (about 10 min) | `shop08_facts.md:217-219, 244` |
| Module build and Mac suites | about 1.5-2 h | shop05 trial module and suites (campaign rows 311-312; suites 1 h 23 min, `rust_port/shop05/preregistration.md:263-270`) |
| Build to freeze (agent time) | **6 to 12 h, unmeasured** | shop07: build start to freeze about 3 h with no Rust (git log af4922b 17:15 -> c65f1ac 20:12 SGT, 11 Nov); shop05: about 4.75 h with one Rust change and a module (e69df2c 03:53 -> 370ac66 08:39 SGT). shop08 adds the first tensor migration, a width change on both routes and the first native swap-step parity test; a parity failure could add a day |

Data: two AO rows and two plain rows per copy set in git; about 5 MB packed per pass (`owner_questions.md:334`).

## 8. Risks

- **Swap loops.** A Left(j) followed by the reverse exchange is a no-op that costs steps. The cap bounds a visit at 10
  swaps and a game at 240 (3.2). Readouts: visits at the cap, swaps undone. S2 without swaps would not catch a pure
  swap loop; the cap does.
- **-0.02 per swap.** Each agent swap costs the step reward (`obscompat.rs:78`), 2% of a blind's +1. The benefit comes
  only in the next blind, so PPO may learn never to swap. Then E fails: INADEQUATE EXPOSURE, not a null.
- **Duplicated exchange entries** would double the mass on each exchange: removed by masking type 16 (3.2).
- **Sparse signal.** Order pays off in a later blind's score; credit passes through gamma 0.99 over many steps. 1M
  steps may be too few to learn it.
- **Blueprint rarely bought:** 4 of 40 and Brainstorm 5 of 27 affordable Ante 4-7 offers; copy jokers on 2% of late
  boards (`shop08_facts.md:225-227`). Little copy-joker value to find in this pass.
- **AO overwrites learned order** at most late exits (2). A real ordering skill can show as NO MEASURED READING.
- **Starting swap logits** are not controlled by the zero init (3.5). A3 stops the build at the extremes.
- **Migration or parity bug.** A2 and A5 gate it; the native swap step is untested today (`shop08_facts.md:138-141`).
- **Rows past 32** can hide swaps on long tables; masked and counted, A4 bounds it.
- **Reused deals.** Training replays earlier `TRAIN` deals; the panel has been used to choose this direction (as
  disclosed in `rust_port/shop05/preregistration.md:307-308`).
- **Train/test mismatch:** no AO in training, AO at evaluation, in both arms (3.6).
- **Module venv** may be gone on the Mac; step 0 checks and A1 rebuilds.

## 9. Decisions this plan makes without the owner

1. Run names `shop08c` (control) and `shop08r` (treatment).
2. Type 15 only; type 16 stays masked (removes duplicate exchanges).
3. Cap 10 agent swaps per shop visit, shop05 `VisitCounter` reset semantics; AO swaps not counted.
4. Type-15 entries at index 32 or more are masked and counted.
5. One new column `SWAP`; swap rows fill JOKER, KEY, ENTITY, AFFORD, VALID of the moving joker; width 63 only under the flag.
6. New column initialised to zero; Adam moments carried over and mapped, zero for the new column.
7. AO out of training in both arms.
8. Existing deal-stream convention kept for both arms.
9. S2 counted without agent swaps, in both arms; S1, S3, health and untrunk unchanged.
10. Exposure gate 30 games per copy with at least one agent swap; net-changed exits a required readout.
11. A3 stop thresholds (swap mass below 0.5%, greedy swap above 25%) and A4 threshold (5%).
12. Truncations counted, not invalid; every truncated treatment game reviewed before acting on HELPS.
13. AO-off rows and attribution cells as secondary readouts (about 10 min).
14. Lane order: control, then treatment, in each lane.

## 10. Open points for the Sol plan review

1. Is the S2 change (swaps excluded) sound, or should S2 stay as frozen in shop05 and a fired treatment copy simply count against the recipe?
2. Is cap 10 right, given that 6-joker boards can need 15 moves and AO sorts at the exit anyway? Would a smaller cap (5) reduce loop exposure at no cost?
3. Exposure: is "at least one agent swap" enough, or should the gate count games with a net order change at exit?
4. Should the swap row also describe the displaced neighbour (a second JOKER block, +15 columns) so the head sees what a copy joker will copy after the move?
5. Are the A3 thresholds (0.5% and 25%) sensible, and should a near-zero starting mass stop the build or let the cheap training run and the exposure gate decide?
6. Keep the deal-stream convention, or move both arms to a new namespace?
7. Is evaluating the treatment's AO-off rows worth it as a reading of "learned order alone", given that it is descriptive?
8. Does any validity rule from shop07 (V3) need changing now that agent swaps and AO swaps share type 15 in one visit?

## 11. Review history

- Facts: Sol facts r1 OBJECT (finding 1, the scope of what AO confines; fixed), r2 AGREE
  (`advisor/rust_port/shop08_facts_sol_r1.md`, `shop08_facts_sol_r2.md`).
- Plan: none yet. Sol plan council next (at most 3 rounds), then the owner.
