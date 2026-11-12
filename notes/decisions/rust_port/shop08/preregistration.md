# shop08 on jackdaw 0.2.3: pre-registration (learned joker reordering in the shop, +1M continuation; branch A)

FROZEN 12 Nov 2026 (build thread "shop08 build", mcp:3abfd0a1) after the fresh GPT-6.1-Sol freeze council: r1 OBJECT
(`advisor/rust_port/shop08_freeze_sol_r1.md`, every finding fixed), r2 AGREE with no open objection
(`advisor/rust_port/shop08_freeze_sol_r2.md`). Hashes in `freeze.sha256`; commit and this file's sha256 in the campaign-log
freeze row. Written from the owner-approved plan
`notes/decisions/shop08_plan.md` (Sol plan r1 OBJECT fixed, r2 AGREE; owner approval 12 Nov 2026 with follow-up 3a = A and
cap 10; `notes/decisions/owner_questions.md` "shop08 plan approval"), the facts `notes/decisions/shop08_facts.md`, and the
Sol plan r2 interface notes (`notes/decisions/advisor/rust_port/shop08_plan_sol_r2.md` findings 1, 2). At the freeze this
file's sha256, the frozen hashes (`freeze.sha256`) and the commit go into the campaign log
(`notes/decisions/jackdaw_rust_upgrade_campaign.tsv`) **before any production training step or panel game**. Every later
change is a dated amendment row written before it takes effect; a change of substance (arms, seeds, rule, cap, column,
verdict rule, gates, evaluation route, budget) goes to the owner first. No rule, cap, column or gate changes after results.
Times: the log in UTC, the owner in SGT.

## Owner decisions in force (12 Nov 2026; the owner may change them until the freeze, frozen after it)
1. Branch A (learned reordering), follow-up 3a.
2. Cap: 10 agent swaps per shop visit (raised in a later pass only if the cap-hit and undo logs show it binds; never mid-pass).
3. S2 counted without agent swaps, in both arms (stricter alternative S2 on total steps not taken).
4. Exposure: at least 30 games of 300 per treatment copy with an executed agent swap (read on the AO-on cell).
5. AO-off cells evaluated for both arms (descriptive).
6. AO out of training in both arms.

## Verbatim from the plan (sections 2-4, lines 32-377 of `notes/decisions/shop08_plan.md` at 3161179)

### 2. Hypothesis and controls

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

### 3. Design

#### 3.1 Arms and names

| | Control `shop08c_sK` | Treatment `shop08r_sK` |
|---|---|---|
| Start | `runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_sK/final.zip` (sha256 in `rust_port/shop05/start_models.sha256`) | the migrated zip `shop08r_init_sK.zip` made from that file (3.5), its sha256 frozen with the parent's |
| Trainer flags | shop05c's: `--shop-actions --discard-menu --actions 640 --seed-in-prefix --native --native-threads 4 --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2 --timesteps START+1000000 --seed K` (`rust_port/shop05/preregistration.md:186`) | the same plus `--shop-swaps` |
| Swaps | masked (as today) | type 15 in the `shop` phase, cap 10 per visit (3.2) |
| Evaluation | greedy; AO on (primary) and AO off (secondary) | the same |

Training seeds 1, 2, 3 per arm. One flag, `shop_swaps`, switches every treatment change on both routes. With it off,
behaviour must be identical to today (gate A1); an unexplained flag-off difference is a failed acceptance check.

#### 3.2 Which swaps the agent gets, the cap, and the mask invariant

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

#### 3.3 The swap description (one new column)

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

#### 3.4 What the treatment logs (agent swaps apart from AO swaps)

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

#### 3.5 Model migration (treatment start)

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

#### 3.6 AO inside training: OUT for this pass

AO is not run inside training in either arm. Reasons:
- One change at a time. Training with AO in the loop was its own option (round 9 Q3 option B, `owner_questions.md:351`).
- Costs and untested semantics. Each AO swap through native `step_one` is a full agent step: -0.02 reward, it counts
  toward the 600 cap and `run/agent_steps`, and no API marks a step as scripted (`shop08_facts.md:125-127, 134-137`).
  A training layer would also have to handle a swap that ends the game, terminal observations and reset, reward
  aggregation, and a missing NextRound at the cap (`shop08_facts.md:277-279`). None of this is built or tested.

Disclosed consequence: in both arms training has no AO and evaluation has AO. The mismatch is the same for both arms,
as for shop07's AO on the shop04c finals. The treatment learns orders in a world where its exit order stands.

#### 3.7 Deal streams

Both arms keep the existing continuation convention: `--seed-in-prefix`, env i of copy K plays `TRAIN<K>x<i>_<counter>`,
the counter from 0 in each new run folder (`rust_port/shop05/preregistration.md:203-204`;
`train_ppo_baseline.py:480-483`). Disclosures: both arms replay the training deals shop04c began with
(`shop08_facts.md:295-297`); once actions diverge, each fixed-step run completes a different number of deals (swaps use
steps, so the treatment may finish fewer games). Training names are `TRAIN`-prefixed strings; panel deals are integer
seeds 100000-100299 (`AGENTS.md:147-148`), so they never overlap. The panel has been used before and to choose this
direction; this is not confirmation on unseen deals.

#### 3.8 Launcher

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

#### 3.9 Native module

Any Rust change gives a new module digest (`shop08_facts.md:29-32`). As in shop05
(`rust_port/shop05/preregistration.md:197-199`), the module is built once, from a clean clone of the commit that fixes
the native tree, before acceptance; A1, A5 and A6 run on it; the pre-registration records its sha256 and that the
native tree is unchanged at the frozen commit. A Rust change after that (for example from the code review) means a
rebuild and a rerun of A1, A5 and A6. The one module serves both arms' training. Whether the shop05 venv
`~/jru/shop05_work/module/venv` still exists is unknown (`shop08_facts.md:266`); step 0 checks. Evaluation stays on the
official 0.2.3 wheel venv `~/jru/venvs/py-rust023` (`shop08_facts.md:26`).

### 4. Decision procedure (frozen before any production training or panel game)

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

## Interface notes carried from Sol plan r2 (binding)
- **E is read on the treatment's AO-on games** (the primary cell), per available treatment copy.
- **The authoritative interval uses only the valid pairs defined in P.** An ungated interval over additional unexposed
  pairs (the `logs/shop01c_primary.py` output) is never reused as the verdict's interval; `scripts/shop08_check.py verdict`
  computes the interval over the valid pairs only.
- **Both halt conditions of the flag-on mask rule are enforced** (finding 1): a flag-off idle fallback, and an empty mask,
  each raise (fail closed) on both routes, including a fallback that would otherwise leave an eligible Left action.

## Amendment AM1 (owner-approved 12 Nov 2026, before any production training or panel game)
Before production, the predeclared A3 escalation fired for all three zero-SWAP-column initializers (greedy swap on 85.45% /
65.86% / 70.24% of A3a set 2; `rust_port/shop08/build/a3_escalation.md`, `a2_a4_20261112T0257Z.json`). Following
owner-approved amendment B ("go with the recommended approach", `owner_questions.md` "shop08 A3 escalation"; specification
`advisor/rust_port/shop08_a3_escalation_sol_r1.md` findings 2-9), we retained the mapped zero input column and every
inherited weight and optimizer state, and added one learnable swap-only output-logit scalar per treatment copy
(`shop_swap_bias`, `scripts/shop_head.py`: `z_i = shop_out(...) + shop_swap_bias * shop_actions[i, 62]` inside
`shop_logits`, so sampling, PPO evaluation and greedy prediction use it alike; ordinary head optimizer settings; fresh Adam
state). Its initial value was determined by the same frozen rule for every copy, targeting 2.00% mean total legal swap
mass on that parent's fixed non-panel acceptance states (A3a set 2, game deals 797500-797519; `scripts/shop08_calibrate.py`);
the three values, state and code hashes and the repeated A2-A4 results are recorded below. These states were used for
calibration, not strength evaluation. The plain continuation control was unchanged. The result tests this amended whole
recipe with AO at evaluation; it does not isolate ordering skill or the scalar's effect. No production or panel outcome
selected the initializer. `untrunk` accepts exactly this one extra key and never passes on a moved scalar or row alone
(`scripts/shop02_checks.py`). The superseded zero-bias zips and reports are kept, not overwritten.

## Clarifications of the implementation (version 1; tested; none changes the plan's rule or verdict)
1. **Rust stateless rule** `table::swap_mask` (`SWAP_RULE_VERSION` 1, `SWAP_MAX_INDEX` 32): today's `wrapper_mask` (untouched;
   flag off calls only it), then types 15-20 cleared, then type-15 entries set in phase `shop` at index < 32 within the
   prefix mask; an error (Python `RuntimeError`) when the flag-off idle fallback would fire or the result is empty.
   `NativeEnv::action_masks` returns a `Result`; flag off is infallible as before.
2. **The cap** lives in Python (`scripts/shop_swap_rule.py`): `SwapCounter` (visit semantics of shop05's `VisitCounter`),
   `cap_filter`, `check_invariant` (raises `SwapMaskError`). Training: `SwapLayer` around `NativeVecEnv(shop_swaps=True)`
   reads each env's phase and table types (`table_types_one`, a new read-only accessor) at every decision, applies the cap
   and the invariant to every env's mask at every `action_masks` call, and raises naming the env, deal, episode, engine
   step, phase, counter, table types and base mask. Evaluation: `RunWrapper(shop_swaps=True)` runs the same functions
   (`agent_mask`); its counter is advanced only in `reset` and `step` (never by `action_masks`), and only for non-scripted
   steps, so AO's swaps never count; AO reads the base mask (`rw.env.action_masks()`) as in shop07.
3. **Undo** is an agent swap exchanging the same two sort_ids as the agent's immediately previous action in the same visit.
4. **Flag-on `action_masks()` at game over raises** (an empty table); no driver asks for a mask after the episode ends.
5. **S2 records in every run**: the trainer's callback derives `run/agent_swaps` (SwapJokersLeft + SwapJokersRight from
   `run/action_counts`) and `run/agent_steps_noswap` per completed episode, in the same buffer as `run/agent_steps`, in both
   arms; `shop02_checks.py stop RUN STEP START --s2-noswap control|treatment` reads them (control: any nonzero swap record,
   or no record, breaks the check). The old `stop` command is unchanged.
6. **Evaluation streams** (flag-on agents only; flag-off rows and files byte-identical, A1): `swaps.csv` (`SWAP_COLUMNS`),
   per-visit `agent_swaps, swap_cap_reached, swap_undos, exit_seen, acquisition_changes, net_reorder, acquired_moved,
   ao_fired, ao_changed_exit` joined onto `visits.csv` rows, per-game `agent_swaps, visits_with_swaps, visits_at_cap,
   swap_undos, swap_over_cap, net_reorder_exits, engine_steps, rule_swaps, agent_steps` in `runs.csv`. The exit readout is
   taken at the agent's NextRound decision, before AO.
7. **AO-off cells** are evaluated twice: `reevaluate.py` plain rows (per_seed.csv, `shop08{c,r}_sK`) and arm A of
   `rust_shop_panel.py --arms A AO` (the recorded streams for V); `arm_a_check` ties the two.
8. **Panel identity** gains `swaps: shop_swap_rule.CONFIG` for flag-on agents only; flag-off identities unchanged.
9. **`hand_drift.py`** pads a zero SWAP column for a 63-column model (drift states are hand-phase; asserted all-zero rows).
10. **Guards added after review-diff r1** (`build/review_diff_r1_disposition.md`), flag on only: `RunWrapper.action_masks`
    asserts the engine's raw mask equals the table prefix (the rule's base mask); `RunWrapper._took_swap` raises on an
    executed type 15-20 action the rule does not allow (as `SwapLayer.step_async` does in training); `evaluate.make_env`
    and `native_env` assert 32 shop rows. The mask and executed-action guards raise `SwapMaskError` during play (fail
    closed; a complete results.json holds none); the 32-row guards raise `ValueError` when the env is built, before any game.
11. **`swaps.csv` carries the table `index`** of each agent swap; `shop08_check.py` V2 fails a treatment row whose index
    is missing or at least 32.
12. **`swap_over_cap`** counts excluded index-32+ Left entries on states reached by an agent step or a reset; the
    intermediate states of AO's scripted swaps advance the visit counter but are not read, so AO-on and AO-off cells
    count alike (training has no scripted step). Per state, as plan 3.2's "each excluded entry is counted".
13. **`acquisition_changes`** (3.4 (a)) is the sum of additions plus removals over every observed board transition of the
    visit (shop and pack decisions) plus the exit transition (Sol code r1 finding 2), so a joker bought and sold in one
    visit counts 2; reorders count 0.
14. **Gate readouts** (`shop02_checks.py stop`, readouts only, never stop rules): `swap/bias` (the mean of the scalar's
    TensorBoard records over the trailing window (STEP - 50k, STEP]; the trainer logs the parameter's value every rollout),
    the swap reward cost (0.02 x agent swaps), the swap share of agent
    shop actions, the undo share of swaps, and `early_warning` naming plan 4 T's signs (share above 20%, undos above half).

## Acceptance before the freeze (A1-A6; non-panel deals 797500-797519)

All on the Mac; the deal block 797500-797519 was checked unused in the campaign log before its first use. No production
training step and no panel game was played before the freeze.
- **Module (plan 3.9):** built once from a clean clone of `5093ba5` (`~/jru/shop08_work/module/wt`, fresh target dir, new
  venv; `build/module_build.sh`, `build/module_STATUS.txt`): `balatro_native/_native.abi3.so` sha256
  **a29e497e503d99ea16d4ac2a33f9d0be81624a5c374c1c1ca5a028fc869138a5**, native tree `2f88e84b`, jackdaw `_core` 1daf7510,
  `JACKDAW_SHA` cb107f4d, `BELL_GUARD_VERSION` 1, `SWAP_RULE_VERSION` 1, `SWAP_MAX_INDEX` 32. Venv
  `~/jru/shop08_work/module/venv` (both arms' training). Evaluation stays on `~/jru/venvs/py-rust023` (official 0.2.3 wheel).
- **A1 Flag-off identity: PASS** (`build/module_acceptance.txt`). E_fixtures: 3,588 natural records compared, 0 differences
  against the c3ba9118 reference; cargo test (all) pass; native pytest 151 passed; the six mask tests 32 passed, 1 skipped.
  Python route: shop04c_s1 arms A and AO on the 20 deals at `5093ba5` against pre-shop08 `765ebbc`: 22 recorder CSVs
  identical (`shop07_check.py same`, `ao_firings.csv` included); `results.json` differs only in the wall-clock `seconds`
  field (no new key).
- **A2 Migration identity (old mask): PASS**, all three copies (`build/am1_calibration_acceptance.md`,
  `build/am1_a2_a4_20261112T0330Z.json`, sha256 cf00d231...). M0 ok; M1: 0 action mismatches, maximum legal-logit
  difference 0.0, 0 hash mismatches over 2,285 / 2,192 / 2,261 decision states.
- **A3a / A3b / A4** with the AM1 start models: greedy swap on 1.57% / 1.84% / 1.55% of set 2 (ceiling 25%), mean swap mass
  0.0200 (floor 0.5%); A3b: 0 invariant failures, 0 forbidden swaps, 0 swaps at index 32 or more, 0 dead ends, 0
  truncations (agent swaps 66 / 20 / 35, cap-hit visits 6 / 0 / 2, undos 38 / 0 / 11); A4: 0%. No escalation. The
  superseded zero-bias run (A3 escalation, `build/a3_escalation.md`) is kept. **Route:** AM1 calibration and A2-A4 ran on
  the Python route (`shop08_acceptance.envs()` builds `evaluate.make_env`; interpreter `~/jru/venvs/py-rust023`, the
  official 0.2.3 wheel), not on a native module. A5 on the acceptance module is the Python/native parity bridge, and A6
  runs the real native trainer from the AM1 zips. (Campaign-log row 2026-11-12T05:53:36Z "A2-A4 (run on the dev module ...) stand" was
  wrong about the route; corrected in a later row.)
- **Start models** (`start_models.sha256`): shop08r_init_s1 f8cfc493..., s2 41ae6366..., s3 3f49d7b2..., each with its
  parent shop04c_sK final hash; b = -22.2011318 / -15.6677771 / -21.3263931 (float32).
- **A5 Python/Rust parity: PASS** on the module (shop08 suites, 219 passed with `test_shop01c_primary_suffix.py` and
  `test_shop03_checks.py`): recorded and injected shop states (5-7 jokers, a Negative sixth joker, duplicate keys, a pack
  excursion, a 32-row overflow) with equal 62- and 63-column rows and masks; the cap counter over scripted trajectories;
  injected fallback cases (shop and `selecting_hand`, cap open and exhausted) fail closed on both routes; check (i) equal
  state hash after one native and one Python swap step; check (ii) AO's classify / noop_reason / target equal on the
  native snapshot and the wheel `to_dict()`. **Training layer** (`tests/test_shop08_layer.py`, Sol code r1 finding 1):
  the real `SwapLayer` over a 2-slot `NativeVecEnv` in lockstep with one `RunWrapper` per slot through swaps to the cap,
  pack excursions, new visits and autoreset (equal masks via `get_action_masks`, rows, counters, readouts, rewards).
- **A6 Lane smoke: PASS** (attempt 2; 06:01:42-06:08:02Z, 14:01-14:08 SGT): separate clone at `96f0c8f`
  (`~/jru/shop08_work/smoke2/wt`, shop04c finals and drift states linked read-only, hashes checked), module venv a29e497e,
  three lanes side by side, both arms, 102,400 steps per copy, gates every 50k (`LANE_STEPS=102400 GATE_EVERY=50000`).
  shop08c 790 / 786 / 786 steps/s, shop08r 683 / 692 / 687 (the swap layer and the wider head cost about 13%). Every gate
  passed in both arms (21 per arm: untrunk, health, stop S2 at both milestones, untrunk final); `LANE_EXIT 0` x 3.
  Manifests: module a29e497e, native tree 2f88e84b, not dirty, guard 1, `init_from` = the shop04c_sK hash (control) or the
  AM1 start model hash (treatment), `swap_layer` (version 1, cap 10, type 15, max index 32, native rule version 1).
  Treatment readouts at the final gate (sampled training, about 100k steps): agent swaps per episode 1.01 / 1.14 / 0.63,
  swap share of shop actions 2.3% / 2.9% / 1.6%, undo share 16% / 13% / 19%, cap-hit visits per episode 0.018 / 0.010 /
  0.017, over-cap 0, `swap/bias` trailing-window mean -22.20 / -15.66 / -21.33 (start -22.20 / -15.67 / -21.33), no early-warning sign.
  **Attempt 1** (05:55:57-06:00:07Z, clone `27e9f44`) failed in the treatment arm before any training step: the trainer
  read `balatro_native.SWAP_RULE_VERSION`, which only `balatro_native._native` exports (no test ran the trainer with
  `--shop-swaps`); fixed in `96f0c8f` (Python only, no module rebuild); its logs are kept in
  `~/jru/shop08_work/smoke/attempt1/`. Smoke runs live only in the smoke clones; none supplies weights, rows or results.
- **Code review:** review-diff r1 (`build/review_diff_r1_{standards,spec,disposition}.md`; 14 findings, 10 fixed, 4 kept
  or disclosed). Fresh GPT-6.1-Sol council: r1 OBJECT (SwapLayer lifecycle not tested; acquisition_changes at the
  endpoints only), both fixed; r2 AGREE with no open objection (`advisor/rust_port/shop08_code_sol_r{1,2}.md`).
- **Full suite** (Mac, dev module, file by file): 14 files fail identically at the pre-shop08 commit 3161179 (legacy
  Python-jackdaw imports, `RunWrapper.raw_state`, older lane scripts); none is caused by shop08. The slow simulator files
  `test_rs_board_sequence`, `test_rs_deck_value`, `test_rs_lookahead`, `test_rs_shop_valuation` pass. (The dev-venv
  `test_rs_shop_decisions` run was stopped unfinished; the formal run below replaces it.)
- **Clean-clone regression at the freeze candidate** (plan step 8; Sol freeze r1 finding 1;
  `build/regression_run.sh`, `build/regression_SUMMARY.txt`; Mac `~/jru/shop08_work/regress/`, logs per file in
  `logs/`): clean clone of `c661ee4` (dirty 0), 06:17:16-07:12:39Z (14:17-15:12 SGT), one process per file,
  `OMP_NUM_THREADS=1`, `JRU_S3_EVERY=1` (every recorded game file). Module venv (a29e497e): native + shop05 native-layer
  suites 151 passed; the six mask tests 32 passed, 1 skipped; shop08 suites + `test_shop01c_primary_suffix` +
  `test_shop03_checks` 219 passed. Official wheel venv: `test_rs_shop_decisions` **21 passed, 0 skipped** (55 min; as
  shop05's 21), `test_rs_lookahead` 8, `test_shop07_lh` 18, `test_shop07_ao` 102 passed 11 skipped (the VALUES keys no
  crafted hand triggers, as shop07), `test_rs_shop_panel` 7, `test_shop_offers` 3, `test_spectral_layer` 22 passed 4
  skipped (needs the native module, as shop05), `test_panel_compare` 10, `test_shop06_af` 32, `test_shop06_check` 13,
  `test_shop05_panel_arms` 10, `test_shop05_search_rule` 21, `test_rs_scripts` 8. Three failures, each diagnosed:
  (a) `test_rs_first_campaign::test_lane_fails_closed_when_a_required_milestone_is_missing` (22 passed, 1 failed): the
  Mac-only failure shop05 recorded (`rust_port/shop05/preregistration.md:273-276`: the test sets `PY=/bin/true`, absent
  on macOS, exit 127); not caused by shop08. (b) `test_shop06_recorder::test_af_resume_returns_every_stream_and_counter_unchanged`
  (17 passed, 1 failed, `KeyError: 'swap_log'`): caused by this build's review-r1 change that keeps flag-off results
  free of `swap_log`; the test now compares every other stream and asserts no swap stream on a flag-off job. (c)
  `test_shop08_rule::test_head_bias_only_on_swap_policies` on the wheel venv (138 passed, 1 failed, `No module named
  'balatro_native'`): it builds the native observation space; it now skips without the module (it passes on the module
  venv). Both fixes are test-only (`48d1d98`); in a clean clone of `48d1d98` the affected files rerun: wheel venv
  `test_shop06_recorder` + the shop08 Python suites + `test_shop01c_primary_suffix` + `test_shop03_checks` 156 passed,
  2 skipped (the two native-only tests); module venv `test_shop08_rule` 14 passed. No file under `~/jru/wt_launch/runs`
  changed during the regression.

## The runs (plan step 9; the run thread "shop08 runs"; Mac)

- **Checkout and interpreters:** `~/jru/wt_launch` set to the frozen commit by a bundle fetch (clean). Training PY =
  `~/jru/shop08_work/module/venv/bin/python` (module a29e497e, checked by the launcher and each lane); evaluation PY =
  `~/jru/venvs/py-rust023/bin/python`. Start models: `runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_s{1,2,3}/final.zip`
  (checked against `rust_port/shop05/start_models.sha256`) and `~/jru/shop08_work/migrated_am1/shop08r_init_s{1,2,3}.zip`
  (checked against `start_models.sha256`, parent included).
1. **Training:** `bash notes/decisions/rust_port/shop08/build/launch_mac.sh <frozen sha>`: lanes K = 1, 2, 3 side by side,
   each `shop08_mac_lanes.sh shop08c K && shop08_mac_lanes.sh shop08r K`, 1,000,000 steps per copy from START (each
   shop04c_sK zip's own counter). Gates at START + 250k / 500k / 750k: untrunk against the shop04c final, update health
   in the first 500k, S1, the S2 variant (`--s2-noswap control` / `treatment`), S3; a fired gate stops that copy
   (declared stopped, plan 4 T). On the final only untrunk gates; the final `stop` call (S1-S3 values and the swap
   readouts) is a readout, not a stop rule. Completion wake per lane (`build/watch_lane.sh`) and a heartbeat (about 2 h)
   in the run thread; crash recovery `RECOVER=1` after an amendment row.

Evaluation shell variables (from the repo root `~/jru/wt_launch`): `PY=$HOME/jru/venvs/py-rust023/bin/python`;
`W` = the workers `scripts/machine.py` recommends at launch; `PANEL_DIR=runs/shop08_panels/panel_<stamp>` (UTC stamp);
`AGENTS` = the existing finals among `shop08c_s1 shop08c_s2 shop08c_s3 shop08r_s1 shop08r_s2 shop08r_s3`; `STOPPED` =
`--stopped <declared stopped copies>` or empty.
2. **Plain rows (AO-off, greedy):** `$PY scripts/reevaluate.py --agents $AGENTS --workers $W --worker-threads 1`
   -> rows `shop08{c,r}_sK` in `data/jackdaw_0.2.3/`.
3. **Panel:** `$PY scripts/rust_shop_panel.py --agents $AGENTS --arms A AO --workers $W --worker-threads 1 --chunks 4
   --fresh --out $PANEL_DIR`.
4. **Snapshot, validity, exposure:** `cp -p $PANEL_DIR/results.json $PANEL_DIR/results.validated.json` (then
   `chmod a-w`; kept unchanged; V, E and the readouts read this file, because the record pass rewrites `results.json`
   with new wall-clock `seconds`). `$PY scripts/shop08_check.py validity --results $PANEL_DIR/results.validated.json
   $STOPPED --json-out $PANEL_DIR/V.json` (exit 1: INVALID RUN, stop, nothing recorded, owner told);
   `$PY scripts/shop08_check.py exposure --results $PANEL_DIR/results.validated.json $STOPPED --json-out
   $PANEL_DIR/E.json` (exit 2 names the copies below 30 exposed games; the run continues to the predeclared verdict
   branches for inadequate exposure; it is never a reason to retune or replay).
5. **Record:** `$PY scripts/rust_shop_panel.py --agents $AGENTS --arms A AO --workers $W --worker-threads 1 --chunks 4
   --out $PANEL_DIR --record --entry "entry <N>"` (same agents, arms, chunks and identity, no `--fresh`: reuses every
   cached game and plays none; arm A checked against step 2's plain rows) -> rows `shop08{c,r}_sK+shopAO` and folders
   `shop_baseline/shop08{c,r}_sK+shopAO` and `+ownshop`. Afterwards check that every job was reused (no game played) and
   keep both `results.json` and `results.validated.json`.
6. Campaign protocol step 6 after each finished copy, after the training arms and after each evaluation: log row,
   commit, a fresh Sol round.

## Verdict tools (frozen with this file)

- Order (plan section 4): T (lanes) -> V -> E -> P. A later step is read only if every earlier one passed.
- **Verdict** (after the record pass): `$PY scripts/shop08_check.py verdict --validity $PANEL_DIR/V.json --exposure
  $PANEL_DIR/E.json --per-seed data/jackdaw_0.2.3/per_seed.csv $STOPPED --out $PANEL_DIR/verdict.txt`: the interval over
  the valid pairs only; HELPS / HURTS / NO MEASURED READING / INADEQUATE EXPOSURE / no primary estimate / INVALID RUN as
  plan 4 P.
- **Ungated statistic** (labelled descriptive, never the verdict's interval): `$PY logs/shop01c_primary.py --arm shop08r
  --suffix +shopAO --base shop08c --base-suffix +shopAO --label-ungated --data data/jackdaw_0.2.3/per_seed.csv --out
  $PANEL_DIR/primary_ungated.txt`.
- **Secondaries and readouts** (descriptive): `$PY scripts/shop08_check.py readouts --results
  $PANEL_DIR/results.validated.json $STOPPED --per-seed data/jackdaw_0.2.3/per_seed.csv --out $PANEL_DIR/readouts.txt`
  (AO-off contrasts and interaction, against `shop04c_sK+shopAO`, swap readouts, wins, truncations);
  `$PY logs/shop01c_primary.py --arm shop08r --suffix +shopAO --base shop04c --base-suffix +shopAO --label-ungated --data
  data/jackdaw_0.2.3/per_seed.csv --out $PANEL_DIR/secondary_r_vs_shop04c.txt` and the same with `--arm shop08c` and
  `--out $PANEL_DIR/secondary_c_vs_shop04c.txt`.
- **Review before acting on HELPS:** truncated games, cap-hit visits, undos, joker sales next to swaps, dead ends; a gain
  through an engine loophole does not count.
- Training gates: `scripts/shop02_checks.py` (`untrunk`, `health`, `stop --s2-noswap`) called by `scripts/shop08_mac_lanes.sh`.
- The files and their sha256 are listed in `freeze.sha256` (repo-relative paths, Sol freeze r1 list); the launcher
  refuses to start unless that file exists, is nonempty and `shasum -a 256 -c` passes.

## Budget (measured)

| Item | Measured / projected |
|---|---|
| Training, 6 copies x 1M, 3 lanes side by side | about 21 min per shop08c copy (790 steps/s) and 24-25 min per shop08r copy (about 690 steps/s): about 50 min per lane (two arms in sequence) plus gates, three lanes side by side (A6) |
| Plain rows (6 finals) and the panel (2 arms x 6 finals, 3,600 games) | about 30-40 min (shop07 AO about 2.2 CPU-s per game; agent swaps add decisions) |
| Validity, exposure, verdict, readouts | minutes |

## Disclosures

- Panel deals 100000-100299 have been played by every earlier agent and chose this pass's direction (shop07: AO beat arm A
  by +0.311 blinds); this pass reuses them.
- The treatment start was amended before production (AM1, above) after the predeclared A3 escalation fired; the
  calibration used the non-panel acceptance states. The result tests the amended recipe, not ordering skill alone.
- Build games: deals 797500-797519 (A1-A5, calibration); A6 smoke training with the production deal names `TRAIN<K>x*`
  in a separate clone (`~/jru/shop08_work/smoke`); none supplies weights, rows or results. The A5 layer test also plays
  autoreset deals `S08LAYERx{i}_*`.
- Not covered by an end-to-end state: a shop state where only idle entries remain on the training route (covered by
  synthetic tables, the cargo unit test and the layer's error mapping); a nonzero `swap_over_cap` in the layer test (the
  vector cannot inject index-32+ states; covered by injected A5 states on both routes). `swap_over_cap` can differ between
  routes only for an episode that ends in a shop with Left entries at index 32 or more (RunWrapper reads the terminal
  state, SwapLayer does not); it is a readout, never a gate.
- `SwapLayer.step_async` validates slots in order and raises on the first bad one, after updating lower slots' counters;
  the raise halts training (fail-stop, not a rollback).
- The swap reward cost (0.02 per agent swap) appears in the gate readout and follows from `run/agent_swaps`; it is not a
  separate TensorBoard record. The shop-action denominator of the early-warning share counts `UseConsumable` in every phase.
- Rule slips in the build thread (all logged): stray `python3` invocations on the Linux box (one by this thread, two by
  sub-agents; empty or trivial, no project code run), and one aborted calibration launch before any output (AM1 report).
