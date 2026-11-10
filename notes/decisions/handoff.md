# Handoff (written 10 Nov 2026 by the shop04 build-and-launch thread mcp:7e935d86)

Supersedes the handoff of 19:00 SGT (01fb78d). **shop04 is built, reviewed and frozen; this file hands the runs and
results to the "shop04 Rust — runs and results" thread.** Times in SGT for the owner; the campaign log stays in UTC.

## The experiment
- Pre-registration (frozen): `notes/decisions/rust_port/shop04/preregistration.md`, sha256 and freeze commit in
  `notes/decisions/rust_port/shop04/preregistration.sha256` (frozen commit b1fe1a4). Plan: `notes/decisions/shop04_plan.md`
  (c660775). Owner answers: `notes/decisions/owner_questions.md` "Round 5" to the end.
- Campaign log: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (rows from 2026-11-10T11:08:39Z are this pass).
- Reviews: plan `notes/decisions/advisor/rust_port/shop04_plan_sol_r{1,2}.md`; code `..._code_sol_r{1,2}.md` (AGREE);
  freeze `..._freeze_sol_r*.md`.
- Heartbeat: none from the build thread; **the run thread arms its own** (T3 `schedule_task`, bound to its thread,
  interval about 2 h; log the id).

## What runs (launched by the build thread; details in the launch rows of the campaign log)
- Mac `~/jru/wt_launch` at b1fe1a43b8f497dbfac5beb8d61fbc1ef3f0de20 (clean). Launch: `bash notes/decisions/rust_port/shop04/build/launch_mac.sh
  b1fe1a43b8f497dbfac5beb8d61fbc1ef3f0de20` (lanes 1 2 3). `logs/shop04/launch.txt` has one line per lane: `lane K attempt <A> pid <P> out
  logs/shop04/lane_K_<A>.out`. Lane K = `shop04_mac_lanes.sh shop04c K && shop04_mac_lanes.sh shop04s K`: each
  shop04s copy follows its own lane's control; nothing waits for other lanes. Lane log `logs/shop04/<RUN>_lanes.log`,
  trainer logs `logs/shop04/<RUN>_sK.log` (`.resume.log` after a recovery), gate output `logs/shop04/checks.jsonl`,
  drift `logs/shop04/drift_*.json`.
- Run folders `runs/jackdaw_0.2.3+scoreapi.597d581/shop04{c,s}_sK/` (start `shop03_sK/final.zip`, 2,002,432 steps; target
  3,002,432; checkpoints 2,002,432 + k x 50k; gates at 2,252,432 / 2,502,432 / 2,752,432 and the final). Outcome per
  copy: `RUN_sK.gates/lane_done`, `RUN_gate_*.fired`, `RUN_sK_stopped_*`. Locks `RUN_sK.lock/pid`.
- shop04s only: `<run>/spectral_layer.jsonl` (episode_end lines, scripted steps, resume lines), `ckpt/*.layer.json`
  sidecars, manifest `spectral_layer` block.
- Measured (lane smoke): about 30 min per 1M-step copy three side by side (shop04c 567-572, shop04s 541-549 steps/s);
  about 1 h per lane plus gates. Expected all six copies done about 2-2.5 h after launch.

## Your first steps (run thread)
1. Pick up per `notes/campaign_protocol.md` step 1; write your `start` row; accept the hand-over in the log.
2. Arm the heartbeat and one completion watcher per lane attempt **before** anything else ends:
   `bash notes/decisions/rust_port/shop04/build/watch_lane.sh K <ATTEMPT>` (Bash `run_in_background`, on this Linux
   box; it ends on LANE_EXIT / GONE / SSH_FAIL). Re-arm on a recovery's new attempt line.
3. Check each manifest when its trainer starts: `engine.module_sha256` c25bdbf6…, `repo_commit` = b1fe1a43b8f497dbfac5beb8d61fbc1ef3f0de20,
   `native_dirty` false, `init_from.sha256` = the shop03_sK hash in `start_models.sha256`; shop04s also
   `spectral_layer` (p 0.25, pack_rules true, train_seed K, n_envs 5). A mismatch: TERM the lane PIDs (in the locks),
   amendment row, advisor, owner. The build thread checks the shop04c manifests and the first checkpoints at launch.
4. At each shop04s copy's 250k checkpoint: Spectral packs opened per nudged game from `spectral_layer.jsonl` (the
   pre-registration's exposure line; below 0.1 goes to the owner).

## Rules in force (pre-registration; do not change without an amendment row, and substance needs the owner)
- Stop rules S1-S3, update health (first 500k), inverse trunk gate, for both arms; a fired gate stops that seed
  (folder renamed), then diagnosis, advisor and the owner; never replace a seed quietly. Crash: `RECOVER=1 bash
  .../launch_mac.sh b1fe1a43b8f497dbfac5beb8d61fbc1ef3f0de20 K` after the amendment row; shop04s refuses a resume without its layer sidecar. A crash
  capture file in `logs/crash_capture/` (Mac, `~/jru/wt_launch`) is evidence: keep it; an upstream issue draft goes to
  the owner before anything is posted (round 5 Q4 (i)).
- One CSV writer at a time for `data/jackdaw_0.2.3/`. Panels on the official wheel `~/jru/venvs/py-rust023` on the Mac,
  each job with a new `--out` folder; never a bare `reevaluate.py` (it replays every row): always `--agents ...`.
- **Panels after training** (pre-registration "Primary verdict", "Secondary readouts"):
  - plain rows: `reevaluate.py --agents shop04c_s1 shop04c_s2 shop04c_s3 shop04s_s1 shop04s_s2 shop04s_s3` (C_off and S_off);
  - shop04c arm A check and arm AS (C_on): `rust_shop_panel.py --agents shop04c_s1 shop04c_s2 shop04c_s3 --arms A AS
    --out <new> --record` (arm A must reproduce the plain rows on all 900 games; `--record` refuses otherwise);
  - shop04s arm AS (S_on, the primary treatment): `rust_shop_panel.py --agents shop04s_s1 shop04s_s2 shop04s_s3
    --arms AS --out <new> --record`;
  - primary: `logs/shop01c_primary.py --arm shop04s --suffix +shopAS --base shop04c --data data/jackdaw_0.2.3/per_seed.csv`;
    secondary 1: `--arm shop04c --base shop03`; the four-cell contrasts as written in the pre-registration;
  - win panel: `rust_shop_panel.py --agents <copies> --arms A (shop04c) | AS (shop04s) --seeds 3000 --seed-offset 400000
    --out <new>` (never `--record`), then `scripts/export_win_panel.py <folder>`; shop03's rows are already in
    `data/jackdaw_0.2.3/win_panel.csv` (16/18/33 wins in 3,000);
  - Spectral use, guard, per-ante, money, drift, checkpoints, diagnostics as listed.
- Advisor round after every finished run and evaluation (built-in advisor; fresh GPT-6.1-Sol via T3 `delegate_task`,
  codex / gpt-6.1-sol / reasoningEffort high / serviceTier priority, for results and close-out; max 3 rounds, then the
  owner). Check every reviewer claim against the data. No Fable sub-agents.
- After the pass (AGENTS.md "After every training run"): data in `data/jackdaw_0.2.3/`, lab-notebook entry 44, the
  results page Rust card, README row, failure analysis, published URLs to the owner, close-out (delete your heartbeat),
  then a new questions thread (~/.claude/AGENTS.md "After a pass of runs").

## Ownership transferred to the run thread at launch
- Sole writer of `data/jackdaw_0.2.3/` and of main's `site/` (main checkout `/home/lostcase/personal_projects/balatro_rl`:
  only `site/` and `scripts/build_results_page.py` there; the campaign branch is this worktree). The build thread stops
  writing both at launch.
- The Mac box: no other job runs there while the lanes train (Linux stays off the native route until G6).

## For the next questions thread (not decisions for this pass)
- **Shop-offers check** (`notes/decisions/rust_port/shop04/offers_check/`): the plan's branch rule for a scored shop
  (good affordable jokers left unbought) is not met: at Antes 4-7 with more than $25, shop C would buy an affordable
  joker in 25-27% of visits and the agent bought it in 86-92% of those (missed 2.1-3.7% of rich visits). The asymmetry
  is offer generation and timing: shop C rerolls in 96-97% of those visits (the agent 28-66%) and arrives with about
  $18 (the agent $62-67). Build thread's recommendation for the pass after shop04: not the scored shop as a hoarding
  fix; ask the owner about an offer-generation question (rerolls when money is above the interest cap) instead.
  Limitation: the shadow sees only what the agent's own choices displayed.
- The crash hunt did not reproduce the refused-consumable state (34,074 games); the hook stays armed.

## On the machines
- Mac: `~/jru/wt_launch` at b1fe1a43b8f497dbfac5beb8d61fbc1ef3f0de20 with the lanes; build scratch under `~/jru/shop04_work/` (hunt, win panel,
  offers check, smokes: not results except the offers check and shop03's win panel); `~/jru/wt_shop04` is the build
  checkout (`runs` there is a symlink to `~/jru/wt_launch/runs`). Campaign venv (module c25bdbf6) untouched.
- Linux: no job.

## Standing owner instructions
Questions in one round with "Decision needed" first, repeated in every waiting reply; times in SGT; plain language;
steer/auto to other threads, never queue; no pushes; the port backlog stays parked; settle a thread when its work is
committed and nothing of it is running.
