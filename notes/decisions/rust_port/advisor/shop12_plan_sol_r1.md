DISAGREE

Independent GPT-6.1-Sol plan/code review at `289d89bd387683a575a385b31c008fc8d878d64e`, 14 Nov 2026 (SGT).
The experimental comparison is sound; the blocking objection is the teacher hook's checkpoint/recovery semantics,
not the choice of experiment. Two additional deterministic failures prevent the present implementation from running.
Only this review file was written. No Python, pytest, cargo, build, experiment or commit was run. The pre-existing
untracked `notes/decisions/rust_port/shop10/build/regression_run.sh` was left alone.

Dependency evidence below is from the installed SB3 and sb3-contrib **2.9.0** sources (the versions pinned in
`requirements.txt:12-13`). `SITE` means
`/home/lostcase/.cache/jdvenvs/py-rust023-scoreapi/lib/python3.13/site-packages`.
These are source-reading conclusions, not executed reproductions.

1. **BLOCKING — do not serialize the instance's teacher `train` closure. It breaks recovery's recipe.**
   `scripts/lh_teacher.py:316` captures the current bound `model.train`; the nested function also closes over `model`,
   training/held-out arrays and the log path (`:319-357`), and `:359` installs it as an instance attribute. Neither save
   site excludes it (`scripts/train_ppo_baseline.py:255,644`). SB3 copies the instance dictionary and filters only its
   usual exclusions (`SITE/stable_baselines3/common/base_class.py:303-321,832-854`), which do not include `train`;
   `SITE/stable_baselines3/common/save_util.py:89-100` cloudpickles that function. The closure therefore reaches the
   whole model, including objects deliberately excluded from a normal SB3 save, such as the live native environment
   (`scripts/native_vec_env.py:127-134`). This can fail at the first save; it is not merely a larger checkpoint.

   Even if serialization succeeds, SB3 restores the function through `model.__dict__.update(data)` on a *new* model
   (`SITE/stable_baselines3/common/base_class.py:730-744`). Its captured model/bound method are not rebound to that new
   instance. Recovery then calls `attach` again (`scripts/train_ppo_baseline.py:627-630`), captures the restored teacher
   wrapper as `orig`, and calls it at `scripts/lh_teacher.py:320`. Thus the recovered model's PPO update is replaced by
   training through the old captured model/buffer, with nested teacher work; it does not implement one PPO update plus
   one imitation step on the recovered policy. The same problem would affect a later continuation from a teacher final.
   This makes a recovered primary arm uninterpretable, so it meets the owner's numerical-correctness blocking bar.

   **Required correction:** keep the hook out of every checkpoint/final's serialized attributes and recreate it once
   on the newly loaded model, with `orig` bound to that model's actual PPO method. Include one save/load/reattach/update
   check in the existing smoke: the loaded policy must receive PPO and exactly one teacher step, and the saved `data`
   must not contain the closure. No additional campaign or broad regression suite is needed.

2. **Should-fix, P1 — completed recordings cannot be loaded or summarized.**
   `scripts/lh_teacher.py:143` always writes `complete.json` containing only `games` and `first`, and the lane requires
   that file (`scripts/shop12_mac_lanes.sh:99,102-103`). However, `load_labels` scans every JSON and excludes only
   `recording.json` (`scripts/lh_teacher.py:219-223`), then reads `g["deal"]`: the completion marker raises `KeyError`.
   `load_meta` makes the same mistake (`:146-151`), so `summary` fails at `g["decisions"]` (`:159`). This affects training,
   agreement and the real recording summary. Restrict readers to game files (and validate their metadata), retaining
   the completion marker. The current synthetic save/load and summary tests never create that marker
   (`tests/test_shop12.py:48-58,71-75`); add it to those existing fixtures. This fails closed before a result, so it is
   not a separate numerical blocker.

3. **Should-fix, P1 — the post-PPO KL probe assumes the rollout buffer is still unflattened.**
   `scripts/lh_teacher.py:320` runs PPO before constructing the probe. PPO iterates `rollout_buffer.get`
   (`SITE/sb3_contrib/ppo_mask/ppo_mask.py:329-343`); for dict observations this flattens the step/env axes *in place*
   (`SITE/sb3_contrib/common/maskable/buffers.py:194-206`). Consequently observations are already
   `(buffer_size*n_envs, *observation_shape)`. `scripts/lh_teacher.py:327` uses `v.shape[2:]` and removes the first
   observation dimension a second time. For example `(2560,235)` global inputs cannot reshape to `(2560,)`.
   The first teacher update therefore crashes before the imitation step. Index the already flattened observations
   after PPO, or obtain a correctly shaped probe before PPO and preserve it. Exercise this with the existing actual
   training smoke; the present tests cover the standalone NLL but never call `attach` (`tests/test_shop12.py:127-143`).
   Like finding 2, this is a run-enabling fix, not evidence of a silently wrong measured number.

4. **Should-fix, P2 — bind recording restarts and teacher recovery to the same source/data identity.**
   A recorder restart rewrites `recording.json` without comparing the previous identity (`scripts/lh_teacher.py:132-133`)
   and skips every existing game JSON (`:98-100`). That identity names an agent but does not pin its model bytes,
   observation digest, engine or LH configuration. The loader also consumes every game file in the directory, rather
   than enforcing the declared range (`:219-237`). The final label digest does bind the bytes consumed (`:245-253`),
   which is good, but does not establish that skipped files came from the prescribed teacher; recovery appends a new
   teacher digest/config without requiring equality with the original (`scripts/train_ppo_baseline.py:629-632`).
   Pin the recording's source identity once, refuse incompatible restarts, validate the declared deals/panel exclusion
   on load, and require unchanged label digest/coefficient/steps/batch on recovery. Fresh dedicated production
   directories and unchanged pinned models, as planned, avoid this risk; I found no evidence of contamination now.
   In particular the pilot's obsolete files are explicitly excluded from training by
   `notes/decisions/rust_port/shop12/build/pilot_note.md:13`.

5. **Should-fix, P2 — finish the pre-production calibration record and narrow two interpretation claims.**
   Freeze the actual smoke KL median and chosen coefficient before production, as required by
   `notes/decisions/rust_port/shop12_plan.md:51-56`. The smoke currently supplies a coefficient and runs the lanes
   (`notes/decisions/rust_port/shop12/build/smoke.sh:29-35`), but does not compute or record that calibration decision;
   the logged `kl_rollout` values provide the inputs (`scripts/lh_teacher.py:345-350`). A recorded manual decision is
   sufficient. Reconcile the plan's 12 smoke games (`shop12_plan.md:89`) with the script's 40 (`smoke.sh:23`) before
   freezing, without changing the production rule after seeing results.

   Also call the recorded LH2AO comparison a **reference**, not a teacher "ceiling"
   (`shop12_plan.md:73-74`): it is a finite-search heuristic, not a bound. The NLL deliberately teaches discard *kind*,
   not LH's discarded cards (`scripts/lh_teacher.py:261-272`); successful agreement and even HELPS cannot establish
   that the student learned LH's exact discard search. Describe the primary CI as deal uncertainty conditional on the
   three trained copies, and report wins separately from a blinds-beaten gain, as the previous review requires
   (`notes/decisions/rust_port/advisor/shop11_eval_sol_r1.md:87-97`).

6. **Checked and acceptable — control, labels, honesty and decision rule.**
   The specified label ranges and held-out deals are separate from panel 100000-100299
   (`shop12_plan.md:21-33`; `scripts/lh_teacher.py:126-129,205-242`). The sink copies the observation, mask and slot types
   from the same decision used by network prediction, before its action is executed
   (`scripts/rust_scripted_shop.py:1113-1129`; `scripts/lh_teacher.py:39-54`). Forced/searched filtering and cross-kind
   ties match the plan (`scripts/lh_teacher.py:57-72`; `scripts/lookahead_hand_rule.py:359,381-389`). The loss uses the
   policy's masked distribution with menu/slot/shop dispatch, not raw action-head logits
   (`scripts/lh_teacher.py:335-341`; `scripts/scored_menu.py:66-86`; `scripts/slot_head.py:101-107`;
   `scripts/shop_head.py:144-157`). Reward is not changed. The control omits teacher flags, and both lane commands use
   the same finals and training recipe (`scripts/shop12_mac_lanes.sh:89,97-100,226,272-288`;
   `scripts/train_ppo_baseline.py:627-633`). Registry and trained-observation entries match the intended six finals
   (`scripts/reevaluate.py:162-180`).

   LH v2 still steps aside under F/J/Stone suppression, scrubs private card metadata, sorts the deck publicly and uses
   the constant LH seed plus call counter, never the game seed (`scripts/lookahead_hand_rule.py:238-278,352-390`).
   Independent scoring replaces the preview RNG/run seed and refuses the live-clone API route
   (`scripts/rust_score.py:566-569,599-605`); the driver checks live-state/generator isolation and mask legality around
   the call (`scripts/rust_scripted_shop.py:1118-1125`). I found no new honesty defect in recording this controller.

   The controlled continuation, AO primary, per-copy +0.05 manipulation gate and full-panel paired comparison follow
   the recorded decisions (`notes/decisions/owner_questions.md:571-578`; `shop12_plan.md:62-79`). A failed manipulation
   gate reports the numbers without a verdict; it does not license filtering copies or tuning against the panel.
   `shop12_check.py` is explicitly still to build (`shop12_plan.md:86-87`), so this review does not certify its future
   arithmetic/validity implementation. Once finding 1 is corrected, I have no design objection requiring more labels,
   more training copies, a new owner round or a larger test program.
