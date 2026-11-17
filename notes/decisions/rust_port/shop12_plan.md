# shop12 plan: LH v2 as a hand-play teacher on the shop10v finals (obs v2)

Status: Sol plan r1 DISAGREE (`notes/decisions/rust_port/advisor/shop12_plan_sol_r1.md`): finding 1 (blocking, the hook saved into checkpoints) and findings 2-5 fixed in the build and checked by the smoke (section 5); see section 7. Decided under the owner's standing instruction (decide on the
recommendation, keep the owner updated); the decisions are in `notes/decisions/owner_questions.md`, "Round 13 (shop12),
decided by recommendation". Fixed by the owner's Round 10 Q1 rule after shop11's HELPS: teach hand play from LH, a
teacher and never a reward term.

## 1. Facts (checked 14 Nov 2026)

| Fact | Evidence |
|---|---|
| shop11: LH v2 with AO beats AO by +0.420 +/- 0.122 blinds on the shop10v finals (HELPS); LH2 - A +0.352. LH acts at about 15-16 hand decisions per game from Ante 5 and changes the network's choice at about 60% of them | `rust_port/shop11/results/readout.txt` |
| Earlier lookahead clones did worse than PPO + shop C: teacher01 (pure behaviour cloning from scratch, -1.48 vs run07 + C), slot01 (a per-slot head, -0.87), gapw01 (a gap-weighted kind term, +0.16 +/- 0.29 over slot01). Causes they found: the clones replaced PPO and lost early (Antes 1-3); about half of the teacher's searched labels were ties; a quarter of its plays sat on slots the network's menu did not score and were almost never copied (1-3%); agreement did not predict blinds | lab notebook entries 33-35 (main `site/lab_notebook.html#teacher01`, `#slot01`) |
| What is different here: the student is the trained PPO copy, PPO keeps training, and imitation is an auxiliary loss at Ante 5+ hand decisions only. Antes 1-4 and the shop get no labels | design below |
| Pilot (36 games on fresh deals 311900-311911, 312900-312911, 313900-313911, LH2AO controller, 14 Nov ~09:40-09:46 SGT): 14.4 routed decisions per game; label kinds forced 29%, searched 29%, tie 29%, hopeless 7.5%, stepped aside 5.6%; LH changed the network's choice at 63% (one third play/discard flips, two thirds a different target of the same kind); **LH's plays have a menu score on 75% of decisions, its discards on 6%**; about 450 bytes per decision compressed | `rust_port/shop12/build/pilot_summary.json` |
| Cost: the pilot's timing is not usable (39 worker processes of a killed first launch ran beside it, campaign row). shop11 measured the same controller at 1,800 games in 3.3 h at W=12; training is about 21 min per three lanes (shop10) | shop11 handoff; `shop10/results/training/` |
| Base: `shop10v_s1-s3` finals, sha256 a568042c / 1f1ed510 / 4c58d518 (checked on the Mac 14 Nov). Training module: shop10's pinned `_native.abi3.so` a6471310 (venv `~/jru/shop10_work/module/venv`); no `native/` or observation change in this pass, so no clean-clone regression | `shop10/preregistration.md` section 2 |

## 2. Labels

- Copy K's own network plays fresh deals 31K000-31K599 (600 per copy, 1,800 games) with arm LH2AO, the shop11 primary
  controller, unchanged: LH's gates (step-aside under gates F, J and the Stone suppression), its independent RNG, the
  legal mapping and the isolation asserts are the shop11 code. The recorder (`scripts/lh_teacher.py record`) reads the
  decision through a hook (`play_seed(..., lh_sink=...)`) that stores, before anything acts: the network's
  observation (copied; keys, shapes and dtypes asserted equal to the model's observation space), the mask, the slot
  action types, the network's choice, LH's choice, LH's options and values, the step-aside reason and the context.
  The hook is off by default; a test plays one deal with and without it and requires the same trace, row and LH log.
  Deals 100000-100299 are refused by the recorder. The python route records; the trainer reads the same observation
  on the native route (obs v2 is identical across routes, shop09).
- Label kinds (`label_kind`): **forced** (LH's rule plays the best play: it clears, or no discard is left) and
  **searched** (one option has the highest value and no option of the other kind ties it) train; **tie**,
  **hopeless** (every searched value is 0) and **aside** do not. Rates are reported.
- Hold-out: deals with deal % 10 == 9 (60 per copy) never train; they give the agreement readouts.
- Expected yield: about 8.4 used labels per game, so about 5,000 per copy (4,500 training). Cost about 3.3 h at W=12.

## 3. Training

Two arms per copy K = 1, 2, 3, each `--init-from shop10v_sK/final.zip`, +1,000,000 steps, shop10's recipe exactly
(`--shop-actions --discard-menu --actions 640 --seed-in-prefix --native --native-threads 4 --obs-version v2
--resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2 --seed K`), lanes `scripts/shop12_mac_lanes.sh`
(a copy of shop10's with its gates, milestones, untrunk against the start model, stop rules and one recovery):

- **shop12t_sK (teacher):** after every PPO update, `TEACH_STEPS` imitation steps on the PPO optimizer (PPO's gradient
  clip), each on `TEACH_BATCH` training labels of copy K: loss = `TEACH_COEF` x mean of `teacher_nll`, which is
  -log pi(LH's exact slot) for a play label and -log pi(any legal discard) for a discard label (exact discard targets
  are not learnable from the network's inputs: 94% unscored in the pilot). The distribution is the policy's own
  (`get_distribution`: menu bias, slot and shop heads). Batches come from `default_rng([1212, K, num_timesteps])`,
  so a recovery replays them; no global generator is touched. The reward is unchanged.
- **shop12c_sK (control):** the same command without the teacher flags: the plain trainer, byte for byte the shop10
  code path (the flags are absent from args unless given).
- **Strength (fixed before data):** `TEACH_COEF` 1.0, `TEACH_STEPS` 1, `TEACH_BATCH` 256: about 391 updates x 256 = 100k
  label draws, about 22 passes over 4,500 labels. One calibration, at the smoke only (labels from the smoke recording,
  copy 1): if the median KL(before || after) of the imitation step on rollout states exceeds 0.005 (about PPO's own
  per-update KL, 0.0045-0.005 in shop10), `TEACH_COEF` is 0.5 for the production run; it is not changed after that.
- Logged per update (`teacher.jsonl` and TensorBoard `teacher/*`): imitation loss, batch target agreement, KL on rollout
  states; held-out agreement every 20 updates. The lane gates' `approx_kl` sees PPO only.
- AO acts at evaluation only: PPO rollouts (both arms) run without it, as in every earlier continuation, while the
  labels come from LH2AO games and the primary cell is AO.
- Deal streams: both arms play `TRAIN<K>x<i>_<counter>` from counter 0, as every continuation since shop05, so both
  replay the training deals shop10v began with; panel deals are integers and never overlap.

## 4. Evaluation and rule

Panel 100000-100299, greedy, obs v2: 2 arms x 3 copies x arms A and AO = 12 cells (`rust_shop_panel.py --agents
shop12t_sK+ov2 shop12c_sK+ov2 --arms A AO`), about 30 min.

- **Manipulation check (gate, before the verdict):** held-out target agreement of shop12t_sK minus shop12c_sK
  (`lh_teacher.py agree`), at least +0.05 in every copy. Below that in any copy: TEACHER NOT LEARNED, no verdict; the
  numbers are reported. Agreement is never a verdict (entries 33-35: it does not predict blinds).
- **P (primary):** shop12t+AO minus shop12c+AO, blinds beaten, deal-paired copies-mean, 95% CI 1.96 x sd / sqrt(300)
  (`logs/shop01c_primary.py`); per-copy differences beside it. HELPS: lower end above 0 and the loophole review clean;
  HURTS: upper end below 0; else NO MEASURED READING. **Expected half-width about 0.30** (two trained arms: shop08
  0.305, shop10 0.31), so HELPS needs roughly +0.30, against LH's own test-time +0.42; NO MEASURED READING is the likely
  outcome and is stated before data.
- **Descriptive (no rule):** arm A (shop12t - shop12c); shop12t+AO minus the recorded shop10v+AO and minus shop11's
  LH2AO (a reference: the teacher acting at test time on the same deals; LH is a finite-search heuristic, not a bound); Antes 1-4 blinds (does imitation hurt early play?); wins and the
  18+ tail; final-ante histogram; shop action shares (the imitation gradient reaches the shop head through the shared
  latent); agreement by kind (target, kind, play exact; forced vs searched); label kind and changed-label rates by ante.
- What follows: HELPS -> the next pass builds on shop12t (more labels, DAgger on the student's states, or LH from Ante
  3); NO MEASURED READING or HURTS -> the next round weighs late-game training starts (Round 10 Q1 C) against a
  larger teacher pass, with the costs measured here.

## 5. Build and run (minimum list)

1. Built: `scripts/lh_teacher.py` (record, summary, agree; `teacher_nll`, `attach`), the hook in
   `rust_scripted_shop.play_seed`, the trainer flags (`--teacher-labels/-coef/-steps/-batch`, absent by default),
   `scripts/shop12_mac_lanes.sh`, registry rows `shop12t`/`shop12c` (`reevaluate.ROWS`, `TRAINED_OBS_VERSION`,
   `MANIFEST_BOUND_RUNS`), `tests/test_shop12.py`. To build: `scripts/shop12_check.py` (pins, validity of the 12 cells,
   record, readout of section 4, after shop11_check's pattern).
2. Unit tests once on the Mac: `test_shop12.py`, `test_shop11.py`, `test_rs_shop_panel.py`, `test_shop09_lh.py`.
3. Smoke (`shop12/build/smoke.sh` then `smoke2.sh`): record 40 games of copy 1 (deals 319000-319039, outside the
   production range; 40 so the training part holds at least one batch of 256), then the teacher and the control lane
   of copy 1 at shop10's smoke profile (102,400 steps, gates every 50,000); the teacher trainer is killed after its
   first milestone and the lane recovered. `smoke_check.py`: no checkpoint or final carries the hook and each loads as
   a plain MaskablePPO; one imitation step per PPO update across the recovery; the manifest's two teacher entries
   equal; the control clean; a recovery with other settings refused before anything is written. The KL calibration of
   section 3 is computed there and recorded (campaign row) before production.
4. Production: record 1,800 games (nohup + caffeinate, own process group, status file, completion wake); then the
   six lanes (control and teacher, three at a time); the finals pinned; the panel; validity (12 cells x 300 deals
   once, no masked actions, dead ends or truncations, identities as expected); record; readout; one Sol result review;
   write-up (entry 52 on main, README row, results page, both URLs) and handoff.

## 6. Stop rules

- A lane gate fires: as shop10 (stop the copy, keep its folder, one recovery at most); a stopped copy is reported and
  counts against the result.
- A raised isolation / mask / observation-space assert in the recording: nothing trains on that copy's labels until
  it is explained.
- A result that looks like a loophole: to the owner before any claim.
- The Mac: available until the owner withdraws it; a withdrawal stops at a durable point (a finished game, a
  milestone checkpoint or a finished panel cell).

## 7. Sol plan r1 (DISAGREE) and what changed

1. Blocking, the hook in checkpoints: `attach` no longer sets `model.train`. It switches the instance to a subclass of
   its own class whose `train` runs the class's PPO update and then `teacher_step`; the teacher state lives in a
   module registry outside the model. SB3's save pickles the instance dict only, so checkpoints and finals are plain
   MaskablePPO zips; a recovery loads a plain model and attaches once (a second attach raises). Checked by the smoke
   (section 5.3).
2. `complete.json` read as a game: the loaders read only `<deal>.json` files (`game_files`) and refuse a deal outside
   the folder's declared range or on the panel. Tests cover both markers.
3. The KL probe after PPO's in-place flattening: the probe reshapes each buffer array to (n, *observation shape),
   valid flattened or not; exercised by the smoke's real training.
4. Identity: `recording.json` pins the agent, the model's sha256, its flags, the LH v2 configuration, the arm and the
   deal range; a restart with another identity is refused. A `--resume` must carry the first launch's label digest,
   coef, steps and batch (or no teacher on a plain run), checked before anything is written (`check_resume_teacher`).
5. Calibration recorded before production (campaign row); smoke size reconciled (40 games); LH2AO called a reference,
   not a ceiling. Interpretation limits, carried into the readout and write-up: the loss teaches discard *kind*, not
   LH's discarded cards, so neither agreement nor HELPS shows the student learned LH's discard search; the CI is deal
   uncertainty conditional on the three trained copies; wins are reported apart from blinds.
