# Brief: build and accept the first Rust campaign's essentials (first-campaign plan steps 3, 4 and 8)

You are an Opus 5.5 build thread on balatro_rl's jackdaw Rust port. The owner is Agamjyot. They are new to RL and
Balatro, so write in plain language and give times in SGT. Put every question that waits on them at the top of a reply
under "Decision needed", in full, with options and your recommendation.

Follow these, in this order:
- `AGENTS.md`;
- `notes/campaign_protocol.md` where it applies to a build;
- the global instructions: Sol-only reviews in fast mode, no Fable sub-agents, and every job you leave running wakes
  you when it finishes.

## What is decided (do not re-ask)

- **The plan:** `notes/decisions/rust_port/first_campaign/plan.md` (b030afb).
- **Facts:** `facts.md` (8fb86dd).
- **The owner's answers:** `owner_answers.md` (b859c75). The owner said: "Go with all your recommendation".
- **Amendments:** A9 and A10 in `notes/decisions/rust_port/plan_amendments.md`:
  - training on Rust comes first;
  - game-level divergence does not block;
  - shop03 warm-starts from `shop02_s{1,2,3}/final.zip`;
  - the campaign runs from this branch with `py-rust023` and the official 0.2.3 wheel;
  - if the training smoke is below 30 steps/s per copy, the number goes to the owner;
  - training takes what the port threads leave on the Mac.

## Your task: plan.md "Steps to the first launch", rows 3 and 4, then row 8

- **Row 3, build.** Build each item in the row as written; it is the authoritative list. Write tests first where a test
  is cheap. In outline:
  - (a) both `make_env`s on `rust_shop_view.ShopActionsWrapper`;
  - (b) provenance without `vcs_info`. Today `train_ppo_baseline.run_manifest` -> `reevaluate.jackdaw_commit` raises
    KeyError on the wheel, so every launch crashes;
  - (c) `--init-from ZIP` warm start into a new run folder. The step counter continues from 1,001,472, so 1M more steps
    is `--timesteps 2001472`;
  - (d) the per-frame joker fields in `obs["joker"]` columns 10-11 (Swashbuckler, Stencil, Throwback). Check them on
    states holding these jokers. If they differ from 42404f6, apply the same measure in `obs_compat` as
    `rust_shop_view.PER_FRAME_FIELDS` does, and record why the Stage 1/2 observation gates did not see it;
  - (e) the score API's mask case: seed 780004 step 44, identical observation, different action mask
    (`jackdaw-score-api` branch, `notes/decisions/rust_port/score_api/build/speed_a5_mac/traj_split_run07.jsonl`).
    Classify it, and fix it if it is a port bug;
  - shop03's never-built items: registry rows, `shop02_checks.py` changes, the Mac lanes script, the drift recorder
    and readout;
  - minimal Stage 4.
- **Row 4, acceptance on the Mac.**
  - Run a 30k-step training smoke from shop02_s1: non-panel training deals, output under `/tmp`, never evaluated.
  - Check approx_kl, clip fraction, and that a checkpoint resumes.
  - Measure steps/s with 1, 2 and 3 copies side by side, plus the old-engine reference on the same Mac.
  - **If the native observation route** (thread mcp:b05e2365, branch `rust-native-obs`) has passed its piece S gates
    by then, measure the smoke on that route too, and report both.
- **Row 8:** the "+ C" panel driver over builder A's `play_seed`. Do it in parallel; it does not gate the launch.

Rows 5-7 (baseline rows, pre-registration with the Sol freeze review, launch) belong to the campaign thread, which
picks up from your notes.

## Files and code

- **Builder A's work (Stage 3 steps 4-7):** shop C, `BoardSequence`, the controller and C3, committed on this branch
  (`stage3/build/notes_4567.md`).
- **Builder B's work:** `rust_baselines.py`, `rust_shop_view.py`.
- **The score API route:** to be folded in by the coordinator. Do not depend on it; the official wheel is the target.
- **Scope:** do not change the Stage 1-3 parity modules beyond (d) and (e). If you change `obs_compat`, rerun its
  parity tests.

## Limits

- **Mac:** training and smoke run there (`ssh mac`, `notes/decisions/rust_port/mac_setup.md`). Use your own mirror,
  `~/jru/wt_first`, and at most 4 processes, because the native-obs thread uses 4.
- **Linux:** at most 1 core (`taskset -c 5`) for short checks. The box is shared.
- **Game seeds:** never 100000-100299 (panel) or 200000-200029 (pilot). Use 796001-796999 for probes.
- **Data:** no panel, nothing under `data/` until the campaign thread's row 5. No `reevaluate.py` or
  `scripted_shop.py --record` runs.
- **The main checkout:** do not touch it. Copy any checkpoint you need from
  `/home/lostcase/personal_projects/balatro_rl/runs/` to your own scratch folder.
- **Commits:** only your own named files on this branch. No pushes.
- **Review:** one GPT-6.1-Sol code review round (fast mode) on your diff before you hand back. Check each claim before
  you act on it.

## Hand-back

Write `notes/decisions/rust_port/first_campaign/build_notes.md` with:
- the commands;
- the tests;
- each item's status;
- the speed table;
- open points.

Then tell the coordinator (thread mcp:f525aaa0-9789-44be-a35a-5bd5bcb43889) and the first-campaign thread
(mcp:9ed12ce0-8247-4dd5-ae80-86617a237d04) in one message each, mode auto. Give the owner a 10-line summary.
