# Council review — Gemini 4 Neon

## Verdicts

1. **Is v3.0 still improving at 30M?** **Yes — unambiguously still climbing at 30M**, throttled by its 30M LR/entropy floor rather than converged; **do not extend v3.0 on the MLP now** — move on to locking `(gamma, gae_lambda, reward)` and training `v3.1`, revisiting a 50–60M schedule only if `v3.1` underperforms or is itself still climbing at 30M.
2. **Ablation A verdict:** **Meets the pre-registered exploratory rule for "myopic settings are better"** (`11.6%` vs `8.3%`, `+3.3` pts pooled, `3/3` paired copies higher), with real deal-level precision (`+3.27 ± 0.82` pts SE) but **weak recipe-level certainty** (`n=3` copies, paired `t_2 = 2.32`, `p = 0.146`, 95% CI `[-2.8, +9.3]` pts) and **confounded attribution** (horizon + `r_step` + `r_win` + skip penalty); the curves show Ablation A learned much faster early and nearly plateaued in mid/late-ante survival by 25–30M while `v3.0` was still surging and catching up.
3. **Next training pass:** **Run a 1-night `v3.0`-code pass testing `gamma=0.99, gae_lambda=0.95` with `--reward v3` (Ablation A2) on `main` + newly implemented skip-tag logging in `v3_eval.py`**, while `v3.1` is built by day — isolating horizon from the legacy reward's bundle (`r_step = -0.02`, `r_win = +10`, skip penalty) and ensuring `main`'s softlock-as-loss rule is actually active.
4. **Integrity:** **Clean on training, exact resume, AO1, deal blocks, and code head (`e89087c3`)** — TensorBoard overlaps prove bit-exact resumes across all stops (`max_vl_diff <= 2.98e-8`), `ao_check.py` passes on both finals and all 12 curve points, and 200-deal finals match the first 200 deals of the 1,000-deal runs with 0 diffs; **two caveats**: the 200-deal curve subset overshoots Ablation A's 1,000-deal final by `+2.1` pts (`13.7%` vs `11.6%`), and **skip-tag logging is not yet implemented in code on `main`** (only the decision row is).

---

## 1. Is v3.0 still improving at 30M?

**Yes — `v3.0` is clearly still improving at 30M and has not converged.**

- **Late-ante survival is surging between 25M and 30M**, not flattening. Reading all six checkpoints from [`curves/v3_0_*_dev200/summary.json`](~/personal_projects/balatro_rl/jobs/v3a/run/eval/curves/v3_0_final_dev200/summary.json) (200 deals × 3 copies = 600 games per point):
  - **20M → 25M → 30M (final, 200 deals):**
    - Ante 4 Boss beaten: `80.7% → 83.2% → 88.8%` (`+5.6` pts in last 5M)
    - Ante 5 Boss beaten: `59.0% → 64.7% → 72.8%` (`+8.1` pts)
    - Ante 6 Boss beaten: `31.2% → 40.5% → 49.0%` (`+8.5` pts; all 3 copies up: s1 `31%→50%`, s2 `48%→52%`, s3 `42%→46%`)
    - Ante 7 Boss beaten: `13.5% → 18.8% → 25.3%` (`+6.5` pts)
    - Ante 8 Boss beaten (win): `3.2% → 6.5% → 8.3%` (`+1.8` pts)
    - Mean blinds: `12.17 → 13.04 → 14.75` (`+1.71` blinds; skips also fell from `3.37 → 2.75`, after peaking at `4.49` at 15M)
- **Training diagnostics confirm under-convergence under an annealed schedule** (from TensorBoard event files under [`jobs/v3/run/runs/jackdaw_0.2.3/v3_0_s1/tb`](~/personal_projects/balatro_rl/jobs/v3/run/runs/jackdaw_0.2.3/v3_0_s1/tb) through `s3/tb` and [`manifest.json`](~/personal_projects/balatro_rl/jobs/v3/run/runs/jackdaw_0.2.3/v3_0_s1/manifest.json)):
  - `balatro/win_rate` (stochastic policy, 500k-step window) accelerated through the final 5M in every copy: s1 `1.3% (25M) → 3.8% (28M) → 4.6% (30M)`, s2 `3.4% → 5.4% → 6.9%`, s3 `2.3% → 4.7% → 5.3%`.
  - Trailing 1M (29M–30M) policy entropy is still high (`-1.060 / -1.144 / -0.908` nats vs Ablation A's `-0.679 / -0.666 / -0.584`), and greedy eval (`8.3%`) sits `+2.6` pts above trailing 1M stochastic training win rate (`5.74%` mean), showing the policy is still broad.
  - Trailing 1M critic `explained_variance` is `0.754 / 0.721 / 0.747` (`value_loss` `0.299 / 0.379 / 0.326`), having *worsened* in `value_loss` from `0.21–0.25` at 20M as `+25` terminal wins began firing under `gamma = 0.998`.
  - Meanwhile, `--lr-schedule linear` drove LR from `3e-4` to `3e-5` and `--ent-schedule linear` drove `ent_coef` from `0.03` to `0.005` by 30M (`manifest.json`), pulling `approx_kl` down to `0.0023–0.0042` and `clip_fraction` to `0.010–0.021` ([`v3_0_s1.resume2.log`](~/personal_projects/balatro_rl/jobs/v3/run/logs/v3_0_s1.resume2.log)–`s3`). The updates are being braked by the floor, not by saturation.

**Recommendation: move on rather than extending `v3.0` now.**
- `v3.0` is the `[128, 128]` MLP stepping stone (`V3Policy`, [`scripts/v3_policy.py`](<repo>/scripts/v3_policy.py)); it already cleared the 3 Jan milestone (`8.3%` vs `5–10%` target in [`ADVICE.md:197`](<repo>/notes/decisions/v3/ADVICE.md#L197)) and runs on pre-`main` code `e89087c3` (lacking softlock-as-loss and the visit-cap fix).
- Extending `v3.0` from its 30M weights at `lr=3e-5` would crawl, and resetting the LR/entropy schedule mid-run mixes schedules on a flat-MLP architecture that is about to be replaced by `v3.1` (entity network + hand size > 8, [`ADVICE.md:254-263`](<repo>/notes/decisions/v3/ADVICE.md#L254-L263)).
- **What evidence would change my mind:** (a) if `v3.1` fails to beat `v3.0` at 30M or runs below ~200 steps/s/lane on Mac, making the fast 754 steps/s MLP our January champion, or (b) if Ablation A2 (`gamma=0.99, gae_lambda=0.95, reward=v3`) still loses to Ablation A and we need to test whether `gamma=0.998` has a higher asymptote than `0.99`. In either case, run a **fresh 50–60M schedule** (or resume from 30M with a fresh cosine/linear re-warmup only for an exploratory check, never flat at `3e-5`).

---

## 2. Ablation A verdict

**Pre-registered rule verdict: "The myopic settings are better" is met on `V3_DEV`.**

- **Headline numbers** ([`data/v3/v3_dev_eval.csv`](<repo>/data/v3/v3_dev_eval.csv), [`jobs/v3/run/eval/v3_0_30M_dev/summary.json`](~/personal_projects/balatro_rl/jobs/v3/run/eval/v3_0_30M_dev/summary.json), [`jobs/v3a/run/eval/v3_0_myopic_30M_dev/summary.json`](~/personal_projects/balatro_rl/jobs/v3a/run/eval/v3_0_myopic_30M_dev/summary.json), verified directly from both `results.json` files):
  - **Pooled wins:** Ablation A `347/3,000` (`11.57%`, Wilson 95% `[10.47%, 12.76%]`) vs `v3.0` `249/3,000` (`8.30%`, Wilson 95% `[7.37%, 9.34%]`) = **`+3.27` points pooled**.
  - **Paired copies:** s1 `94 vs 66` (`+2.8` pts, sign `p = 0.0184`), s2 `129 vs 118` (`+1.1` pts, `p = 0.442`), s3 `124 vs 65` (`+5.9` pts, `p = 3.31e-6`), all matching [`paired.json`](<repo>/notes/decisions/v3/ablation_a/paired.json). **3 of 3 copies higher.**
  - By [`hypothesis.md:38-39`](<repo>/notes/decisions/v3/ablation_a/hypothesis.md#L38-L39) (*"pooled win rate at least 2-3 points higher, with at least 2 of 3 copies higher"*), the rule is satisfied.
- **How sure is it?**
  - **For these 3 trained copies on `V3_DEV` (deal-level certainty): very high.** Clustering the 3 copies on each of the 1,000 shared deals (`results.json`) gives **`+3.27 ± 0.82` pts SE** (`z = 3.99`, 95% CI `[+1.66, +4.87]` pts). This is not deal-sampling luck.
  - **For the recipe across new training seeds (copy-level certainty): moderate / exploratory only.** The 3 paired copy diffs are `[+2.8, +1.1, +5.9]` pts: mean `+3.27`, sample SD `2.43`, SE `1.41`, paired **`t_2 = 2.32` (`p = 0.146`), 95% t-CI `[-2.78, +9.31]` pts**. With `v3.0` copy SD `3.03` pts (spread `6.5–11.8%`) and Ablation A copy SD `1.89` pts (`9.4–12.9%`), `n=3` cannot clear a confirmatory 5% bar; it is strong enough for an exploratory decision, not proof.
- **Where the win-rate gap comes from (and why the curves diverge in shape):**
  - **Early speed vs late plateau:** Ablation A learned dramatically faster early and led at every checkpoint, **but nearly plateaued in late-ante survival between 25M and 30M** while `v3.0` was still surging (`curves/*_dev200/summary.json`):
    - At **10M**: Ablation A led A5 by `+19.5` pts (`47.2%` vs `27.7%`), A6 by `+8.7` pts (`18.0%` vs `9.3%`), wins `1.7%` vs `0.0%`.
    - At **25M**: Ablation A led A5 by `+7.6` pts (`72.3%` vs `64.7%`), A6 by `+7.7` pts (`48.2%` vs `40.5%`), A7 by `+8.4` pts (`27.2%` vs `18.8%`), wins `10.7%` vs `6.5%`.
    - At **30M (200 deals)**: `v3.0` nearly caught Ablation A at A5 (`72.8%` vs `72.8%`) and A6 (`49.0%` vs `49.8%`); Ablation A's 25M→30M gains were tiny on A5 (`+0.5`), A6 (`+1.6`), A7 (`+2.1`), and mean blinds (`18.72 → 18.96`, `+0.24`), and its apparent `+3.0` pt win jump (`10.7% → 13.7%`) is inflated by a `+2.1` pt 200-deal overshoot (full 1,000-deal final is `11.6%`; deals `1100200–1100999` are `265/2,400 = 11.04%`).
  - **Conditional survival on 1,000 deals** (`summary.json`): conditional ante-to-ante survival from A1 through A7 is nearly identical (`v3.0`: `96.9 / 97.5 / 98.3 / 94.2 / 82.5 / 68.9 / 53.2%`; Ablation A: `98.4 / 98.1 / 98.7 / 94.6 / 81.1 / 70.4 / 56.1%`). The main separation is **Ante 7 → Ante 8 conversion: `40.2%` (`347/864`) for Ablation A vs `31.4%` (`249/794`) for `v3.0` (`+8.8` pts)**.
  - **Attribution is genuinely confounded — and NOT clearly about skipping:** Ablation A changed four coupled mechanisms (`gamma=0.99 / gae_lambda=0.95`, `r_win=+10 vs +25`, `r_step=-0.02 vs 0.0`, and `ladder=False` skip penalty; [`native/crates/balatro_native/src/obscompat.rs:88-92`](<repo>/native/crates/balatro_native/src/obscompat.rs#L88-L92)).
    - Critic stability / sample efficiency clearly benefited from the shorter horizon and smaller `r_win`: trailing-1M `explained_variance` `0.865–0.875` vs `0.721–0.754`, `value_loss` `0.144–0.161` vs `0.299–0.379` (TB).
    - Shop economy also diverged sharply: Ablation A played `+4.2` more blinds/game and did more rerolls (`9.34` vs `7.82`, `results.json`) and 4× more vouchers (`1.16` vs `0.29`), **yet took fewer total steps per game (`148.8` vs `157.0`; wins `184.9` vs `202.6`)** because it slashed packs (`6.90` vs `12.08`, dropping Standard `1.45 → 0.035`, Arcana `1.38 → 0.067`, Spectral `0.25 → 0.007`) and `UseConsumable` (`1.49 → 0.22`) while holding `$50` vs `$23` at Ante 8 (`summary.json`). Both `r_step = -0.02` and non-skipping cashflow drive that.
    - Contrary to the draft's skip-blame lean, **within `v3.0`'s own 3,000 games** (`v3_0_30M_dev/results.json`), skipping Ante 1 Small Blind did not raise Ante 1–3 mortality (`53/713 = 7.4%` vs `160/2,287 = 7.0%`), and among Ante 3 Boss survivors (`n = 2,787`, free of post-A3 survivorship bias), games where `v3.0` took **0 skips in Antes 1–3** (`n = 376`) had the lowest `v3.0` win rate (`7.7%`, A6 `39.4%`) and the **largest** deficit vs their myopic twin (`14.1%`, `-6.4` pts), compared to `-0.8 / -2.4 / -3.5` pts for 1 / 2 / 3+ early skips. (Observational and confounded by offered tags, so not causal proof — but it argues against assuming skips caused the gap.)

---

## 3. What should the next training pass be?

**Recommendation: Run Ablation A2 (`v3.0` MLP, 3 copies × 30M, 1 night) on `main` + newly wired skip-tag logging in `v3_eval.py`, combining `gamma = 0.99`, `gae_lambda = 0.95` with `--reward v3` (`ladder = True`, `r_step = 0.0`, `r_win = +25`, plus `main`'s softlock-as-loss and visit-cap fix), while `v3.1` is built by day.**

- **Why this fits `ADVICE.md` and `decisions.md`:**
  - Fits [`ADVICE.md` Week 2 item 3](<repo>/notes/decisions/v3/ADVICE.md#L253) (1-night buffer/tuning pass to lock `(gamma, gae_lambda, reward)` before spending 3–4 nights on `v3.1`), using an otherwise idle Mac night while `v3.1` is built during the day.
  - **Critical code constraint:** `main`'s softlock-as-loss commit (`bd5fff26`, [`obscompat.rs:678-681`](<repo>/native/crates/balatro_native/src/obscompat.rs#L678-L681), [`scripts/balatro_wrappers.py:450-452`](<repo>/scripts/balatro_wrappers.py#L450-L452)) **only applies to `reward_mode == "v3"`** (`legacy` stays truncated with reward `step`). Running `v3.1` directly on `--reward legacy` would silently violate the owner's softlock-as-loss decision ([`decisions.md:28`](<repo>/notes/decisions/v3/decisions.md#L28)) unless `--reward legacy` were forked, and would bake in `SkipBlind = 0.0` and near-zero Arcana/Spectral pack usage.
  - **Required daytime prerequisite before launch:** wire skip-tag logging into [`scripts/v3_eval.py`](<repo>/scripts/v3_eval.py) (`MechanicsWrapper` currently does not record tags on `SkipBlind`, lines 93–116) and rebuild the native wheel from `main` (so `b4b9e215` and `bd5fff26` are in `_native.abi3.so`).
- **Hypothesis:** If `gamma = 0.99 / gae_lambda = 0.95` drove Ablation A's faster value learning and higher 30M win rate, A2 will reach **≥ 11% pooled win rate on `V3_DEV` (≥ 2/3 copies ≥ +2–3 pts over `v3.0`'s `8.3%`)** while preserving skip-neutrality and active Arcana/Tarot/pack exploration — locking `(gamma=0.99, gae_lambda=0.95, reward=v3)` for `v3.1`. If A2 stays near `8–9%` while still skipping and opening ~12 packs/game, we know the **reward bundle** (`r_win=+25` variance, `r_step=0.0` pack over-opening, and/or skipping) — not horizon alone — caused the gap; **note cleanly that A2 separates horizon from the reward bundle, not skipping from `r_step`/`r_win`** (if A2 falls short, inspect its critic `value_loss` and skip-tag-stratified wins to decide whether to lower `r_win` or proceed to `v3.1` on `v3` reward).

---

## 4. Integrity

Overall integrity of the Night 1 (`v3.0`) and Night 2 (`Ablation A`) runs and evaluations is **high**:

- **Code head and native module:** Both [`jobs/v3/run`](~/personal_projects/balatro_rl/jobs/v3/run) and [`jobs/v3a/run`](~/personal_projects/balatro_rl/jobs/v3a/run) are clean checkouts at `e89087c35289780c297e8d4d06abec4364c0e0fe` (`scripts_dirty: false`, `native_dirty: false`), with identical native module sha256 `d8ebfb0f...` across all 6 `manifest.json` files and all recovery entries. Only `gamma`, `gae_lambda`, `reward`, and `run_name` differ between `RECIPE` and `ABLATION_A` ([`tests/test_v3_trainer.py:249-264`](<repo>/tests/test_v3_trainer.py#L249-L264) and all 6 `manifest.json` files).
- **External kills and exact resumes (Ablation A and `v3.0`):**
  - Ablation A had **3** stops/resumes (`393,216`, `491,520`, and the intentional `ProcessType Standard → Interactive` relaunch at `737,280`; [`night2_launch_log.tsv`](<repo>/notes/decisions/v3/night2_launch_log.tsv) rows A4–A8); `v3.0` had **2** (`12,828,672` and `~25.2M`).
  - **Verified bit-exact from TensorBoard:** On every overlapping post-checkpoint step replayed after an ungraceful stop across all 6 copies (`v3_0_s1..3` and `v3_0_myopic_s1..3`), `train/value_loss` matches within `2.98e-8` and `train/entropy_loss` within `4.77e-7` (float32 epsilon).
  - **Verified from `deals.jsonl`:** `0` within-segment duplicate deals across all 6 copies; every cross-segment overlap corresponds solely to the discarded post-checkpoint rollouts after an ungraceful kill/stop (clean `--stop-at` boundaries show 0 discarded deals).
  - **Verified from `artifacts.jsonl`:** Every resumed checkpoint (`393216`, `491520`, `737280`) and every `final.zip` (`s1 39688fcb`, `s2 27850585`, `s3 c0134cc6`) has 1 matching sha256 entry in `artifacts.jsonl` and matches the `v3_eval.json` pin.
  - Training had `0` `balatro/dead_ends` and `0` `balatro/truncations` across all 30M steps of all 3 Ablation A copies (vs 1 known dead end in `v3_0_s3` around `25.29M`).
- **AO1 joker reorder:** Directly ran [`scripts/ao_check.py`](<repo>/scripts/ao_check.py) on both 1,000-deal finals and all 12 `dev200` curve outputs — **14/14 PASS** (finals: `v3.0` 43,911 firings / 4,754 reorders; Ablation A 56,295 firings / 3,170 reorders).
- **Deal blocks and greedy determinism:** Both 1,000-deal evaluations ran arm `V3AO1` on `V3_DEV` (`1100000–1100999`) with `0` dead ends, `0` truncations, `0` forced exits, and `0` masked moves. Both `final_dev200` curve runs reproduce the exact `won`, `blinds`, and `skips` of deals `1100000–1100199` from the 1,000-deal `results.json` files (**0 diffs across 1,200 games**). One intermediate curve point (`v3_0_15040512_dev200`, `v3_0_s3`) had `forced_exits = 1` (the 30-move visit cap working as intended, not an integrity failure).
- **Two integrity/process flags to fix before the next pass:**
  1. **200-deal curve sampling noise:** Deals `1100000–1100199` overshoot Ablation A's 1,000-deal win rate by `+2.1` pts (`82/600 = 13.67%` vs `265/2,400 = 11.04%` on `1100200–1100999`), whereas `v3.0` happened to match (`8.33%` vs `8.29%`, though s2 was `14.0%` vs `11.2%`). Reading 25M→30M win-rate slopes off `n=200` without cross-checking A5/A6/A7 and the 1,000-deal final is misleading.
  2. **`main` does not yet have skip-tag logging in code** (contrary to both `council_brief.md:45` and `readout_draft.md:103`), and `main`'s softlock-as-loss (`bd5fff26`) does not fire under `--reward legacy`.

*Could not check:* Whether any external macOS process affected CPU scheduling during the 0.39M/0.52M kills beyond what is logged in `night2_launch_log.tsv` and `rss_samples.tsv`; however, TB bit-exactness proves the training math was unaffected.

---

## Disagreements with the coordinator's draft readout

Draft checked: [`notes/decisions/v3/ablation_a/readout_draft.md`](<repo>/notes/decisions/v3/ablation_a/readout_draft.md). All headline win/ante/shop/AO1/paired numbers in the draft checked out accurately against the raw files, but **five substantive claims are wrong, unsupported, or misleading**:

1. **Wrong factual claim: *"the softlock-as-loss change and the skip-tag logging (both on `main`)"* (`readout_draft.md:103`).**
   - `git diff --stat e89087c3..origin/main -- scripts/ native/ tests/` shows only 6 files changed (visit-cap fix `b4b9e215` and softlock-as-loss `bd5fff26`). Commit `90722f76` only added 2 prose lines to `notes/decisions/v3/decisions.md`. [`scripts/v3_eval.py:93-116`](<repo>/scripts/v3_eval.py#L93-L116) does not log skip tags, and `origin/v3-skip-census` (`992de1ba`) is an unmerged standalone replay script.
   - Related omission: `bd5fff26` ([`obscompat.rs:678-681`](<repo>/native/crates/balatro_native/src/obscompat.rs#L678-L681), [`balatro_wrappers.py:450-452`](<repo>/scripts/balatro_wrappers.py#L450-L452)) gates softlock-as-loss on `reward_mode == "v3"`, so the draft's **Candidate 1 (`v3.1` on `legacy` reward, `readout_draft.md:105`) would not actually include softlock-as-loss** without a code change.
2. **Unsupported causal framing on skipping and Candidate 2 (`readout_draft.md:19-21, 107-109`).**
   - *"The copy pattern leans toward skipping"* relies on 3 points (`s1/s2/s3`), whereas within `v3.0`'s own 3,000 games (`v3_0_30M_dev/results.json`), skipping A1 Small did not raise A1–3 deaths (`7.4%` vs `7.0%`), and among A3 Boss survivors (`n=2,787`), `v3.0`'s **0-skip A1–3** games had the *lowest* win rate (`7.7%`) and *largest* deficit vs Ablation A (`-6.4` pts vs `-0.8 / -2.4 / -3.5` pts for 1 / 2 / 3+ skips).
   - Saying that if Candidate 2 (`gamma=0.99, gae_lambda=0.95, reward=v3`) falls back toward `v3.0` *"while still skipping, the skip behaviour is the harm"* ignores that `--reward v3` vs `legacy` also bundles **`r_step = 0.0` vs `-0.02`** (directly reflected in `v3.0` taking *more* steps/game — `157.0` vs `148.8` — and opening `12.1` vs `6.9` packs, including `1.45` vs `0.035` deck-diluting Standard packs, plus `7×` more `UseConsumable`: `1.49` vs `0.22`) and **`r_win = +25` vs `+10`** (driving higher `value_loss` `0.30–0.38` vs `0.14–0.16`). Candidate 2 splits **horizon vs reward bundle**, not **horizon vs skipping**.
3. **Misleading curve comparison: *"neither curve is flat at 30M. From 25M to 30M v3.0 gained +1.8 points and A +3.0 on these 600 games"* (`readout_draft.md:77-79`).**
   - This makes Ablation A look *more* rising than `v3.0` at 30M, which is backwards. Ablation A's `+3.0` pt win jump on `dev200` is inflated by a `+2.1` pt subset overshoot (`13.7%` on `dev200` vs `11.6%` on `dev1000`), while its A5 (`+0.5`), A6 (`+1.6`), A7 (`+2.1`), and mean blinds (`+0.24`) almost flattened from 25M→30M. Conversely, `v3.0` surged across every late ante from 25M→30M (A4 `+5.6`, A5 `+8.1`, A6 `+8.5`, A7 `+6.5`, blinds `+1.71`), essentially sitting at 30M where Ablation A was at 25M.
4. **Incomplete uncertainty and noisy single-update critic readout (`readout_draft.md:35-37, 82-85`).**
   - The draft cites the naive 3,000-pair sign test (`p = 5.7e-6`) without reporting either the **deal-clustered SE/CI** (`+3.27 ± 0.82` pts, `95% CI [+1.66, +4.87]`) or the **copy-level paired t-test** (`t_2 = 2.32`, `p = 0.146`, `95% CI [-2.78, +9.31]`).
   - Quoting the single last log update for `explained_variance` (`v3.0 0.76 / 0.75 / 0.83` vs `A 0.82 / 0.88 / 0.90`) obscures a cleaner gap due to per-update noise (`v3_0_s3` was `0.69` one update earlier); 29M–30M trailing TB means are `0.721–0.754` vs `0.865–0.875` (`value_loss` `0.299–0.379` vs `0.144–0.161`).
5. **Minor procedural/metric omissions (`readout_draft.md:50-51, 55-64, 97-99`).**
   - Line 97 mentions the two external kills (`0.39M`, `0.52M`) and then jumps to `737,280 → 30M`, omitting the third intentional stop/resume at `737,280` (`night2_launch_log.tsv` row A8) and `v3.0`'s own two resumes (`12.8M`, `~25.2M`).
   - Line 50 omits `forced_exits = 1` at the `v3_0_15040512_dev200` curve checkpoint (`v3_0_s3`), and the shop table omits `UseConsumable` (`1.49` vs `0.22`), `Reroll` (`7.82` vs `9.34`), `RerollBoss` (`0.0` in both), and total agent steps (`157.0` vs `148.8`).

---

## Score for the draft readout

**7.0 / 10**

Every reported number verified cleanly against the primary JSONs, CSV, and logs, and the draft rightly flags the bundled ablation, the skip distortion of mean blinds, and the 3-copy limit. To raise it to **9.5–10/10**:
1. **Fix the `main` code-state error** (note that skip-tag logging must still be implemented in `v3_eval.py`, and that `bd5fff26` softlock-as-loss only fires under `--reward v3`, not `--reward legacy`).
2. **Tighten the causal claim on skipping and Candidate 2**: replace *"the copy pattern leans toward skipping"* with the actual within-`v3.0` skip breakdown, and frame Candidate 2 honestly as splitting **horizon vs reward bundle** (`ladder`, `r_step`, `r_win`), adding `UseConsumable`, `Reroll`, and steps/game to the shop table.
3. **Correct the 25M→30M curve interpretation** using Ante 4–7 clear rates and noting Ablation A's `+2.1` pt `dev200` overshoot (`13.7%` vs `11.6%`) alongside the A7→A8 conversion jump (`40.2%` vs `31.4%`).
4. **Add proper uncertainty and smoothed TB diagnostics**: deal-clustered SE (`±0.82` pts), copy-level paired `t`-interval (`[-2.8, +9.3]` pts), trailing-1M TB `explained_variance` / `value_loss`, and the complete 3-resume trail with TB bit-exactness verification.
