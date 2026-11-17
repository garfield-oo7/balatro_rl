# First training campaign on the Rust engine: plan (10 Nov 2026, for the owner's approval)

Facts: `facts.md` (commit 8fb86dd). Advisor: the built-in advisor tool (Claude Fable), consulted after the facts; its
corrections are applied in `facts.md` and its ordering is used below. Nothing in this plan is built yet. The
pre-registration is drafted only after the owner approves this plan; a fresh GPT-6.1-Sol reviewer freezes it.

## Decision needed

1. (blocking) **What "not from scratch" means.** A: keep training the existing trained copies on Rust from their checkpoints
   (warm start), starting with shop02's three copies. B: rebuild the chain from run07 trained from scratch, as owner
   decision 1 chose on 9 Nov. **Recommend A.**
2. (blocking) **First campaign = shop03 on Rust** (shop02 + 1M steps, hand play unfrozen, lr 1e-4, own shop, 3 copies).
   Alternative: the plain continuation shop02x alone. **Recommend shop03.**
3. (blocking) **Baseline and control.** Re-play shop02's three copies on the Rust panel as the comparison point, and add the
   shop02x control (shop02 + 1M steps with hand play still frozen, on Rust). **Recommend yes to both.** This answers
   shop03's round 4 Q1 too.
4. (blocking) **Which engine build to train on.** A: the official jackdaw 0.2.3 release, unless the step-4 training
   smoke measures below 30 steps/s per copy (more than about 9 h per 1M steps); then the measured number comes back to
   you before the freeze, with the score API build as the option. B: our local score API build from the start
   (faster, not yet accepted upstream). **Recommend A with that floor.** Once launched, builds change only between
   campaigns.
5. (blocking) **Run the campaign from the `jackdaw-rust-upgrade` branch with its own environment**, without switching `main`
   first. **Recommend yes.**
6. (refining) **Train on the MacBook, which is shared.** The score API thread may use up to 4 Mac processes (A3)
   and builder A 2. A: training gets what is left (about 9 of 15 cores: two copies side by side). B: training takes
   priority and the port threads move to the Linux box while it runs (12 cores: three copies). **Recommend A**; B if
   you want shop03 sooner.
7. (refining) **shop03's other round 4 questions (2-7)**, as recommended on 8 Nov: report the Spectral bugs upstream (yes); no
   Soul / Black Hole pack rule now; no Spectral teacher now; keep the Spectral guard (yes); drop the sell-rule rows;
   no pre-set 2M extension. **Recommend accepting all six as they are.**
8. (blocking) **Approve this plan** (the steps below) for building, testing, the Sol freeze review and launch. **Recommend yes.**

## Reasons

1. **Warm start.** The smoke test loaded all three shop02 copies into the Rust game. The game's inputs and move list
   have exactly the same shape and meaning as on the old engine, and each copy played 200 legal moves
   (`facts.md` section 1). The port plan ruled out reusing networks on 9 Nov because the move list would change
   ("per-index logits, table version 2"). The compatibility layer built since then removed that problem. What
   remains is that games play out a little differently, which you accepted on 10 Nov. Starting from run07 means
   rebuilding about 30-40 machine-hours of training (`jackdaw_rust_upgrade_plan.md:32`) before reaching today's
   level. A warm start begins at today's best agent (13.1-13.6 blinds per game on the old engine).
2. **shop03 first.** It was already the next experiment and only waits on your round 4 answers. It needs nothing
   that is still being ported for training: it plays its own shop, so the scripted shop is needed only for
   secondary readouts. shop02x alone would tell you less: it trains only the shop part.
3. **A fair baseline.** On Rust, shop02's old scores no longer measure the same games. The fair start point is the
   same three copies played on the Rust panel: shop03 minus that is what the extra Rust training bought. On Rust,
   shop03 also gets better simply by adjusting to Rust's rule differences. The shop02x control adjusts the same way
   but keeps hand play frozen, so shop03 minus shop02x isolates what unfreezing hand play adds. Cost: about 8 more
   hours of training on the old engine's speed, more on Rust (reason 4).
4. **Official build.** It is the version Stage 4 pins and checks, so the record names a public file. The cost is
   speed: on shop03's own game setup it ran 3.3x slower than the old engine, env side only (16.7 against 55 steps
   per second, one core, `facts.md` section 6). Training also spends time on network updates, which do not depend
   on the engine, so 3.3x is the worst case. The build step measures the real figure. If it is too slow, the score
   API build is the fix, but it is a local build, not yet accepted upstream.
5. **From the branch.** Everything the campaign uses is on the branch, and both machines already have its Python
   environment with torch and sb3-contrib. Switching `main` (Stage 6) adds nothing the campaign needs. The port plan
   said the first Rust campaigns run "on `main`", so this is a plan amendment. Results stay on the branch until
   Stage 6.
6. **The Mac.** You said it is free for training. The Linux box is shared and has about 7 free workers. The Mac has
   no systemd, so jobs run under `nohup` with `caffeinate`, and a watcher on the Linux box checks them over `ssh`.
   The port threads already use up to 6 Mac processes (A3, builder A). Two copies side by side need about
   2 x (5 env workers + 2 learner threads); three need fewer workers each or the port threads moved.
7. These were recommendations from 8 Nov that are still open. One note: the Ectoplasm bug (M1) does not exist on
   Rust, which already fixes that rule (G27). The Ankh bug (M3) has not been checked on Rust.

## Steps to the first launch

Dates are SGT, from 10 Nov about 09:00 if you answer in the morning. Every date after step 4 depends on the speed
measured there.

| # | What | Who | Done when | Earliest |
|---|---|---|---|---|
| 1 | Your answers to questions 1-8, recorded in this folder with the rule taken from each | coordinator | answers logged; A10 amendment written for "warm start" and "from the branch" | 10 Nov morning |
| 2 | Builder A commits Stage 3 steps 4-7 (shop C, `BoardSequence`, controller, C3) | builder A | commit on the branch | 10 Nov |
| 3 | **Build**, one Opus 5.5 builder thread, test-first where a test is cheap. Reduced step 10: (a) both `make_env`s use `rust_shop_view.ShopActionsWrapper`; (b) provenance without `vcs_info`: manifest records `jackdaw_version()`, wheel sha256, engine label; `data_dir()` gives `data/jackdaw_0.2.3/`; (c) warm start into a new run folder, a flag such as `--init-from ZIP` that keeps `--resume`'s guard against a mistyped name; the step counter continues from the zip (1,001,472), so 1M more steps is `--timesteps 2001472`, as in shop03's plan; (d) per-frame joker fields in `obs["joker"]` cols 10-11 checked on states holding Swashbuckler, Stencil or Throwback, `obs_compat` fix if they differ; (e) the 780004 step 44 mask case classified, fixed if it is a port bug. shop03's own items, never built: registry rows (shop02 on Rust, shop03, shop02x); `shop02_checks.py` start offset, update-health rule (approx_kl 0.02 / clip 0.15, last 12 rollouts, first 500k) and inverse trunk gate; a Mac lanes script (`nohup` + `caffeinate`, lock per seed, skip if `final.zip` exists, watcher at 250k / 500k / 750k); the hand-play drift recorder and readout. Minimal Stage 4: candidate `requirements.txt` with the hashed wheel URL, `data/jackdaw_0.2.3/`, Mac venv checked against it | builder thread | its own tests pass; one Sol code review round (A9) | 11 Nov |
| 4 | **Acceptance on the Mac**: a 30k-step training smoke from shop02_s1 (non-panel training deals, output under `/tmp`, never evaluated): it runs with `--subproc`, approx_kl and clip fraction in range, a checkpoint resumes. The **steps/s with 1, 2 and 3 copies side by side** sets the worker plan and the dates. Plus the old-engine reference on the same Mac | builder thread | numbers in the build notes | 11 Nov |
| 5 | **Baseline rows**: shop02_s1-s3 own shop, greedy, on the Rust panel (300 game seeds each), to `data/jackdaw_0.2.3/`. A Stage 5-kind panel replay; only after your yes to Q3 | campaign thread | rows committed, with the per-seed "same network, old engine vs Rust" table | 11-12 Nov |
| 6 | **Pre-registration** of shop03 on Rust (recipe, primary verdict shop03_sK minus shop02_sK on Rust, control shop02x, stop rules, readouts, cost from step 4), then the **fresh Sol freeze review** (at most 3 rounds) | campaign thread | sha256 and commit logged | 12 Nov |
| 7 | **Launch** shop03 seeds on the Mac, heartbeat armed, then shop02x after them | campaign thread | first checkpoint at 1,051,472 seen | 12 Nov |
| 8 | In parallel with training: the "+ C" panel driver (a CLI over builder A's `play_seed`: arms A and C, events, CSV rows); then the ft01_sK@1M + C rows on Rust for the "+ C" readout | builder thread | driver test passes; rows recorded after shop03's verdict | before shop03's panels |

**One thread owns shop03.** The shop03 thread in the main checkout holds round 4 with its heartbeat paused. This round
supersedes round 4; the coordinator steers that thread so that it stops acting on shop03 (campaign protocol step 8.3),
and the campaign thread of step 5 owns it from then on.

**How long training takes.** On the old engine shop03 was planned at 80-100 steps/s, 2.8-3.5 h per 1M-step copy.
On the official Rust build, the worst case from the env-side reading is 3.3x that: 9-12 h per copy. With two or
three copies side by side on the Mac, the three shop03 copies take about 1-2 days of wall time, and shop02x as much
again. Step 4 replaces these forecasts with a measurement.

## Risks the build must check, not assume

- **The first updates may be large.** The network learned its values under 42404f6's scores and now sees Rust's
  (for example an edition bonus that scores 1.5x on Rust). The update-health stop rule and the inverse trunk gate
  stay; on Rust they matter more, not less.
- **The smoke shows load-and-act, not training.** Step 4 is the first proof that `model.learn` runs on Rust.
- **The "+ C" driver depends on builder A's commit.** It gates the secondary readouts, not the launch.
- **Panel CSV writers.** `reevaluate.py` and the "+ C" driver write `data/jackdaw_0.2.3/`; never two at once, and
  never while another thread writes the same file.

## Not in this plan

Stage 3 steps 11-13, T replays, the step-14 speed table, the A6b test pruning, teachers, labels, `train_bc` and
`ScriptedShopWrapper` (none is needed to train shop03), Stage 6, and warm starts of other recipe families (run07,
run10, ft01). Each follows after the first launch (A9).
