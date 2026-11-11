# shop08 plan: learned joker reordering in the shop, trained by a +1M continuation (branch A)

Written 12 Nov 2026 by a planning sub-agent of the shop08 questions thread (mcp:6420cdba). Read-only on the Linux box
(cat, grep, sed, git log); no Python, tests, builds or Mac access. Inputs: facts `notes/decisions/shop08_facts.md`
(Sol facts r1 OBJECT, fixed; r2 AGREE: `advisor/rust_port/shop08_facts_sol_r{1,2}.md`); owner round 9 and its follow-up
(`notes/decisions/owner_questions.md:350-352, 361-370`); the shop05 and shop07 pre-registrations and plans.
Revision 2 answers Sol plan r1 (`advisor/rust_port/shop08_plan_sol_r1.md`, OBJECT, 4 blocking); section 11 maps each
finding to its answer.

**Status: Sol plan r1 OBJECT (fixed), r2 AGREE; awaiting the owner's approval.** **The build waits for two owner answers:**
(1) round 9 follow-up 3a (`owner_questions.md:370`, still unanswered: branch A by the "otherwise A" clause fixed before
the LH result; LH's lower CI end +0.233 is not above +0.311, `shop08_facts.md:319-320`); (2) approval of this plan.
Nothing is built, trained or played before both.

Line numbers: `shop08_facts.md` and code at 76d00c5 (`native/` unchanged since bffd3d8, `shop08_facts.md:7-10`).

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
- LH and AO gains are not assumed to add (LH was measured without AO, `shop08_facts.md:314`).

## 2. Hypothesis and controls

**Primary hypothesis (one).** The whole trained recipe beats a plain +1M continuation. The recipe is: shop-only joker
swaps unmasked, a swap description in the shop rows, a per-visit swap cap, and +1M steps of continuation training from
the shop04c finals. Both arms are evaluated greedily on the 300 panel deals, with AO firing at shop exit after the
agent's own swaps. Measure: blinds beaten per game, treatment minus control, paired by deal.

**What the result measures (scope).** It measures the full recipe on top of AO, not isolated ordering skill
(`shop08_facts.md:107-114`). At eligible exits (Antes 3-8, greedy NextRound) AO moves the board into its S-maximal,
minimum-P set. A learned order survives only within that set, on AO's no-op boards (fewer than 2 jokers, more than 6,
a pinned joker, Ceremonial Dagger, Baseball Card; `scripts/joker_order_rule.py:218-229`) and outside AO's scope
(Antes 1-2, order during a visit) (`shop08_facts.md:90-100`). Training also updates the whole model
(`shop08_facts.md:111-114`): buys, sales, exit timing, hand play and the boards AO receives can all change. A HELPS says
"this recipe, with AO at evaluation, beats plain continuation with AO". It does not say "the agent learned to order
jokers better than AO".

**Observation disclosure.** The network's observation recipe is unchanged. It uses legacy hand previews that see hidden
card identities and live future rolls (`shop08_facts.md:235-236`; `scripts/hand_features.py:100-114`,
`rust_score.py:46-52, 326-329`). This pass neither fixes that nor shows human-information-only play. The new swap
features describe the agent's own board, which a player sees; they do not make the overall observation honest.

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
| Start | `runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_sK/final.zip` (sha256 in `rust_port/shop05/start_models.sha256`) | the migrated zip `shop08r_init_sK.zip` made from that file (3.5), its sha256 frozen with the parent's |
| Trainer flags | shop05c's: `--shop-actions --discard-menu --actions 640 --seed-in-prefix --native --native-threads 4 --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2 --timesteps START+1000000 --seed K` (`rust_port/shop05/preregistration.md:186`) | the same plus `--shop-swaps` |
| Swaps | masked (as today) | type 15 in the `shop` phase, cap 10 per visit (3.2) |
| Evaluation | greedy; AO on (primary) and AO off (secondary) | the same |

Training seeds 1, 2, 3 per arm. One flag, `shop_swaps`, switches every treatment change on both routes. With it off,
behaviour must be identical to today (gate A1); an unexplained flag-off difference is a failed acceptance check.

### 3.2 Which swaps the agent gets, the cap, and the mask invariant

- **Shop phase only, type 15 only.** The flag allows `SwapJokersLeft` (type 15) only in phase `shop`. Type 16
  (`SwapJokersRight`) and every hand-phase idle type (15-20 in `selecting_hand`) stay masked, as the owner asked for shop
  reordering only (`shop08_facts.md:231-232`). Pack openings list no joker swaps (`shop08_facts.md:57`).
- **Why Left only.** n jokers give 2(n-1) entries, and each adjacent exchange appears twice, as Left(i+1) and Right(i)
  (`shop08_facts.md:54-56`). Unmasking both would double the probability mass on every exchange. Left(i) for
  i = 1..n-1 lists each adjacent exchange once (`table.rs:155-159`), and a repeated Left on the same pair is its own
  inverse. AO's executor also uses type 15 only (`rust_port/shop07/preregistration.md:157`).
- **The 32-row limit.** Only table rows 0-31 reach the shop head; later indices get a logit of -1e8
  (`shop_head.py:139-140`; `shop08_facts.md:273-276`). Types are listed in id order, so type-15 entries come after the
  ten shop types and before type 16 (`native/crates/balatro_native/src/table.rs:142-159`). A type-15 entry is
  agent-legal only when its table index is below 32, so the mask and the logits agree. Each type-15 entry excluded for
  this reason is counted (`swap_over_cap`). Whether a Left entry falls past row 31 depends only on the number of
  shop-type entries before it; A4 measures how often.
- **Per-visit cap: 10 agent swaps per shop visit.** Once the agent has made 10 swaps in a visit, type 15 is masked for
  the rest of that visit. Ten adjacent exchanges reach every order of five jokers; a cap of 5 would remove some
  (Sol plan r1 answer 2). 10 is also jackdaw's own free-move limit (`shop08_facts.md:75`). **Reachability disclosure:**
  six jokers can need 15 exchanges, and the 32-row limit can hide Left entries, so not every order of a six-joker board
  is reachable in one visit. AO is absent from training, so it does not make the cap free there.
- **Headroom (illustrative, not a guarantee).** At most 10 swaps per visit; with at most 24 shop visits per game this
  adds at most 240 agent steps. The longest old-policy game was 189 steps
  (`rust_port/shop07/facts/reorder_code_facts.md:134-137`), so 189 + 240 = 429 is historical headroom under the
  600-step engine cap (`shop08_facts.md:77-81`). A continued policy can play longer games; finite swaps can still push a
  long game to the cap. Truncations are therefore counted and reviewed (S3, V4).
- **Reset semantics.** One counter per env, with shop05's `VisitCounter` semantics
  (`scripts/shop_search_rule.py:95-117`; `rust_port/shop05/preregistration.md:80-86`): it resets when the phase enters
  `shop` from outside `shop`/`pack_opening`; it survives shop -> pack_opening -> shop (a pack excursion does not reset
  it); it resets at every new episode (autoreset) and so after a crash recovery. Only executed agent swaps count. A step
  is classed as scripted by `RunWrapper.scripted`, never by its action type.
- **Agent-mask invariant (flag on).** After every filter and fallback, on both routes, including the training layer's
  final cap filter: every entry of types 15-20 is false, except a type-15 entry that is legal in the base mask, in
  phase `shop`, at table index below 32, while the agent's visit counter is below 10. The flag-on mask is computed as:
  the flag-off mask (today's code, fallback included), then every type 15-20 entry cleared, then the eligible type-15
  entries set. If the result has no legal action, the step **fails closed**: it raises with diagnostics (deal, step,
  phase, table, base mask, counter) and never restores a forbidden idle action. A treatment fallback or empty-mask
  failure halts acceptance or the production run (stop the seed or the panel; diagnosis; owner). Today's fallback is
  kept unchanged only with the flag off (`balatro_wrappers.py:258-263`; `table.rs:235-244`).
- **AO is separate.** AO keeps using the base mask and its scripted steps (`joker_order_rule.py:384-415`), so the agent
  mask, the agent cap and the 32-row limit never restrict it.
- **One rule, both routes.** The stateless part goes into Rust `table::wrapper_mask` (new `EnvConfig` field; no flag or
  phase input today, `shop08_facts.md:40-41`) and Python `RunWrapper.action_masks`. The counter and the final filter are
  one Python module (`scripts/shop_swap_rule.py`, the `shop_search_rule` pattern), used by a training `VecEnvWrapper`
  around `NativeVecEnv` (like `SearchLayer`, `shop_search_rule.py:131-202`) and by `RunWrapper` in evaluation; the
  invariant check runs last on both. Its config (version, cap, type, phase) goes into the training manifest and the
  panel cache identity.

### 3.3 The swap description (one new column)

Today a row is described only for types 5-14 (`rust_shop_view.py:328-329`; `shop.rs:709-711`). With the flag on, a
type-15 row i < 32 for Left(j) (joker j moves to slot j-1, `rust_port/shop07/facts/reorder_code_facts.md:21-22`) gets:

| Column(s) | Value |
|---|---|
| `SWAP` (new, index 62) | 1 |
| `JOKER` 21-35 | `encode_joker` of the moving joker j (position j/20 included) |
| `KEY` 58 | the moving joker's center key id (to the shared key embedding) |
| `ENTITY` 59 | (j + 1) / 10 |
| `AFFORD` 11 | 1 (every zero-cost row has 1, `rust_shop_view.py:337`) |
| `VALID` 61 | 1 |
| all others (TYPE 0-9, COST, SHOP, CONS, CARD, NCARDS) | 0 |

Type-16 rows, hand phases and rows past the table stay all zero. With the flag off the width stays 62 and every row is
today's. The width is 63 only under the flag, on both routes (`shop_view.py:39-55`; `shop.rs:27-29`;
`native_env.py:30, 51`). `ShopFreeExtractor` excludes `shop_actions`, so the trunk input does not widen
(`shop_head.py:62-67`).

**No neighbour block (limitation).** The displaced neighbour is not in the row. For boards of up to five jokers the head
sees it in its context, which holds the five joker rows in board order (`shop_head.py:120-125`). A sixth or seventh
joker is outside that context; a row scorer does not see what another row describes, so a swap that involves a joker
beyond the fifth has a partial view. A5 includes boards of more than five jokers. A second joker block would need its
own migration design and approval.

### 3.4 What the treatment logs (agent swaps apart from AO swaps)

Diagnostics, not a new primary outcome.
- **Training** (TensorBoard, per episode, averaged over the same completed-episode buffer as the other rollout records):
  swap share in `ACTION_SHARE_TYPES` (missing today, `train_ppo_baseline.py:68`); `agent_swaps`; `agent_steps_noswap`
  = `agent_steps - agent_swaps` per episode (for S2, section 4 T); visits at the cap; immediate undos; `swap_over_cap`;
  invariant failures (always 0, or the run halts); swap reward cost (0.02 x swaps).
- **Evaluation, per agent swap** (a new `swaps.csv` stream, separate from AO's `ao_firings.csv`): deal, decision step,
  visit, ante, entity index j, the two exchanged sort_ids, the board's sort_id order before and after. events.csv keeps
  its row for the swap (columns today: `rust_shop_panel.py:94`).
- **Undo**, counted by the exchanged pair: a swap is an immediate undo when it exchanges the same two sort_ids as the
  agent's previous action in the same visit, with no board-changing action between. Left(j) twice counts only under that
  condition.
- **Per visit** (`visits.csv`): agent swaps, cap reached, undos.
- **Order readout, kept apart from acquisition.** Per shop exit: (a) an acquisition-change count (jokers bought, sold or
  gained during the visit); (b) a **net reordering** flag: the relative order of the jokers present at both visit entry
  and exit (by persistent sort_id) differs; (c) for jokers acquired during the visit, whether their exit position differs
  from where a no-swap shadow order (entry order, with the same additions appended and removals deleted as the engine
  does) would place them. Raw entry/exit sequence inequality is never called reordering.
- **Per game in runs.csv:** `agent_swaps`, `visits_with_swaps`, `visits_at_cap`, `swap_undos`, `swap_over_cap`,
  `net_reorder_exits`, and the existing `rule_swaps`, `ao_swaps`, `ao_firings`, `engine_steps`, `agent_steps`. AO's
  board before/after per firing gives "AO kept / changed the agent's exit order".

### 3.5 Model migration (treatment start)

- **Load compatibility.** `shop_head.py:85` sizes `shop_row` from the module constant `N_FEATURES`. The build makes the
  width come from the observation space (`sp["shop_actions"].shape[1]`). Flag-off envs keep 62 columns, so shop04c, the
  control and every older model load unchanged. The migrated zip stores the 63-wide space, so `MaskablePPO.load(path,
  env=env)` (`train_ppo_baseline.py:371-381`) accepts it only with a flag-on env.
- **Column mapping.** `shop_row` reads `[cols 0-57, cols 59-61, key_emb(8)]` = 69 inputs (`shop_head.py:119`). At 63
  columns it reads `[cols 0-57, cols 59-62, key_emb(8)]` = 70. New weight `W'` (64 x 70) from old `W` (64 x 69):
  `W'[:, 0:61] = W[:, 0:61]`; `W'[:, 61] = 0` (input index 61 = observation column 62, `SWAP`);
  `W'[:, 62:70] = W[:, 61:69]`. Every other parameter is copied unchanged; the copy refuses any missing or unexpected
  key and any other shape difference (not `strict=False`; `shop_head.py:166-183` is a precedent for a different case,
  `shop08_facts.md:292-294`).
- **New-column init: zero.** With swaps masked, the migrated model then acts exactly as shop04c (A2). The starting swap
  logit does not come from this init: it comes from the old weights on the columns a swap row fills (`JOKER`, `KEY`
  embedding, `ENTITY`, `AFFORD`, `VALID`) plus the shared context. A swap row is a SellJoker row of the same joker without
  its type bit, so its starting logit is unknown and measured (A3, `shop08_facts.md:72-73, 260`).
- **Optimizer state.** `--init-from` loads weights, optimizer and step counter (`train_ppo_baseline.py:281-282`). The
  migration keeps the Adam state of every unchanged tensor, maps the moments of `shop_row.weight` with the column map,
  zeroes the new column's moments and keeps the step counts. It is verified by parameter name and identity (each
  optimizer state entry matched to its named parameter in both models) and by tensor contents, not by zip parameter
  order alone. Both arms then start from the same optimizer state except the new column.
- **Step counter and provenance.** The migrated zip keeps `num_timesteps` = START (s1 3,003,392; s2 3,002,992; s3
  3,003,392, `rust_port/shop05/preregistration.md:185`). Script `scripts/shop08_migrate.py` (tested). Hashes go into
  `notes/decisions/rust_port/shop08/start_models.sha256`, each line naming its parent shop04c hash.
- **Gates still work.** `shop02_checks.untrunk` compares only tensors outside the shop head and critic, after asserting
  equal key sets (`shop02_checks.py:169-182`); `shop_row` is in `TRAINABLE` (`:36`). A test confirms
  untrunk(shop04c, migrated) loads both zips.

### 3.6 AO inside training: OUT for this pass

AO is not run inside training in either arm. Reasons:
- One change at a time. Training with AO in the loop was its own option (round 9 Q3 option B, `owner_questions.md:351`).
- Costs and untested semantics. Each AO swap through native `step_one` is a full agent step: -0.02 reward, it counts
  toward the 600 cap and `run/agent_steps`, and no API marks a step as scripted (`shop08_facts.md:125-127, 134-137`).
  A training layer would also have to handle a swap that ends the game, terminal observations and reset, reward
  aggregation, and a missing NextRound at the cap (`shop08_facts.md:277-279`). None of this is built or tested.

Disclosed consequence: in both arms training has no AO and evaluation has AO. The mismatch is the same for both arms,
as for shop07's AO on the shop04c finals. The treatment learns orders in a world where its exit order stands.

### 3.7 Deal streams

Both arms keep the existing continuation convention: `--seed-in-prefix`, env i of copy K plays `TRAIN<K>x<i>_<counter>`,
the counter from 0 in each new run folder (`rust_port/shop05/preregistration.md:203-204`;
`train_ppo_baseline.py:480-483`). Disclosures: both arms replay the training deals shop04c began with
(`shop08_facts.md:295-297`); once actions diverge, each fixed-step run completes a different number of deals (swaps use
steps, so the treatment may finish fewer games). Training names are `TRAIN`-prefixed strings; panel deals are integer
seeds 100000-100299 (`AGENTS.md:147-148`), so they never overlap. The panel has been used before and to choose this
direction; this is not confirmation on unseen deals.

### 3.8 Launcher

`scripts/shop08_mac_lanes.sh`, a copy of `scripts/shop05_mac_lanes.sh` with these changes only:
- `RUN` is `shop08c` or `shop08r` (`:28` accepts only shop05 names today); logs under `logs/shop08/`.
- `shop08r` adds `--shop-swaps` and starts from `shop08r_init_sK.zip`; the lane asserts its step counter equals the
  shop04c zip's (START is read from the shop04c zip for both arms, `:119-121, 140-141`).
- `PY` is required, never defaulted (today it falls back to the official-wheel venv, `:30-35`); the lane refuses to start
  unless `PY` imports `balatro_native` and the module file's sha256 equals the frozen digest.
- TOTAL = START + 1,000,000; with 2,560-step rollouts a copy ends at START + 1,000,960 (391 rollouts;
  `rust_port/shop05/preregistration.md:189-196`). Gates at START + 250k / 500k / 750k; untrunk against the shop04c final.
- The stop check calls the S2 variant of section 4 T (the only change to the gate commands).
- **Final model:** as shop05, only untrunk gates the final; S1-S3 at the final are a readout, not a stop
  (`scripts/shop05_mac_lanes.sh:199-208`).
- Everything else as shop05: locks, `RECOVER=1`, fired-gate files, `ALLOW_RESTART`, `DRY=1`, `kill_tree`, and a preflight
  `notes/decisions/rust_port/shop08/build/launch_mac.sh <frozen sha>` (`rust_port/shop05/preregistration.md:206-212`).
  Lane K trains `shop08c_sK`, then `shop08r_sK`.

### 3.9 Native module

Any Rust change gives a new module digest (`shop08_facts.md:29-32`). As in shop05
(`rust_port/shop05/preregistration.md:197-199`), the module is built once, from a clean clone of the commit that fixes
the native tree, before acceptance; A1, A5 and A6 run on it; the pre-registration records its sha256 and that the
native tree is unchanged at the frozen commit. A Rust change after that (for example from the code review) means a
rebuild and a rerun of A1, A5 and A6. The one module serves both arms' training. Whether the shop05 venv
`~/jru/shop05_work/module/venv` still exists is unknown (`shop08_facts.md:266`); step 0 checks. Evaluation stays on the
official 0.2.3 wheel venv `~/jru/venvs/py-rust023` (`shop08_facts.md:26`).

## 4. Decision procedure (frozen before any production training or panel game)

**No production training or panel games before the freeze. The specified disposable A6 smoke and the non-panel
acceptance games are allowed after the owner approves this plan.** A later step is read only if every earlier step
passes. The authoritative verdict comes from `scripts/shop08_check.py`, which applies T, V, E and P in order.

**A. Acceptance before the freeze (build thread, Mac, non-panel deals only).** Any failure stops the build and goes to
the owner. The non-panel deals are a fresh 797xxx block of 20, checked unused in the campaign log, frozen in the
pre-registration.
- **A1 Flag-off identity.** New module, flag off: E_fixtures natural fixtures 0 differences against the c3ba9118
  reference (shop05: 3,588 records, campaign row 312); cargo test and the native pytest suites pass; arm A of shop04c_s1
  on the 20 deals byte-identical in all recorder files to the pre-shop08 code (`shop07_check.py same`,
  `rust_port/shop07/preregistration.md:249-250`); arm AO of shop04c_s1 on the same deals byte-identical, `ao_firings.csv`
  included (ties the code to the recorded `shop04c_sK+shopAO` baseline, `shop08_facts_sol_r1.md:25`). The six mask tests
  in `shop08_facts.md:69` pass unchanged. **An unexplained flag-off difference is a failed check to fix**, never
  repaired by replaying the baseline. If an intentional compatibility change is needed, the build stops for a reviewed
  plan amendment that replaces the identity promise before any new baseline is played.
- **A2 Migration identity (old mask).** M0: every migrated tensor except `shop_row.weight` equals shop04c's
  (`torch.equal`); `shop_row.weight` equals it on the mapped columns and is zero at input index 61; step counter equals
  START; optimizer state matched by parameter name as 3.5. M1: on every decision state of shop04c_sK's arm-A play of the
  20 deals (all three copies), the migrated model given the 63-wide observation and the old mask picks the same greedy
  action as shop04c on the 62-wide observation, on every state; legal logits agree within 1e-5.
- **A3a Fixed-state measurement (new mask, all three migrated copies).** On those recorded states, with three frozen,
  separately reported denominators per copy: shop states with 2 or more jokers; shop states with at least one
  represented agent-legal Left entry (index below 32); shop states with 2 or more jokers but no represented swap. On the
  second set: mean legal swap probability mass; share of states where the greedy action changes from shop04c's; ties,
  exact (equal top logits) and near (top two legal logits within 1e-4 of each other). The first two sets must be
  nonempty (they are the A3/A4 denominators); an empty one fails A3 for that copy and never passes silently. The third
  set is reported as a count and share of the first and may be zero; any metric conditioned on it is N/A when it is
  empty, never a numerical pass (Sol plan r2 finding 5). Injected overflow and fallback cases stay in A5.
- **A3b Untrained greedy rollouts.** Each migrated copy plays the same 20 non-panel deals greedily with the new mask and
  cap, no training, AO off: visits that reach the cap, immediate undos, agent swaps per visit, invariant failures (must be
  0), truncations.
- **A3 escalation thresholds, per copy** (predeclared, conservative escalation points, not validated learnability or
  loop cutoffs): escalate if mean swap mass on A3a's second set is **< 0.5%** (exact zero or underflow is reported as
  such), or if greedy picks a swap on **> 25%** of that set. Exactly 0.5% or exactly 25% does not escalate. Escalation
  stops the build and goes to the owner and Sol. Running anyway, or changing the initialisation, needs a prospective
  plan amendment before production; the build thread does not choose one.
- **A4 Rows past 32, per copy.** On A3a's first set, the share of states with a Left entry at index 32 or more.
  **> 5%**: plan amendment (the description misses too many swaps); 5% or less: reported.
- **A5 Python/Rust parity.** On recorded and injected shop states (5, 6 and 7 jokers, a Negative sixth joker,
  duplicates of one key, a pack excursion, a 32-row overflow): equal 62-column shop rows and equal masks on both routes
  with the flag off; equal 63-column shop rows and equal masks with the flag on; the cap counter equal over scripted
  trajectories. **Injected fallback tests, both routes, flag on:** a shop state and a `selecting_hand` state where only
  idle entries remain, each with the cap open and with the cap exhausted: the mask never contains a type 16-20 entry or
  an ineligible type-15 entry, and an empty result raises with diagnostics. **Two Mac checks from the facts**
  (`shop08_facts.md:138-145, 257-258`): (i) one native swap step and one Python swap step from the same state give the
  same state hash; (ii) AO's `classify`, `noop_reason` and `target` give the same result on the native snapshot and the
  wheel `to_dict()` of equivalent states, including instance ids (sort_ids), abilities and copy jokers. (ii) does not
  add AO to training; it settles the open unknown.
- **A6 Lane smoke (disposable).** Both arms, three lanes, 102,400 steps per copy, gates every 50k, in a separate clone
  (the shop05 smoke, `rust_port/shop05/preregistration.md:284-298`), about 10 min. Records steps/s per arm; every gate
  passes; manifests show module digest, flag, swap-rule config and `init_from` hash. Its deal names are the production
  ones (production replays them from counter 0); its runs never supply weights, rows or results, and it does not count
  as training under the freeze rule.

**T. Training validity, per copy (lanes).** shop05's rules (`rust_port/shop05/preregistration.md:213-219`) with one
stated change:
- Unchanged: untrunk at each gate and on the final, against the shop04c final; update health in the first 500k (mean
  approx_kl of the last 12 updates above 0.02, or clip fraction above 0.15); S1 (training blinds 1.5 below the run's own
  reference window START + (20k, 50k]); S3 (truncations above 1% of episodes since the previous check).
- **S2, changed (an explicit plan decision for the owner).** S2 compares `agent_steps_noswap` (per episode,
  `agent_steps - agent_swaps`) averaged over the same completed-episode buffer, in both the reference window and the
  check window; never a subtraction of unmatched TensorBoard windows or action shares. Counts must be nonnegative and the
  control's `agent_swaps` must be 0 (else the check is broken). The threshold (1.5x) is unchanged. In the control this is
  numerically today's S2. **Consequence, stated:** S2 no longer detects swap churn. Swap churn is bounded by the cap and
  watched separately: total agent steps, swap reward cost, cap-hit visits and undos are logged at every gate. This is a
  departure from "health gates as shop05"; the stricter alternative (S2 on total agent steps, a treatment copy that
  fires it stopped and counted against the recipe) is the fallback the owner or Sol may pick.
- A fired rule stops that seed (`<RUN>_sK_stopped_<step>`): diagnosis, an advisor round, the owner. The seed is a
  **declared stopped copy**: reported, counted against the recipe, never replaced quietly.
- Early-warning signs at 300k (monitoring, `notes/campaign_protocol.md:40-41`), plus: treatment swap share above 20% of
  shop actions, or undos above half of all swaps. Reported, not stop rules.

**V. Evaluation validity (each existing final, AO on and AO off).** For every final that exists (not a declared stopped
copy): exactly deals 100000-100299 once each in every evaluated cell; an attempted but incomplete panel is an
**INVALID RUN** (stop, keep every file, no verdict; a rerun needs an amendment, a Sol review and a new cache identity).
- V2 Masks: agent `masked_taken` 0; 0 dead ends; 0 invariant failures; control agent swaps 0; treatment: 0 type-16
  swaps, 0 hand-phase swaps, 0 agent swaps at index 32 or more, at most 10 agent swaps in any visit (from `visits.csv`).
- V3 AO accounting, kept from shop07 (`scripts/shop07_check.py:186-200`; `joker_order_rule.py:384-415`;
  `rust_scripted_shop.py:1010-1022, 1121-1132`): 0 refused swaps; every firing ends in the target order; a no-op firing
  has no swaps and every firing is in scope; `steps = engine_steps = agent_steps + rule_swaps`; `rule_swaps` equals the
  summed firing swaps; one `game_end` row per game; AO's cap extension and restoration exact. Tests cover AO after the
  agent has used all 10 swaps and AO swaps at table indices 32 or more (agent-only restrictions do not apply to AO).
- V4 Truncations (**a disclosed departure from shop07**, whose checker rejects every truncation,
  `shop07_check.py:191-192`): an ordinary agent-budget truncation (the 600-step cap reached by agent steps) is kept,
  counted per copy in both arms, and every one is reviewed before acting on HELPS. It keeps the blinds it reached. An
  AO swap that ends an episode, a refused scripted swap, or wrong cap accounting is INVALID.

**E. Exposure, per available treatment copy.** Each existing treatment final must have at least **30 distinct games of
300 with at least one executed agent swap**, the bar shop06 and shop07 used (`shop06_plan.md:82-85`;
`rust_port/shop07/preregistration.md:95-97`). It shows that the agent used the action, not that its reordering helped
or survived AO. Readouts beside it: games with a net reordering exit (3.4 (b)), undos, AO kept/changed. A copy below 30:
**INADEQUATE EXPOSURE** for that copy ("the pre-agreed minimum exposure was not met"); its pair cannot support a verdict.

**P. Primary statistic and the gated verdict.** Statistic: `shop08r_sK+shopAO` minus `shop08c_sK+shopAO`, blinds beaten
per game, paired by deal within copy; per deal the mean of the available copies' differences; CI = mean +/- 1.96 x sd /
sqrt(300) (`logs/shop01c_primary.py:22-23, 66-73`). `shop01c_primary.py` (with the new `--base-suffix`) prints it; its
output is labelled an **ungated statistic** until V and E pass. `shop08_check.py verdict` reads the V and E results and
the declared stopped copies, and gives the verdict:
- A **valid pair** is copy K with both finals present, V passed for both, and E passed for the treatment.
- **HELPS:** three valid pairs, CI above 0, review clean -> write up; bring the next step to the owner (e.g. swaps on in
  every later arm).
- **HURTS:** CI below 0 over the valid pairs present (one, two or three) -> write up; swaps stay masked in later arms
  unless the owner decides otherwise.
- **NO MEASURED READING:** otherwise; with fewer than three valid pairs it reads "NO MEASURED READING (fewer than three
  pairs)", even with a positive CI.
- **INADEQUATE EXPOSURE:** all treatment copies present fail E; statistics descriptive. If some copies fail E and others
  pass, the failing pairs are named and left out, and the rules above apply to the rest.
- **No valid pair:** no primary estimate.
- Declared stopped or unrun copies are named; any INVALID cell stops the verdict (V).
- Tested branches (frozen with the tool): three valid pairs with CI above 0, below 0 and spanning 0; one copy stopped
  with CI above 0 (no HELPS) and below 0 (HURTS); one copy with inadequate exposure and a positive CI (no HELPS); all
  copies inadequate; no pairs; an incomplete panel (INVALID); duplicate deals refused.
- The interval is over these 300 deals and these copies, not future copies. Every outcome goes back to the owner. No
  rule, cap, column or gate changes after results.
- **Review before acting on HELPS:** truncated games, cap-hit visits, undos, joker sales next to swaps, dead ends; any gain
  through an engine loophole does not count (`AGENTS.md:35-36`).

**Secondary (descriptive, never decides; exact paired coverage required).**
- `shop08r_sK+shopAO` minus `shop04c_sK+shopAO` ("better than today's system"; mixes the recipe with 1M more steps) and
  `shop08c_sK+shopAO` minus `shop04c_sK+shopAO` ("more training"), same tool with both suffixes.
- **AO-off cells, evaluated for both arms** (`reevaluate.py` plain rows `shop08c_sK`, `shop08r_sK`) and the shop05
  attribution contrasts (`rust_port/shop05/preregistration.md:225-234`): r_on - r_off, c_on - c_off, r_off - c_off (the
  full trained-recipe difference without AO at evaluation, not "learned order alone"), and the per-deal interaction,
  computed, not assumed zero.
- Agent swaps per game by ante; visits with swaps; cap-hit visits; undos; net reordering exits; acquisition changes;
  AO kept vs changed the agent's exit order; S before and after AO; copy jokers and targets at blind entry; Blueprint and
  Brainstorm buys per affordable offer; per-ante pass rates; wins; shortfall at the last blind.

## 5. Threads and campaign obligations

- The questions thread (mcp:6420cdba) owns this plan: Sol council, owner confirmation of 3a and approval; then it
  launches the build thread and settles once the launch is logged and committed.
- **Build thread** "shop08 build" (Opus 5.5, medium effort): section 6 steps 0-8 and 10-11; owns its heartbeat and
  deletes it at close.
- **Run thread** "shop08 runs", launched by the build thread after the freeze: step 9 (lanes, panels, completion wakes,
  its own heartbeat).
- Campaign protocol step 6 at every checkpoint (`notes/campaign_protocol.md:48-61`): after each finished training copy,
  after the training arms finish, and after each evaluation (AO on, AO off): log the result with its source, commit data
  and log, and run a fresh Sol advisor round; relay checked findings.
- A thread settles only when its results and decision trail are committed and pushed as the owner's rules require, its
  final steers are sent, it has no running job, wake or open owner question, and its heartbeat is deleted. Sending a
  final steer alone is not enough.
- Close-out: the protocol's show-me-your-work audit and an independent trail review with an "Attention" section
  (`notes/campaign_protocol.md:63-67`); push main after the write-up (round 9 Q6, `owner_questions.md:354`).

## 6. Build steps (build thread; all compute on the Mac `ssh mac`, `~/jru/wt_launch`; Linux for git and edits only)

0. **Pick-up** (`notes/campaign_protocol.md:9-15`): start row in `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`;
   Mac state (`~/jru/wt_launch` clean at a known commit; shop04c finals present with their hashes; whether
   `~/jru/shop05_work/module/venv` exists); heartbeat armed.
1. **Blast radius** (skill `blast-radius`) on: `RunWrapper.action_masks` and Rust `wrapper_mask`/`EnvConfig`/`py_vec`;
   both describers and `N_FEATURES` readers (`shop_view.py`, `rust_shop_view.py`, `shop.rs`, `native_env.py`,
   `shop_head.py`); `evaluate.make_env`, `run_panel` and `reevaluate.evaluate_row` (flags by position,
   `rust_port/shop07/facts/reorder_code_facts.md:110`); the panel cache identity; AO's executor and the driver's
   `assert mask[a]` exception; AM's counter (swaps would count as actions, `shop07_facts.md:141`); the blind recorder;
   the six mask tests. Prove the one fact each change is safe because of, by running code.
2. **Tests first** (skill `tdd`): flag-off identity; the agent-mask invariant and fail-closed path (A5's injected
   fallback cases); Left-only, shop-only, index-below-32; cap and reset semantics (pack excursion, new episode, AO swaps
   not counted); 62- and 63-column rows; migration column map and optimizer map by name; untrunk on a migrated zip;
   undo and net-reordering readouts on hand-built visits; the S2 variant; `shop08_check.py` verdict branches (section 4 P);
   `--base-suffix`.
3. **Code:** Rust flag, phase-aware mask, 63-column describer; Python mirror; `scripts/shop_swap_rule.py` (counter,
   final filter, invariant) and the training layer; trainer `--shop-swaps` (manifest, `ACTION_SHARE_TYPES`, swap and
   `agent_steps_noswap` records); `make_env` kwarg, `reevaluate.ROWS` entries for the six finals only, panel identity;
   evaluation streams (3.4); `scripts/shop08_migrate.py`; `scripts/shop08_mac_lanes.sh` and launch/watch scripts; the
   S2 variant in `shop02_checks.py` (new option; old commands unchanged); `scripts/shop08_check.py` (V, E, verdict,
   readouts).
4. **Mac module** from a clean clone; E_fixtures, cargo test, native suites (A1); parity (A5).
5. **Migration and acceptance** A2-A4 on the non-panel deals; migrated zips and hashes recorded.
6. **Verdict tool:** `logs/shop01c_primary.py --base-suffix` (default empty, so every earlier command prints the same
   output); tests: exact 300-deal coverage, duplicates refused, all three copies, a missing pair named; the shop07 primary
   reproduced byte for byte (`shop08_facts.md:286-288`).
7. **Review:** `review-diff`, then a fresh GPT-6.1-Sol code review (xhigh, priority; AGREE with no open objection, at
   most 3 rounds, then the owner). Lane smoke A6.
8. **Pre-registration** `notes/decisions/rust_port/shop08/preregistration.md` (sections 2-4 verbatim, commands, module
   digest, migrated hashes, non-panel deal block, A1-A6 results, measured costs); fresh Sol freeze review; clean-clone
   regression of the affected suites on the Mac (`rust_port/shop05/preregistration.md:263-277` and the shop07 list);
   sha256 and commit in a campaign-log freeze row.
9. **Runs** (run thread): `launch_mac.sh <frozen sha>`; lanes K = 1, 2, 3 side by side; completion wake per lane and a
   heartbeat (about 2 h). Then on each existing final: plain rows (`reevaluate.py`), the AO panel
   (`rust_shop_panel.py --agents <finals> --arms AO --fresh --out runs/shop08_panels/ao_<stamp>`, workers from
   `scripts/machine.py`), `shop08_check.py` V and E, then the record pass (`--record`, no games played) into
   `data/jackdaw_0.2.3/`. Log-and-advisor checkpoints as section 5.
10. **Results:** `shop08_check.py verdict`; Sol results review; lab-notebook entry, README row, results page, both URLs
    to the owner; failure readouts and the next hypothesis.
11. **Close:** heartbeats deleted; handoff rewritten; Mac `~/jru/wt_launch` restored clean; close-out review; main
    pushed; threads settled per section 5; questions round for the next pass in a new questions thread.

## 7. Cost (Mac; projections, actuals recorded before production)

| Item | Projection | Basis |
|---|---|---|
| Training, 6 copies x 1M, 3 lanes side by side | about 1 h 5 min to 1 h 15 min wall plus gates | shop05 smoke 573-589 steps/s plain, 528-535 with a Python layer (about 9%), about 30-32 min per copy (`shop08_facts.md:27-29`; campaign row 316). The swap layer is assumed to cost about what AM's did; A6 measures it. Swaps use steps, so a fixed budget plays fewer games; that is part of the recipe |
| A6 lane smoke | about 10 min | shop05 smoke 21:05:59-21:13:24Z (`rust_port/shop05/preregistration.md:284`) |
| A1-A5 non-panel games and checks | about 30-60 min | 20 deals x (arm A, arm AO, 3 copies x A3b) plus forward passes and two parity checks; not measured |
| Module build and Mac suites | about 1.5-2 h, again after any Rust change | shop05 trial module and suites (campaign rows 311-312; suites 1 h 23 min, `rust_port/shop05/preregistration.md:263-270`) |
| Evaluation: 12 cells (2 arms x 3 copies x AO on/off), 3,600 games | about 26 min | old-policy projection: AO about 8 min and plain rows about 5 min per 3 copies (`shop08_facts.md:217-219, 244`); many agent swaps add decisions and recorded rows and can raise this |
| Build to freeze | **6 to 12 h, unmeasured** | elapsed thread spans, not active work: shop07 about 3 h with no Rust (git af4922b 17:15 -> c65f1ac 20:12 SGT, 11 Nov); shop05 about 4.75 h with one Rust change and a module (e69df2c 03:53 -> 370ac66 08:39 SGT). shop08 adds the first tensor migration, a width change on both routes and two parity checks; a parity failure could add a day |

Data: shop07's precedent was about 5 MB packed (`owner_questions.md:334`); shop08's two new model sets, AO-off cells and
new streams are unmeasured. Cost measurements never use panel performance to change the recipe.

## 8. Risks

- **Swap loops.** An immediate undo is a no-op that costs steps. The cap bounds a visit at 10 swaps; undos and cap hits
  are logged. S2 (non-swap) does not watch swap churn; the cap and the gate readouts do.
- **-0.02 per swap.** Each agent swap costs the step reward (`obscompat.rs:78`), 2% of a blind's +1. The benefit comes
  only in a later blind, so PPO may learn never to swap. Then E fails: INADEQUATE EXPOSURE, not a null.
- **Duplicated exchange entries** would double the mass on each exchange: removed by masking type 16 (3.2).
- **Sparse signal.** Order pays off in a later blind's score through gamma 0.99; 1M steps may be too few.
- **Blueprint rarely bought:** 4 of 40 and Brainstorm 5 of 27 affordable Ante 4-7 offers; copy jokers on 2% of late
  boards (`shop08_facts.md:225-227`).
- **AO overwrites learned order** at most late exits (2). A real ordering skill can show as NO MEASURED READING.
- **Starting swap logits** are not controlled by the zero init (3.5); A3 escalates at the extremes.
- **Mask fallback.** The flag-on invariant fails closed (3.2); a fallback halts the run instead of reopening idle actions.
- **Migration or parity bug.** A2 and A5 gate it; the native swap step and AO's native target are untested today.
- **Rows past 32 and boards over five jokers:** partial reachability and view (3.2, 3.3); A4 and A5 measure.
- **Truncations** remain possible for a long game (3.2 headroom); S3 and V4.
- **Reused deals and panel** (3.7); **train/test mismatch** (3.6); **observation not honest** (2).
- **Module venv** may be gone on the Mac; step 0 checks and A1 rebuilds.

## 9. Selected rules (from Sol plan r1 answers 1-8)

1. **S2:** the non-swap version (section 4 T), same per-episode definition in both arms, over the same episode buffer;
   S1, S3, update health and the loop readouts kept. Neither S2 form proves absence of truncation or reward hacking.
2. **Cap 10** per visit, with the reachability disclosure (3.2); no cap search on the panel.
3. **Exposure 30** games per copy with an executed agent swap; narrow wording (it shows use, not benefit); net
   reordering, undo and AO kept/changed readouts beside it.
4. **No neighbour block** this pass; the limitation is disclosed (3.3) and boards of more than five jokers are in A5.
5. **A3 thresholds** 0.5% and 25% are predeclared escalation thresholds, not learnability or loop cutoffs; escalation
   goes to the owner and Sol; proceeding needs a prospective amendment.
6. **Deal streams:** existing convention, with the disclosures in 3.7.
7. **AO-off cells:** evaluated for both arms, descriptive; r_off - c_off is the full recipe without AO, not learned order.
8. **V3:** AO semantics kept with the accounting boundary of section 4 V3/V4; a swap is scripted only by
   `RunWrapper.scripted`, never by type.

Other defaults: run names `shop08c`/`shop08r`; type 15 only; one `SWAP` column with the fill in 3.3; zero init and
mapped optimizer state; agent swaps at index 32 or more excluded and counted; lane order control then treatment.

### Decisions for the owner (in the approval request)

1. **S2 changed:** counted without agent swaps, in both arms (stricter alternative: S2 on total steps).
2. **Cap 10** agent swaps per shop visit (six-joker boards cannot always reach every order in one visit).
3. **Exposure 30** games per treatment copy with at least one agent swap.
4. **AO-off cells** evaluated for both arms (about 10 min, descriptive).
5. **AO out of training** in both arms (train/test mismatch disclosed).

## 10. Not in this pass

Neighbour description block; AO inside training; hand-phase swaps and in-blind copy switching
(`shop08_facts.md:228-230`); a new deal namespace; teacher work from LH (branch C).

## 11. Review history

- Facts: Sol facts r1 OBJECT (finding 1 fixed), r2 AGREE (`advisor/rust_port/shop08_facts_sol_r1.md`,
  `shop08_facts_sol_r2.md`).
- Plan draft at dcf6bc7. **Sol plan r1 OBJECT (4 blocking)** (`advisor/rust_port/shop08_plan_sol_r1.md`, 17be684).
  This revision answers it:

| r1 finding | Where answered |
|---|---|
| 1 (blocking) fallback reopens idle actions | 3.2 agent-mask invariant, fail closed, AO separate; A5 injected fallback tests; section 4 V2; risks |
| 2 (blocking) incompatible verdict, completeness, missing copies | section 4 V (declared stopped vs incomplete panel), E (per available copy), P (gated verdict in `shop08_check.py`, ungated statistic, tested branches) |
| 3 (blocking) A3/A5 not executable; missing AO-target parity | A3a / A3b split, frozen denominators, ties with tolerance, per-copy boundary comparisons; A4 per copy; A5 62/63 columns and checks (i) and (ii) |
| 4 (blocking) smoke vs freeze; A1 response | section 4 opening sentence; A6 budget and exclusion; A1 failure handling; 3.8 final-model readout |
| 5 S2 definition and headroom claim | section 4 T (S2); 3.2 headroom wording; 3.4 training records; 9.1 |
| 6 net-change readout and undo logging | 3.4 (swaps.csv, undo by pair, per-visit counts, order readout apart from acquisition) |
| 7 AO executor invariants; V4 departure | 3.2 "AO is separate"; section 4 V3, V4 |
| 8 optimizer by name; observation disclosure; pinned boards | 3.5; section 2 observation disclosure; section 2 scope |
| 9 costs as projections; 12 cells / 3,600 games; data volume | section 7 |
| 10 per-run advisor checkpoints, settling, close-out, main push | section 5; section 6 steps 9-11 |
| Answers 1-8 to the open points | section 9 |

- Revision at d26b8aa. **Sol plan r2 AGREE** (`advisor/rust_port/shop08_plan_sol_r2.md`): no blocking finding; ready for
  the owner. Applied: finding 5 (A3 third set may be empty, metrics on it N/A). Carried to the pre-registration and the
  `shop08_check.py` interface (finding 2): E is read on the treatment's AO-on games, and the authoritative interval uses
  only the valid pairs defined in P; an ungated interval over unexposed pairs is never reused as the verdict's interval.
  Implementation review enforces both halt conditions of the flag-on mask rule (finding 1).
