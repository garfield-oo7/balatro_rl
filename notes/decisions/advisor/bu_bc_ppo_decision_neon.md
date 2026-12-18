# Independent Review: `bu_bc_ppo` — Next Steps After Teacher v5 Measured 2.8% (19 Dec 2026)

Reviewer: **Gemini 4 Neon** (fresh, independent, read-only review on worktree `bu-bc-ppo-b6bd0b73050c69e1`, branch `bu-bc-ppo` at `22a5bd77`, base `main` `21e50f2d`).

All claims below were checked directly against the committed code, raw summaries, and live single-core diagnostics on scratch deals `1451000–1451049` (no evaluation block touched, no trained network played).

---

## Summary of Verdicts

| Item | Verdict | One-line reason |
|---|---|---|
| **1A: Pause teacher; run pure-PPO No-AO control (3 × 30M on `21e50f2d`)** | **sound with fix** | Fastest, cleanest, highest-value next step (~35–45 min compute), but the existing `noao_baseline/` launch scripts still pin pre-turbo commits and skip eval in `night1` mode — fix those pins before launching. |
| **1B: One more day on teacher, bar ~13%** | **unsound** | Only 7.5% (45/600) of teacher v5 runs even reach the Ante 8 Boss; a 13% rule teacher would still produce a weaker lossy clone (below Gate 2's 10%) and risks a rule-engineering sinkhole before we even know what pure PPO scores without AO. |
| **1C: Drop both gates to behaviour checks; run 6-copy head-to-head** | **unsound** | Teacher v5 has active board-destroying bugs (sells *all* jokers on Verdant Leaf, never spends down at Ante 8), and the `--init-from` PPO path has two hard blockers (a disk-filling checkpoint-pruning bug and uncalibrated return normalization). |
| **2: Rerun A2-vs-teacher split check with fixed win flag** | **unsound** | Plays a retired jackdaw 0.2.3 AO1 model out-of-distribution on 1.3.0 for 200 noisy games; changes no decision once 1A gives the real 3,000-game No-AO baseline in ~35 min. |

---

## 1. Option-by-Option Refutation & Review

### Option A (Builder's Recommendation): Pause the teacher; run only the pure-PPO control first (3 seeds × 30M on `21e50f2d`, ~30 min, No-AO recipe)

- **Verdict:** **`sound with fix`**
- **Strongest argument against it:**
  1. **The ready-made `noao_baseline/` launch scripts will refuse to run on `21e50f2d` as-is.** `notes/decisions/v3/noao_baseline/env.sh:23-24` still pins the pre-turbo engine and observation digest (`PIN_JACKDAW=8a26e59a...`, `PIN_DIGEST=ba50e1b7...`), whereas `21e50f2d` runs `JACKDAW_SHA=02635fb9...` (`rust-sim-turbo`) and `public_view.digest()=64cabfd4...` (`rollout-turbo`, matching `tests/test_noao_smoke_check.py:22-23`). Running `notes/decisions/v3/noao_baseline/prelaunch_check.sh:38-45` or `smoke_check.py:70` without repinning will fail immediately. *(Checked live: `golden_v123.py` still produces `6a502b05...`, so `PIN_GOLDEN` at `env.sh:25` is already valid.)*
  2. **The `night1` supervisor stops before evaluating.** `notes/decisions/v3/noao_baseline/supervisor_v3noao.sh:138-140` was written for the old 2-night schedule (688 steps/s) and explicitly exits after training finishes without running `V3_DEV` evaluation. On `21e50f2d` (~35–45 min for 3 copies × 30M), leaving `night1` unchanged wastes the rest of the night waiting for a second approval just to run a ~1-minute evaluation.
  3. **Minor recipe / concurrency alignment to declare up front:** `env.sh:44-45` uses A2's owner-approved schedules (`lr: 3e-4 -> 3e-5`, `ent: 0.03 -> 0.005`, `decisions.md:69`), whereas `bu_swarm_brief.md:67` wrote `lr_final=1e-5, ent=0.02->0.002`. Also, `env.sh:47` sets `--native-threads 3 --torch-threads 2` (4 cores/copy × 3 = 12 cores under `rollout-turbo` ping-pong, `rollout_turbo/report.md:86`), which fits 15 cores, though the 3-copy turbo benchmarks ran `nt=2, tt=2` (`rollout_turbo/report.md:26`, `mps_train_turbo2/report.md:123`, `3.84 GiB` RAM, `0 MiB` swap).
  4. **Running pure PPO alone will not solve A2's shop exploration blind spots by itself** (`bu_swarm_brief.md:56`), and running 3 copies now means a future Path 2 warm-start arm will run on a different night rather than side-by-side (though on identical code `21e50f2d` and paired `V3_DEV` deals, separate nights are still valid).
- **Why it survives refutation:** Every future experiment on `21e50f2d` (Path 2, Joker moves, Tarot targets, Hand moves, or `obs v3.2`) requires the No-AO baseline anyway (`noao_baseline/hypothesis.md:10-18`). We currently have **zero** measured No-AO runs on jackdaw 1.3.0 and **zero** measurement of `joker_order_check` (how many blinds purchase-order jokers actually cost). Spending ~35–45 minutes of night compute after a small pin fix answers both questions cleanly and tells us whether Path 2 is even the highest-leverage next move.
- **Cost:** ~1–2 hours of daytime script repin (`env.sh` pins, `night1` eval handling, fresh job copy + `prelaunch_check.sh`) + ~35–45 min of one night window (smoke + 3 × 30M training + `V3_DEV` eval + curves) + ~5.3 GB disk (`noao_baseline/hypothesis.md:233`).
- **Risk:** Very low. Touches zero trainer, observation, policy, or reward code; all turbo kernels are already verified bit-exact on `21e50f2d` (`rollout_turbo/report.md:93-97`, `mps_train_turbo2/report.md:140`).

---

### Option B: One more time-boxed day on the teacher with a new bar of ~13% (A2's level); BC only if it clears

- **Verdict:** **`unsound`** (as the immediate next step ahead of Option A)
- **Strongest argument against it:**
  1. **Even reaching 13% in one day is much harder than fixing the obvious bugs.** In `dev_v5c_summary.json:2-4, 51-52`, teacher v5 won 17/600 (2.8%), and **only 45 of 600 games (7.5%) even reached the Ante 8 Boss** (`blinds 23: 28`, `blinds 24: 17`), while **385 of 600 games (64.2%) died in Antes 4–7** (`ante_hist` 4–7: `95+139+90+61`). Fixing the two glaring Ante 8 bugs we found below (Verdant Leaf selling all jokers + dead Ante 8 spend-down code) cannot beat the 7.5% Ante 8 arrival ceiling on its own. Reaching 13%+ wins requires roughly tripling Ante 8 Boss arrivals (~20–25% arrival rate), which means fixing mid-game hand play (where teacher hands already lose 1.3 blinds/game even with A2's shop, `teacher_dev.md:43-44`), ×Mult targeting, scaling jokers, seals, and boss counterplay — all under purchase-order joker placement (no AO). That is a classic rule-engineering sinkhole.
  2. **A 13% teacher is still too weak to satisfy Path 2's logic or Gate 2 (10% BC-only).** *Behaviour cloning* (BC) trains the neural network by supervised imitation to copy the teacher's moves from `obs v3` alone. Because the teacher's shop decisions rely on `Scorer.gain()` over the last 4 held hands (`scripts/bu_teacher.py:323-360`) — history that **`obs v3` does not contain** (`teacher_dev.md:69-70`) — the clone is a *lossy* copy of the teacher. Over a ~124-step game that must win 24 blinds in a row, small per-step imitation errors compound sharply: a lossy clone of a ~13% teacher will typically land well below 10% (which is why `bu_swarm_brief.md:74, 78` originally required a ≥30% teacher to expect a ≥10% clone).
  3. **Wrong order of operations:** Even if Option B cleared 13%, we still couldn't launch Path 2 without fixing two real `--init-from` trainer blockers (Blockers 1 and 2 below) and building the BC trainer — and we would *still* not know what pure PPO achieves on `21e50f2d` without AO.
- **Cost:** 1 full day of teacher iteration (0 GPU compute if it misses 13%), plus ~1–1.5 more days to build BC and fix the `--init-from` blockers if it passes, plus 1 night of 6-copy compute.
- **Risk:** High risk of a sunk-cost day that tops out at 6–10% with nothing to show for it and still no No-AO baseline measured — repeating the scripted-rule trap the v3 reset explicitly moved away from (`AGENTS.md`, `decisions.md:12`).

---

### Option C: Replace both gates with behaviour checks; let the 6-copy head-to-head decide whether a weak teacher's warm start helps (~half a day to build BC)

- **Verdict:** **`unsound`**
- **Strongest argument against it:**
  1. **The current v5 teacher actively demonstrates fatal bad habits that would poison the clone.** Verified live (Blockers 5 and 6 below): on Verdant Leaf (`bu_teacher.py:443-446`), teacher v5 sells **every joker on its board** on turn 1 until 0 remain; and in the final Ante 8 shop (`bu_teacher.py:515-516`), `_floor()` never drops to `$0` because `blind_on_deck` is `"Big"`, not `"Boss"`, teaching the clone to die rich at the Ante 8 Boss. In addition, `sell_for_upgrade` (`bu_teacher.py:575-588`) can sell a joker without buying the upgrade, and `role_bonus` (`bu_teacher.py:370-374`) assigns `0.0` bonus to all static ×Mult jokers (`role == "x"`). Passing a "behaviour check" on Arcana/skip counts while cloning these bugs injects bad priors into every phase.
  2. **Imitating a 2.8% teacher risks *negative transfer* and *critic shock*.** In plain language: warm-starting RL from a weak teacher does not cleanly graft "good shop habits" onto an otherwise blank brain. Supervised BC sharpens the policy's preferences across *all* phases (including hand play, where the teacher is weaker than a trained network, `teacher_dev.md:43-44`) and fits noisy labels where `obs v3` lacks the teacher's 4-hand `Scorer` state (`teacher_dev.md:69-70`). Worse, because `--init-from` in `train_ppo_baseline.py:930-937, 992-994, 1077-1078` creates a **brand-new `FastVecNormalize`** (reward scaler) instead of restoring the BC critic's scale, PPO's first updates hit a *critic shock* — huge value-prediction errors that create violent policy gradients and often wipe out the BC actor's shop habits on update 1.
  3. **Will crash the night on disk space unless the trainer is patched first.** As detailed in Blocker 1 below, `--policy v3 --init-from <bc.zip> --keep-ckpt 2` disables checkpoint pruning (`train_ppo_baseline.py:1088-1089, 1144, 1167-1168`), writing ~16.5 GB per copy (~49.5 GB for 3 copies) and tripping the 10 GB guard (`env.sh:18`) mid-run.
  4. **The "half a day" estimate is too optimistic.** Fixing the teacher bugs + fixing both `--init-from` trainer blockers + generating ~10k `BC_DEMO_*` games (~4,960 CPU-seconds at v5's `297.6 s / 600 games`, `dev_v5c_summary.json:95`) + building/testing the BC+critic trainer + null Metal/AMX `--init-from` smoke + Astra/Neon review is realistically 1.5–2 days, all to gamble on a 2.8% teacher after moving both pre-registered gates (`bu_swarm_brief.md:74, 78`).
- **Cost:** ~1.5–2 days of engineering + ~45–60 min of 6-copy night compute.
- **Risk:** High. Very likely to produce either a night-ending disk-guard crash (if Blocker 1 is missed) or a noisy/negative head-to-head where a weak, critic-shocked warm start loses to pure PPO and teaches us nothing about whether a *strong* warm start would have helped.

---

### Decision 2: Rerun the A2-vs-teacher split check with the correct win count (1 core, ~10 min, plays A2's network)

- **Verdict:** **`unsound`** (skip it)
- **Strongest argument against it:**
  1. **A2 on jackdaw 1.3.0 without AO is an out-of-distribution, off-engine proxy whose win rate cannot be trusted.** `split_diag.py:10` loads `v3_0_short_s1/final.zip` (A2 copy 1), which trained on jackdaw **0.2.3** (`v2_digest 72f24886`) with **AO1** scripted joker reordering. `scripts/v3_eval.py:368-373, 412-414` refuses to score A2 on this checkout for exactly that reason (`noao_baseline/hypothesis.md:94-108`). Stripping AO1 off a network that relied on AO1 at every shop exit — and splicing it with teacher v5's phases (e.g. A2 skips 3.77 blinds/game vs teacher's 0, `split_net.txt:1`, `dev_v5c_summary.json:6`) — puts both policies into states they never saw during training.
  2. **200 deals on 1 training seed is too noisy to separate close numbers.** At ~10–15% win rate, 200 deals has a ~±4–5 percentage-point 95% confidence interval, plus huge copy-to-copy variance (`noao_baseline/hypothesis.md:121-123`).
  3. **Zero decision value.** No choice between A, B, or C changes based on A2-without-AO's win rate on 200 scratch deals: we already have teacher v5's true 600-deal win rate (2.8%, `dev_v5c_summary.json:4`), we already found the teacher's concrete code bugs, and Option A will produce the real **3,000-game, 3-seed, on-engine No-AO baseline** with `joker_order_check` in ~35 minutes.
  4. **Minor bug in `split_diag.py` itself:** besides reading the wrong win flag (`split_diag.py:35`), `split_diag.py:29-30` logs shop entry on `ph=="shop" and prev!="shop"`, which double-counts every re-entry from `pack_opening` back to `shop`.
- **Cost:** ~10 min on 1 core + an extra owner approval for playing a trained network.
- **Risk:** Low compute cost, moderate distraction/misinterpretation risk (tempting conclusions from an invalid cross-engine 200-deal number).

---

## 2. Blockers Found in the Work So Far

Checked across four required categories: (a) wasting a night of compute, (b) leaking hidden deck/evaluation state, (c) putting a script into play, and (d) untrustworthy win-rate comparisons. *(No script-in-play violation was found: `tests/test_bu_teacher.py:73-77` confirms training and evaluation never import `bu_teacher`.)*

### Blocker 1 — `--policy v3 --init-from --keep-ckpt` disables checkpoint pruning (disk-guard crash mid-night)
- **Category:** Wastes a night of compute (blocks Path 2 / Options B & C).
- **Where:** `scripts/train_ppo_baseline.py:1088-1089`, `1144`, `1154-1169`, `334-347`, and `scripts/v3_train.py:257-264`.
- **Concrete failure scenario:**
  1. Launching a BC warm start with `--policy v3 --init-from <bc.zip> --keep-ckpt 2` executes `manifest["milestone_anchor"] = model.num_timesteps` (`train_ppo_baseline.py:1088-1089`), setting `anchor` to a non-`None` integer (e.g. `0`) at `line 1144`.
  2. Because `is_v3(args)` is `True` (`line 1154`), saving is handled by `v3t.boundary_callback` -> `save_bundle` (`v3_train.py:257-264`), which writes `ppo_<T>_steps.zip` and `ppo_<T>_steps.resume.pkl`, and **never** writes a `.json` sidecar.
  3. At `line 1167-1168`, `ckpt_prune_callback` is still passed `sidecar=anchor is not None` (`True`). Inside `ckpt_complete()` (`lines 343-347`), `json.loads(zip_path.with_suffix(".json").read_text())` raises `FileNotFoundError` and returns `False` for every checkpoint (verified live with `train_ppo_baseline.ckpt_complete`).
  4. Result: **zero checkpoints are ever pruned**. Over 30M steps (`610` saves per copy at `49,152`-step intervals × `~27 MB` = `~16.5 GB/copy`, `~49.5 GB` across 3 copies), the job folder hits `DISK_KB_MAX=10485760` (10 GB, `noao_baseline/env.sh:18`) around 6M steps per copy and the guard kills the entire run mid-night.
- **Fix needed before any v3 `--init-from` run:** Pass `sidecar=(anchor is not None and not is_v3(args))` at `train_ppo_baseline.py:1168` (plus a unit test).

### Blocker 2 — `--init-from` resets `FastVecNormalize` and copies BC Adam moments into PPO (critic shock)
- **Category:** Wastes a night of compute / makes Path 2 warm-start results untrustworthy (blocks Path 2 / Options B & C).
- **Where:** `scripts/train_ppo_baseline.py:930-937`, `992-994`, `1049`, `1077-1078`; `scripts/v3_metal_train.py:519-550`.
- **Concrete failure scenario:**
  1. Under `--init-from --norm-reward`, `bundle` stays `None` (`train_ppo_baseline.py:930`), so `v3t.restore()` (`line 1078`) never runs and `FastVecNormalize` (`lines 992-994`) starts fresh (`ret_rms.var = 1.0`, `count = 1e-4`).
  2. Any BC-pretrained critic whose output scale was fit to raw `v3` returns (or to the teacher's `ret_rms`) immediately clashes with the rapidly shifting early-episode reward variance on rollout 1, generating huge TD errors / advantage spikes that overwrite the BC actor weights before PPO stabilizes.
  3. Meanwhile, `load_for_resume` (`train_ppo_baseline.py:768, 1049`) + `V3MetalTrainer.sync_from_cpu` (`v3_metal_train.py:521-550`) loads the BC zip's Adam `step`, `exp_avg`, and `exp_avg_sq` straight into the Metal PPO trainer. If the BC trainer saved non-empty Adam moments from cross-entropy + MSE (or saved `num_timesteps > 0`, which shifts `remaining` at `line 1073` and `sched.lr_at(t)` at `line 1082`), PPO starts with mismatched momentum/variance and/or a shifted schedule.
- **Fix needed before any Path 2 run:** Support restoring `vecnorm` (`ret_rms`) explicitly on `--init-from` (or a value-warmup phase with actor frozen/low LR), reset optimizer state + `num_timesteps = 0` in the saved BC zip, and run a null `--init-from` smoke proving Metal + AMX stay active and `deals.jsonl` starts cleanly at `TRAIN<K>x<i>_0`.

### Blocker 3 — Stale `noao_baseline/` pins and `night1` no-eval exit on `21e50f2d`
- **Category:** Blocks launching Option A cleanly on `21e50f2d`.
- **Where:** `notes/decisions/v3/noao_baseline/env.sh:23-24`, `prelaunch_check.sh:38-45`, `smoke_check.py:70`, `supervisor_v3noao.sh:138-140`.
- **Concrete failure scenario:** Running `prelaunch_check.sh` or `smoke.sh` against `21e50f2d` fails immediately because `env.sh:23-24` still pins pre-turbo `PIN_JACKDAW=8a26e59a...` and `PIN_DIGEST=ba50e1b7...` instead of `21e50f2d`'s `02635fb9...` and `64cabfd4...` (`tests/test_noao_smoke_check.py:22-23`). Once repinned, `supervisor_v3noao.sh:139` (`night1`) will still exit without evaluating after all 3 copies finish in ~35 min unless the night's approved launch mode includes evaluation.
- **Fix needed before Option A launch:** Repin `PIN_JACKDAW` and `PIN_DIGEST` in `env.sh` (`PIN_GOLDEN` `6a502b05...` still matches), verify `prelaunch_check.sh` passes in the job copy, and include evaluation in the single-night approval (and verify `nt=2` vs `nt=3` core budget).

### Blocker 4 — `public_state()` leaks face-down joker identities during Amber Acorn
- **Category:** Hidden-state leak in the teacher's declared public boundary (blocks trusting future teacher edits or label exports under Options B & C).
- **Where:** `scripts/bu_teacher.py:12-14`, `111-118`, `121-128`, `154`, `163`, and `tests/test_bu_teacher.py:52-70`.
- **Concrete failure scenario:** On Amber Acorn (`bl_final_acorn`), jokers are flipped face-down (`facing == "back"`) and shuffled. `_card()` (`bu_teacher.py:112-113`) properly masks face-down playing cards, **but `_item()` (`lines 121-128`) never checks `facing == "back"`**. Verified live: injecting a face-down joker produced `p.jokers_face_down=True` alongside the unmasked `Item(key='j_clever', cost=4, sell=2, edition='', ability=(0, 1, 80, 0, 0))`. Today `Teacher.hand()` only indexes `p.jokers` on `bl_final_leaf` (`line 443`) and `Scorer.observe()` skips face-down jokers (`line 326`), so v5 actions did not actively exploit it — **but** `public_state()` violates its own contract (`lines 12-14`), `Teacher.act()` also holds raw `self.snap` (`lines 403, 509, 526, 540-546, 653-657`), and `test_bu_teacher.py` never tests face-down jokers. Any Option B rule that reads `p.jokers` in hand play would silently leak hidden Amber Acorn joker identities into BC labels.
- **Fix needed if teacher work resumes:** Mask `facing == "back"` inside `_item()` (return an anonymous placeholder `Item`), add a face-down joker test to `test_bu_teacher.py`, and guard `1400000–1401999` in `bu_teacher_run.py:147-149`.

### Blocker 5 — Teacher v5 sells EVERY joker on turn 1 of Verdant Leaf
- **Category:** Corrupts teacher win rate and BC demonstrations (blocks Options B & C).
- **Where:** `scripts/bu_teacher.py:149-150`, `443-446`.
- **Concrete failure scenario:** At `bu_teacher.py:443-446`, `verdant_sell` triggers whenever `p.blind_key == "bl_final_leaf"`, `p.jokers` is non-empty, `p.chips_scored == 0`, and `p.hands_left == 4 + grabber + nacho_tong`. `Public` never records `snap["blind"]["disabled"]` (`lines 149-150`) and `Teacher` has no sold flag. Selling one joker disables Verdant Leaf (`disabled=True`), **but** `blind_key`, `chips_scored`, and `hands_left` stay unchanged — so the condition keeps firing until `len(p.jokers) == 0`. Verified live on a 3-joker board: steps 0, 1, and 2 all returned `verdant_sell`, emptying the entire board before playing a single card. That throws away ~1/5 of all Ante 8 Boss fights and would teach a BC clone to sell its entire joker board on Ante 8 Boss.

### Blocker 6 — Teacher v5's Ante 8 final-shop spend-down is dead code
- **Category:** Corrupts teacher win rate and BC demonstrations (blocks Options B & C).
- **Where:** `scripts/bu_teacher.py:513-517`.
- **Concrete failure scenario:** `_floor()` returns `$0` only when `p.ante >= 8 and p.blind_on_deck == "Boss"`. Verified live on scratch deal `1451026`: in jackdaw 1.3.0, during Ante 8 shops `blind_on_deck` is `"Small"` after Ante 7 Boss and Ante 8 Small Blind, and **`"Big"`** during the final shop right before the Ante 8 Boss — it is **never `"Boss"` inside the shop phase**. Consequently, teacher v5 enforces its full `$25`/`$50` interest floor right into the final boss of the run. In our 50-deal scratch run (`1451000–1451049`), all 5 Ante 8 Boss losses died holding `$16–$21` (including `deal=1451015`, which missed Cerulean Bell by 2,654 / 100,000 chips with `$20` unspent). *(Secondary shop bugs in `bu_teacher.py`: orphan `sell_for_upgrade` at `lines 575-588` where the sell threshold is looser than the follow-up buy threshold, and `role_bonus` at `lines 370-374` giving `0.0` bonus to all static `×Mult` jokers.)*

---

## 3. Recommendation

Go with **Option A (with the pin and single-night eval fix)** and **skip Decision 2**: pause teacher development, repin `notes/decisions/v3/noao_baseline/env.sh` to `21e50f2d`'s `JACKDAW_SHA` (`02635fb9...`) and `public_view.digest()` (`64cabfd4...`), verify `prelaunch_check.sh` in the job copy, and ask the owner for one single-night approval to run the 3-seed × 30M No-AO baseline plus its `V3_DEV` evaluation and learning curves (~35–45 minutes total on `21e50f2d`). Right now Path 2's teacher is at 2.8% with active Ante 8 bugs (selling all jokers on Verdant Leaf, never spending down at the final shop), its `--init-from` PPO path has a disk-filling checkpoint-pruning bug (`train_ppo_baseline.py:1168`) and an uncalibrated `FastVecNormalize` reset, and rerunning A2 on 200 out-of-distribution 1.3.0 deals answers nothing that Option A doesn't answer far better. Once Option A gives us the real 3,000-game No-AO win rate, `joker_order_check` cost, and shop failure breakdown on `21e50f2d`, we can make an informed decision on whether the next lever should be Joker moves, a repaired Path 2 (fixing the teacher and `--init-from` blockers properly), or `obs v3.2`.
