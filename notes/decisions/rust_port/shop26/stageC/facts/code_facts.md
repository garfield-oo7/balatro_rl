# shop26 Stage C: code facts for planning

Planning thread, 21 Nov 2026. Read-only facts for the Stage C plan (`shop26_plan.md` sections 4, 5, 7, 9;
`shop26/stageB_prereg.md` sections 5, 6, 13). Worktree branch `shop26-stageC` at 2f0d27cd5. `origin/jackdaw-rust-upgrade`
has since moved one commit ahead (c9f1714d4, notes only: `handoff.md` and the campaign log). Paths are relative to the
repository root unless absolute. "Verified" means I read the line or ran the command. "Not verified" marks the rest.

**What I read under `jobs/`, and why (over the brief's "a handful of files").** All reads were on one core under
`nice`, read-only, with no games and no `Rebuilt` replays. I read all 982 Kk side files
(`jobs/shop26/run/out/KkAO2_{tranche,rest}/side/*`, 47 MB gzip) to count labels per lineage, to recompute the bank
sha256 and to recompute every label's observation sha256. I read all 60 checkpoint shards of `out/ao2_initial/ckpt`
(169 MB) for the AO2 timings, and one of 150 scan shards. I read the three shop13c finals' `data` entries with
`unzip -p` and hashed them. I wrote nothing under `jobs/`.

## 1. Which Stage C pieces exist

Search: `git grep -l -E 'step_one_scripted|joker_order_layer|ao-train|ao_train'` on origin/jackdaw-rust-upgrade,
origin/round29, shop26-build, shop26-run, joker-order-training-plan, origin/main, round27 and round28. It finds only
notes (`shop26_plan.md`, `shop26/plan_v1_superseded.md`, `shop26/facts/facts.md`). `git log --all -S` for the same
four strings finds only notes commits (9df428125, 6b78ea722, the t3 checkpoint 005485bbc, which adds notes only).

| Piece | State | Evidence |
|---|---|---|
| Native scripted step `step_one_scripted` | **Not found.** | The native vector exposes `step`, `step_one`, `reset_one`, masks, `table_tuples_one`, `snapshot`, `phase`, `game_seed`, `step_count` and the table RNG state, with no scripted step and no cap setter (`native/crates/balatro_native/src/py_vec.rs:140-302`). `NativeEnv::step` always runs `ws.run.before_step` (agent step +1, action count +1) and `after_step` (reward from `R_STEP = -0.02`) (`native.rs:177-200`; `obscompat.rs:470-479`). The comment at `obscompat.rs:470` says "`scripted` is never set in the envs ported". `git diff --stat 97fa9d015 HEAD -- native` is empty. |
| Python scripted step (evaluation route only) | Exists. | `RunWrapper.scripted` (`scripts/balatro_wrappers.py:36-40, 228, 370`): no step cost, not an agent step. Executors raise the inner cap by one per step (`joker_order_rule.py:411, 424`; `copier_trade_rule.py` `execute`). `shop26_stage_b.Rebuilt.step(a, scripted=True)` does the same on a rebuilt state (`shop26_stage_b.py:394-406`). |
| `scripts/joker_order_layer.py` | **Not found.** | Two precedents. `spectral_layer.SpectralLayer` is a `VecEnvWrapper` that drains scripted steps with `step_one`, so each step costs -0.02 and counts toward the cap (`spectral_layer.py:17-36`). `shop_search_rule.SearchLayer` changes the training mask through `env_method("action_masks")` and reads `venv.snapshot_of(i)` (`shop_search_rule.py:131-163`). Both are wired in `train_ppo_baseline.py:766-785`. |
| AO2's decision as a pure function | Exists. | `joker_order_rule.decide_v2(d, scorer=None)` takes a shop snapshot dict and steps nothing (`joker_order_rule.py:574`). `VERSION_2 = 2`, `ANTES_2 = 1..8` (`:479-480`). `fire_v2(env, rw, ...)` plays the swaps on the evaluation stack only (`:725-744`). The estimator seed comes from the state alone: `replacement_rule.state_seed(d)` = sha256("shop26\|run.seed\|game.round"), first 8 bytes (`replacement_rule.py:261-265`). `Estimator.from_state` and `scores_in_order` are at `:284-342`. |
| `--ao-train` trainer flag | **Not found.** | `grep add_argument scripts/train_ppo_baseline.py` lists no such flag (`:384-477`). |
| Shop teacher and loader | **Not found.** | The only teacher hook is `lh_teacher` (below). |
| Probe tool (P(sale) x P(buy \| sale)) | **Not found.** | What exists: `shop26_stage_b.Rebuilt` (restores a saved state into a fresh evaluation stack, `shop26_stage_b.py:342-411`), `sale_reaches_buy` (`:278-294`), and coverage's use of it (`shop26_readout.py:579-622`). Labels save `alt_sales` for the all-sale probe (`shop26_stage_b.py:232`). The F4b facts script `shop26/facts/buy_probability/buy_probability.py` computes P(acquire) by injection; it is a facts script, not a tool. `scripts/shop18_probe.py` is a teacher-loss probe on `lh_teacher` labels. |
| Lane scripts for shop26 | **Not found.** | Lane scripts that start from shop13c: `scripts/shop13_mac_lanes.sh`, `shop18_mac_lanes.sh`, `shop19_mac_lanes.sh` (`grep -ln shop13c scripts/*.sh`). |
| `lh_teacher` | Exists. Hand-play only. | Described below. |

**`lh_teacher` (`scripts/lh_teacher.py`) as it is today.**
- Hook. `attach(model, dirs, coef, steps, batch, seed, log_path, target)` switches the model's class to a subclass whose
  `train()` runs PPO's `train()` and then `teacher_step` (`:494-533`). Checkpoints stay plain MaskablePPO zips. The
  trainer calls it when `--teacher-labels` is given (`train_ppo_baseline.py:860-875`). `--teacher-labels` needs
  `--init-from` or `--resume` (`:538-539`). A recovery must repeat the same labels digest and settings (`:633-659`).
- Loader. `load_labels` reads lh_teacher's own format: one `.json` plus one `.npz` per game (`obs_*`, `mask`, `a_lh`,
  `types`) (`:284-315`). It keeps label kinds `forced` and `searched` (`USED`, `:82`). Held out: deal % 10 == 9
  (`HELDOUT_MOD`, `:254-260`). It refuses the panel and 920000-921999 (`:34-35`). `labels_digest` hashes every label
  file (`:318-326`). It cannot read the shop26 side files.
- Loss. `teacher_nll` (v1) is -log pi(label row) on SB3's masked, normalised logits for any non-Discard label, and
  -logsumexp over Discard rows for a Discard label (`:334-346`). For a SellJoker or BuyCard label, v1 is therefore the
  masked cross-entropy of the labelled row over the state's mask, if the batch carries the label's own mask.
- Step. Batches come from `np.random.default_rng([1212, seed, num_timesteps])` with `replace=False`, so `n >= batch`
  is required (`attach` refuses `n < batch`, `:519-520`). The step uses the PPO optimizer and PPO's gradient clip.
  Logged per update: CE, batch agreement, KL(before, after) on 512 rollout states; held-out agreement every 20
  updates (`:448-491`).
- Coefficient and schedule. Defaults 1.0, 1 step, batch 256 (`DEFAULT_*`, `:256`). **No on/off schedule:** the step
  runs after every PPO update for the whole run. `grep -n 'until\|schedule' lh_teacher.py` finds nothing.

## 2. shop19 F's recipe and the seeds already used

Sources: `notes/decisions/rust_port/shop19_plan.md` section 2; `scripts/shop19_mac_lanes.sh`; the smoke manifest
`notes/decisions/rust_port/shop19/build/smoke/manifest_shop19fa_s1.json`; `shop19/results/out/lanes.txt`.

- Trainer: `scripts/train_ppo_baseline.py`, started by `shop19_mac_lanes.sh` (`:303` fresh, `:319` recovery).
- Flags (`shop19_mac_lanes.sh:123`): `--shop-actions --discard-menu --actions 640 --seed-in-prefix --native
  --native-threads 4 --obs-version v2 --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2 --reseed`,
  plus `--init-from runs/.../shop13c_sK/final.zip --timesteps START+1,000,000 --seed <seed_of K> --run-name
  shop19f?_sK`. `seed_of` is at `:125`; F runs pass no `--deal-seed` (`deal_args`, `:131`). `OMP_NUM_THREADS=1` (`:135`). No `--keep-ckpt` (the flag came
  later, disk review 17 Nov).
- Values from the zips and manifest: n_steps 512, n_envs 5, batch 1024, n_epochs 10, lr 1e-4, ent 0.01, gamma 0.99,
  max_steps 600 (the smoke manifest's args; the shop13c finals' `data`: n_steps 512, n_envs 5, batch 1024,
  n_epochs 10, `policy_kwargs {'offers': True}`).
- Rollout: 512 x 5 = 2,560 steps. The lane checks it on every milestone and on final.zip (`ROLLOUT=2560`, `:118`,
  `check_rollouts`).
- Updates in +1M: SB3 collects whole rollouts until `num_timesteps` reaches the target, so ceil(1,000,000 / 2,560) =
  391 updates, and final.zip sits at parent + 1,000,960. Direct evidence: shop13c_s1 went from its anchor 5,005,312
  (manifest `milestone_anchor`) to 6,006,272 in its final zip, which is +1,000,960. Each `train()` adds n_epochs (10)
  to `_n_updates`.
  195 updates = 499,200 steps (plan section 4).
- Checkpoints: `milestone_callback` saves at the first step at or past anchor + k x 50,000 (`MILESTONE = 50_000`,
  `train_ppo_baseline.py:262`; callback after it). The +500,000 save happens 800 steps into rollout 196, so it holds the
  weights after 195 updates. Its sidecar `ppo_<m>_steps.json` lists `[n_updates, num_timesteps, approx_kl,
  clip_fraction]` of the finished updates. `--keep-ckpt-at STEP` only keeps the first existing checkpoint at or past
  STEP (`ckpt_prune_callback`, help text at `:412-413`). No file is written at parent + 499,200, so the +500k milestone
  is the only post-update-195 file unless new code saves one.
- Start counters (`unzip -p final.zip data`): shop13c_s1 6,006,272; s2 6,005,872; s3 6,006,272. Saved seeds 1, 2, 3.
  sha256 164f0d2cc035 / e0a25f7e0112 / 68de30e43479, matching the pins. Linux copies of all three (same sha256):
  `~/personal_projects/balatro_rl/jobs/round28/run/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/final.zip`
  and the backup `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/final.zip`
  (`find` over `~/personal_projects/balatro_rl` and `~/balatro_backup`). `jobs/round28/run` is a job copy whose
  clean-up went to the owner and was not approved (campaign row 2026-11-21T15:27:54Z: "Round 27 and Round 28 cleanups
  NOT approved"). AGENTS.md names `archive/jru/shop20_work/...` as the kept finals; that path is not on Linux
  (`ls archive`: round24, round27, round28, shop22, shop25), so it is presumably the Mac's.
- Seeding. `--reseed` makes `MaskablePPO.load` seed torch, numpy and the vector from `--seed`. Without it the load
  seeds all three from the zip's saved seed (help text and comment, `:473-477`; code `:819-828`). Training deals: env i plays `TRAIN{seed}x{i}_{counter}`, or `TRAIN{deal_seed}x{i}_...` with
  `--deal-seed` (`deal_prefix`, `:506`). Each env's first reset plays the numeric deal `str(s + i)`, where s is the
  seed the vector was seeded with, and reseeds the table RNG (`native/.../env.rs:196-208`). The smoke log shows it: `env 0 deal 0 51 (first reset, num_timesteps
  6006272)` (`shop19/build/smoke/deal_names_shop19fa_s1.txt`).

**Seeds already used from the shop13c finals** (`lanes.txt`; `shop18_mac_lanes.sh:125-126`;
`shop19/facts/stream.md` section 2; continuations evaluated in `data/jackdaw_0.2.3/eval_summary.csv`: shop18c, shop18d,
shop18t and shop19 ra-fc only):

| Run | PPO seed | Deal prefix | First-reset numeric deals |
|---|---|---|---|
| lineage chain to shop13c, shop18c_sK, shop18t_sK (no `--reseed`) | the zip's saved seed (K) | TRAIN{K}x | K .. K+4 |
| shop18d_sK (no `--reseed`, `--seed K+10`) | the zip's saved seed (K) | TRAIN{K+10}x | K .. K+4 (from the load path; not verified in a log) |
| shop19ra / rb / rc_sK | K+20 / K+30 / K+40 | TRAIN{K}x (`--deal-seed K`) | K+20.. / K+30.. / K+40.. (+4) |
| shop19fa / fb / fc_sK | K+50 / K+60 / K+70 | TRAIN{K+50/60/70}x | K+50.. / K+60.. / K+70.. (+4) |

So prefixes TRAIN1x-TRAIN3x, TRAIN11x-13x, TRAIN51x-53x, TRAIN61x-63x and TRAIN71x-73x are used. Reseeded PPO seeds
21-23, 31-33, 41-43, 51-53, 61-63 and 71-73 are used. First-reset numeric deals are the sets 1-7, 21-27, 31-37, 41-47,
51-57, 61-67 and 71-77 (seed s plays s to s+4, so lanes overlap: seed 51 plays 51-55, seed 52 plays 52-56). The
non-reseeded rows assume the vector took the zip's seed, as the load path says; only shop19fa_s1's deal log was read. **Not verified:** the Mac's `runs/` was not inspected, so an unevaluated continuation from
shop13c would be missed.

## 3. The label bank on disk

- Where. `~/personal_projects/balatro_rl/jobs/shop26/run/out/KkAO2_{tranche,rest}/side/shop13c_sK+ov2_KkAO2/<deal>.json.gz`.
  982 files, 47 MB: tranche 71 / 75 / 59, rest 274 / 268 / 235 files per lineage. The rest out ran at 0da72a735
  (`out/KkAO2_rest/manifest.json` `git`); the tranche ran earlier and I did not read its manifest. `git diff --stat 97fa9d015 0da72a735 -- scripts native` shows only
  `build_results_page.py`, `shop25_interim.py` and `shop25_record.py`, none in `shop26_stage_b.CODE_FILES`.
- A side file is `{"deal", "arm", "snapshots", "labels"}` (`shop26_stage_b.Game26.side`, `:159-160`). Snapshots are
  `{"step", "d", "rebuild"}`.
- A label holds (`shop26_stage_b.at_exit`, `:221-241`; read in 922012 and 922018 of s1): `kind` (sale or buy), `row`,
  **`obs` in full** (per key: dtype and nested data lists), `obs_sha`, `mask_true` (indices of legal rows) and
  `mask_len` (640), `table` (type, entity, cards per row), `alt_sales` (the legal SellJoker rows), `d` (the game dict),
  `rebuild` (table RNG state, pickled ObsCompat, max_steps, step_count, agent_steps), `step`, `k_step`, `pair_valid`,
  `direct`, `copier_key`, `copier_sid`, `sold_key`, `sold_sid`. The observation keys and shapes equal the shop13c
  model's observation space (14 keys, for example `joker` (5, 15), `shop_item` (10, 9), `shop_actions` (32, 62)).
- Recomputed from the stored lists: `obs_sha` matches for all 1,336 fitting labels (0 mismatches, 7 s on one core).
  `mask_len` is 640 for all of them.
- `shop26_readout.py bank` (`:625-646`) checks that the Kk outs hold exactly the family's eligible games
  (`k_cells`), reads each game's labels through `trade_labels` (side record against the results row and the K log,
  `label_ok`, `:542-576`), and keeps valid labels on fitting deals 922000-925499. It hashes json.dumps of the sorted
  rows (lineage, deal, step, k_step, kind, row, obs_sha, mask_true, table).
- Recomputed from the side files alone with the same row tuple and sort: 1,336 labels, sha256
  1f6f13cf34cf8d50e20b55473b33aa40272028997a338927db9610cd850f5400, equal to `stageB/records/bank.txt`. The
  side-files-only pass skips `bank`'s cross-checks against `results.json`.
- Counts of valid fitting labels (all strata, both copiers):

| Lineage | Blueprint direct buy | Blueprint sale + buy pairs | Brainstorm direct | Brainstorm pairs | Labels |
|---|---|---|---|---|---|
| s1 | 23 | 107 | 21 | 97 | 452 |
| s2 | 22 | 115 | 6 | 108 | 474 |
| s3 | 16 | 122 | 0 | 75 | 410 |

  Valid labels on probe deals 925500-926999 (not fitting): 174 / 167 / 151. The gate's coverage
  (`stageB/records/gate.txt`, Blueprint-only stratum): purchases 130 / 137 / 138, full-board pairs 99 / 105 / 118,
  evaluable probe paths 36 / 41 / 39 (all tried rebuilds passed), coverage met on every lineage, route "C1: value
  confirmed".
- **Conclusion.** A teacher can load the policy observation, the full mask and the label row straight from the side
  files and check the bank hash with no replay. The table's action types (for a typed loss) are in `table`. Only the
  probe tool's alternate-sale replay needs `Rebuilt`.

## 4. Code drift since the frozen Stage B code (97fa9d015)

```
git diff --stat 97fa9d015 HEAD -- scripts native requirements-rust.txt
 build_results_page.py 45, replacement_rule.py 328, round27_check.py +1143, round27_record.py +302,
 round28_check.py +1727, round28_record.py +217, rust_scripted_shop.py 182, rust_shop_panel.py 456,
 shop25_interim.py +42, shop25_record.py +153   (10 files, +4555 -40)
git diff --stat 97fa9d015 origin/round29 -- (same paths)
 the above plus boss_list.py +185, finalize_panel.py 96, lhf_rule.py +933, round29_check.py +1768;
 rust_scripted_shop.py 281, rust_shop_panel.py 819   (14 files, +7992 -47)
```

Per file on the Stage B and Stage C path (per-file `git diff --numstat` against 97fa9d015):

| File | HEAD | round29 | Touches AO2, K, recorder, Rebuilt or observation code? |
|---|---|---|---|
| joker_order_rule.py, copier_trade_rule.py, shop26_stage_b.py, shop26_readout.py, shop26_check.py, shop26_expected_identity.py | unchanged | unchanged | no |
| train_ppo_baseline.py, lh_teacher.py, native_vec_env.py, native_env.py, spectral_layer.py, shop02_checks.py, shop19_mac_lanes.sh | unchanged | unchanged | no |
| observation code: balatro_wrappers, evaluate, obs_compat, honest_view, hand_features, discard_menu, shop_view, rust_shop_view, scored_menu, shop_head, slot_head, rust_score, rust_shop_state, public_view | unchanged | unchanged | no |
| `native/`, `requirements-rust.txt` | unchanged | unchanged | no |
| replacement_rule.py | +322 -6 | same | No. Hunks at lines 67, 82, 207-208, 1351-1363, 1408-1423 and 1591+ (RR78 config, `in_scope(..., antes=ANTES)` with the old default, `reroll(floor=None)` with the old default, B1 appended). `Estimator`, `from_state`, `scores_in_order`, `state_seed` and `ao_order` (`:242-342`) are outside every hunk. |
| rust_scripted_shop.py | +174 -8 | +273 -8 | Not the s26 hooks. Adds arms LH2RR78AOa4, LH2RR78B1AOa4 (and LHF2RR78AOa4 on round29), RR's antes, B1 and LHF hooks behind their flags, and `check_deal` with the Round 27/28/29 refusals. 971000-973999 and 934000-939999 are in no reserved block. |
| rust_shop_panel.py | +432 -24 | +794 -25 | Additive. Round 27/28/29 routes and streams; the hand recorder gains a `step` field only when `record_step` is set (round29). It also edits the shared runner path that s26 runs use, read on both sides of `git diff 97fa9d015 HEAD`: `ShopController(..., agent=agent)` (default `""`); the pre-game deal loop calls `rss.check_deal(s, arm, any_copy=True)` in place of the shop20/21/22/25 checks, adding the Round 27/28 refusals; `read_deal_list` gains `allow_empty=False` and `text=None`; the results head takes `lists or lh_lists`, which is `lists` on an s26 run. For shop26's deals (in no reserved block) these give the same games and fields. Not verified by a run. The s26-only branches (`:758-771`, side files, sealed summary) are unchanged. |
| finalize_panel.py | unchanged | +90 -6 | List outputs and ckpt pair checks; not on the s26 game path. |

**Byte identity against behaviour.** `shop26_stage_b.code_pins()` hashes the 39 `CODE_FILES` into every s26 identity
(`:46-58, 87-90`). Compared with `notes/decisions/rust_port/shop26/expected_identity.json`, all 39 match at 97fa9d015,
and three differ at HEAD and on origin/round29: `replacement_rule.py`, `rust_scripted_shop.py`, `rust_shop_panel.py`. So
any `rust_shop_panel.py --expect expected_identity.json` run fails its identity check at HEAD. That is a byte check:
the diffs above add flagged code paths and the generalised deal checks above, and keep the s26, AO2, K, recorder, estimator and observation code as it was.
`Rebuilt` checks no code pins. It imports `evaluate.make_env`, `balatro_wrappers`, `rust_score` and jackdaw, all
unchanged. Not verified by a run: that a `Rebuilt` replay at HEAD gives the same bytes as at 97fa9d015.

The Stage B run thread wrote: "Stage C must pin the code it rebuilds saved states with (e.g. 97fa9d015), not branch
head" (campaign log row 2026-11-20T01:16:25Z). No worktree sits on 97fa9d015 code today: shop26-run is at 626d41557,
whose scripts differ from 97fa9d015 in replacement_rule, rust_scripted_shop and rust_shop_panel; shop26-build is at
52a73115f; `jobs/shop26/run` holds outputs and runner scripts, with no checkout.

**Conclusions.**
- Label loading needs no pinned code: the labels and their hash come from the side files.
- Rebuilds for the probe tool (`Rebuilt`, `sale_reaches_buy`) run on unchanged modules at HEAD. Binding them to the
  Stage B identity by bytes needs a job copy at 97fa9d015, or a new expected identity for the new head.
- Training (`train_ppo_baseline.py`, native vector, `native/`) is unchanged since 97fa9d015, so it can run at the
  current head. Stage C's `native/` change starts from the same `native/` tree.
- Evaluation with an s26 arm at HEAD fails `--expect` against the Stage B identity file. Stage C needs its own expected
  identities whatever the head.
- Merging round29 adds the LHF arm, the Round 29 reservation 980000-982499 and the finalize-panel list checks. It
  touches no s26, AO2, K, trainer or native code. It changes the same three pinned files again, so an expected
  identity made before the merge goes stale after it.

## 5. Evaluation arms

- shop26 arms in `rust_scripted_shop.ARMS` (`:130-138`): `AO26` (AO plus the recorder), `AO2`, `KkAO2`, `KfAO2`,
  `KkAO`, `KfAO`. All carry `s26=True`. `AO2` is `dict(scripted=False, money=False, ao2=True, s26=True)`: the network
  plays the hands, with no LH and no RR.
- The Round 27 baseline `LH2RR78AOa4` = `dict(lh=2, ao=True, lh_var=(8, 2, 4, False, 8), rr78=True)` (`:125`).
- Exit order in `_play_seed` at a greedy shop NextRound (`rust_scripted_shop.py:1653-1748`): R or RB where flagged, RR (and B1), then the s26
  recorder and K (`s26.at_exit`), then AO2 (`s26.ao2_exit`), then AO v1 (`jor.fire`) if `ctrl.ao`. Each step
  re-resolves NextRound. The flags are read independently in `ShopController.__init__` (`:860-877`). No code forbids
  combining them.
- **An `LH2RR78AO2a4` arm does not exist and needs code:** an ARMS entry, plus the identity block and streams the panel
  writes only for `s26` arms (`rust_shop_panel.py:150, 282-289`).
  - Without `s26`, AO2's config and log stay out of the identity and rows (`rust_scripted_shop.py:1878-1881`).
  - With `s26`, the panel runs the Stage B path (next item).
  - RR's estimator scores every board in AO v1's order: `Estimator.scores` calls `ao_order`, which uses
    `jor.target` (`replacement_rule.py:242-250, 329-334`; `evaluate` uses `est.scores`, `:444, 486`). In such an arm,
    RR would rank trades in AO order while AO2 sets the exit order.
- **Every s26 arm is fenced to Stage B.** `rust_shop_panel.py:758-771`: any s26 arm, and any `--deal-list` run, needs
  `--out`, `--expect` and `--deal-list`, plays one arm per out, refuses `--record`/`--record-from` and scorer
  overrides, and admits only deals in `STAGE_B_DEALS` = 922000-929999 and 972000-972029
  (`shop26_stage_b.py:61-64`). The Round 27 route refuses s26 arms (`rust_shop_panel.py:910-911`).
- The plan's "arm (reorder)" for C1 evaluation is `AO2`: `stageB/records/o2.json` has `"reorder": "AO2"`. Playing it
  on 971000-971999, 973000-973999 or the panel needs a code change to that fence, or a new arm.

## 6. What the policy sees and can do about copiers

- Joker identity: `encode_joker` puts `center_key_id / NUM_CENTER_KEYS` in column 0 and `position / 20` in column 9
  (`scripts/rust_shop_view.py:135-161`). Order is in the observation through the position column and the row order.
  `obs["joker"]` has 5 rows (model observation space), so a sixth joker (Negative) has no row.
- The shop head (shop13c has `offers=True`) embeds each row's center key and adds the sum of the held jokers' key
  embeddings and the offered items to the context (`scripts/shop_head.py:1-35`). At full slots jackdaw drops the
  offered joker's BuyCard row, so the offer shows only in `shop_item` and the offer context (`shop_head.py:28-30`).
- Copy targets: no feature encodes a copier's target. `grep` finds no copy-target field in the observation modules.
  During a blind the scored menus come from `rust_score.Scorer` on the live board (`honest_view.py:25-30`). By
  construction they include a copier's effect in that board's order. Not checked here.
- SellJoker is action type 9 (`shop_view.py:41`). The engine mask allows it in BlindSelect, SelectingHand, RoundEval,
  Shop and PackOpening for any non-Eternal joker (`jackdaw-env/src/mask.rs:151-251`, at
  `~/personal_projects/jackdaw-wt/score-api-023`, HEAD cb107f4, the pinned crate revision). The RunWrapper masks only
  idle types 15-20 (`balatro_wrappers.py:78, 264-275`); the native table's twin masks the same idle types
  (`native/crates/balatro_native/src/table.rs:35, 68-69`). That SellJoker rows reach the agent mask in blind phases is
  read from the engine mask and these filters, not checked on a live state. Outside the shop phases, SellJoker logits come from the base
  policy, not the shop head (`shop_head.py:3-5`).
- Kk's sale mask: `copier_trade_rule.kk_mask(mask, table, joker_sids, bought)` is a pure function. It drops the
  bought copier's SellJoker rows and lifts the mask if nothing would be legal (`:384-397`). `Tracker.restrict` applies
  it only after K's trade sets `bought` (`:419-458`), and the evaluation loop calls it before the policy acts
  (`rust_scripted_shop.py:1540-1541`). In training no K trade exists, so the hook as written never fires. A training
  version would need per-env state for the copier to protect and a mask layer like `SearchLayer`. No existing rule
  stops the agent selling a joker in training.

## 7. Cost of AO2 inside training

- `shop26/smoke_report.md` has **no per-estimator-call time**: the smoke had no copier firing. It gives worker-seconds
  per game on idle Linux at W=8: AO26 10.5, AO2 10.5, KkAO 20.8, KfAO 18.8.
- Production AO2 decisions (`out/ao2_initial/ckpt`, all 60 shards; Linux, 8 workers on 8 cores, greedy fixed shop13c
  finals, 19-20 Nov). The `seconds` field times `decide_v2` alone, without the snapshot or the swaps
  (`joker_order_rule.py:574-717`).
  - 1,629 union games, 3,203 AO2 decisions. Median 0.706 s, mean 0.573 s, p90 0.791 s, p99 0.940 s, max 1.641 s.
  - Statuses: baseline_best 1,583, changed 660, single_candidate 445, margin_refused 331, protect_live 184.
  - These 3,203 decisions are all the AO2 firings on the 15,000 scanned games, because outside the union an AO2 game
    has no copier board. Per lineage: 509, 918 and 1,776 over 5,000 games each (0.10, 0.18, 0.36 per game).
  - Whole union games averaged 14.6 s (median 11.8 s). AO2 decisions took 1,834 s of about 23,800 s.
  - Campaign rows: the AO2 step's runner took 3,096 s for 1,629 games at W=8 (row 2026-11-19T23:33:44Z). The scan took
    6 h 49 min for 15,000 games at W=8 (row 2026-11-19T22:40:37Z).
- Rule R's estimator: median 0.24 s per attempted exit, p90 0.40 s (plan section 10).
- AO v1 timing and a training estimate: `shop26/facts/facts.md` F2 (one Linux core): `target()` 0.72 ms on 5 jokers;
  native `snapshot_of(i)` 0.92 ms; one `step_one` 0.11 ms; about 10 AO firings per game; estimate 10-20% slower
  training.
- Lane speed: 786-821 steps/s per lane on the Mac, three lanes at once (`handoff.md:546`). The scan shard read gives
  114 agent steps per game (100 AO26 games of s1).
- Estimate, not measured (Linux decision times, Mac lane speed): a training game costs about 114 / 800 = 0.14 s of
  lane time. At the frozen finals' copier rates, AO2 decisions add 0.06-0.21 s per game on average (0.10-0.36
  decisions x 0.57 s). That is roughly 40-150% more lane time, on top of AO v1's 10-20%. The cost scales with how
  often copier boards occur in training, which the teacher is meant to raise. A layer that calls `decide_v2` serially
  inside `step_wait` holds all five envs while one call runs (plan section 5 puts the call before the vector's batch
  step).

## Implications for the Stage C plan (facts only)

1. Nothing of the Stage C build exists on any branch: no native scripted step, no layer, no `--ao-train`, no shop
   teacher or loader, no probe tool, no shop26 lanes. AO2's decision (`decide_v2`), its state-seeded estimator,
   `Rebuilt` and `sale_reaches_buy` exist and can be imported.
2. The native vector has no way to take a step without the -0.02 cost, the agent-step count and the 600 cap. A
   zero-cost reorder in training needs a `native/` change. `native/` is unchanged since 97fa9d015.
3. `lh_teacher` cannot be reused as is. It reads its own npz format, has no off switch after update 195, and does not
   guarantee Blueprint rows in a batch. Its v1 loss on a non-Discard label is already the masked CE of the label row.
   It needs `n >= batch`; per-lineage label counts are 452 / 474 / 410.
4. The 1,336 labels load straight from the side files with full observations, masks and tables. The bank sha256 and
   every `obs_sha` recompute from those files. No replay is needed for the teacher.
5. No checkpoint is written at parent + 499,200. The +500k milestone holds the post-update-195 weights.
6. Seeds already used from the shop13c finals are listed in section 2 (Linux records only). First-reset numeric deals
   are `str(seed + i)` for i = 0-4.
7. Every s26 arm, AO2 included, is fenced to Stage B deals and the `--expect` path. C1 evaluation on 971000-971999,
   973000-973999 or the panel needs code. An LH2RR78 + AO2 arm also needs code, and RR inside it would score in AO v1's
   order.
8. The Stage B expected identity fails at HEAD and on round29 by bytes (three pinned files), not by behaviour on the
   shop26 paths (not verified by a run; the shared runner path changed in ways that read as equivalent for shop26's
   deals). No checkout sits at 97fa9d015. The round29 merge changes the same three files again.
9. The policy sees joker identity and order but no copy target. By the engine mask it can sell a joker in every
   non-GameOver phase.
   Kk's mask has no training form today.
10. At the frozen finals' copier rates, AO2 decisions alone may add about 40-150% to a lane's time (estimate from
    Linux decision times and Mac lane speed). A smoke must measure it.
11. On Linux the shop13c finals are in `jobs/round28/run/runs/...` (a job copy whose clean-up the owner did not
    approve) and in `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/...`, both with sha256 equal to the pins.
