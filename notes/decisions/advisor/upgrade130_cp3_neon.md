# Checkpoint 3 Review: No-AO Baseline Launch Scripts, Unit 7 & Pre-Registration (Gemini 4 Neon)

Reviewed commits `2523f31f`, `598c20ad`, `9e71156b`, `0e227417`, `caedc459`, and `0c53d100` on `a2-two-step-tarot` (`0c53d100`), read-only, with targeted probes in `py-j130`.

## Blockers

**None.** Judgment: units 7 and 8 are ready to proceed to owner approval of `hypothesis.md`, branch push, job-copy creation (`make_job_copy.md`), and the 2-night No-AO run. I found nothing that would waste a night of training, lose a copy, or invalidate the result.

## 1. Recipe parity with A2

Verified by parsing [env.sh:39-48](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/notes/decisions/v3/noao_baseline/env.sh:39) (`recipe_args 1..3`) with `train_ppo_baseline.build_parser()` (plus post-parse `honest_menu = True` at [train_ppo_baseline.py:1011-1012](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/scripts/train_ppo_baseline.py:1011)) against all three A2 manifests (`~/personal_projects/balatro_rl/jobs/v3a2/run/runs/jackdaw_0.2.3/v3_0_short_s{1,2,3}/manifest.json`). Exactly four arguments differ:

- `joker_layer`: `'ao1'` -> absent
- `stop_at`: `'07:40'` -> absent
- `keep_ckpt_at`: `[500000]` -> `[15000000]`
- `run_name`: `'v3_0_short_sK'` -> `'v3_noao_sK'`

Verified `ckpt_to_prune` over 611 saves (49,152-step cadence) keeps 31 checkpoints including `15,040,512`, and `smoke.sh`'s trailing `--timesteps 65536` cleanly overrides `--timesteps 30000000` and passes `check_args`.

## 2. Night execution, recovery, resume, and evaluation

- **Smoke & launch gating:** [supervisor_v3noao.sh:88-100](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/notes/decisions/v3/noao_baseline/supervisor_v3noao.sh:88) runs `smoke.sh` at 23:00 inside `bounded` unless `logs/smoke.PASS` matches `ident` (`head` + loaded `_native` sha256). A failed smoke exits 0 with zero launches; night 2 matches `smoke.PASS` and skips it.
- **Backstop & recovery:** Night 1 stops at 07:50 (`SIGTERM` by pgid; `SIGKILL` +5 min). Checked A2's logs (`jobs/v3a2/run/logs/v3_0_short_*.log`, which took `SIGTERM` on its guard stop): 0 `Traceback` lines, so night 2's `grep -q Traceback` guard will not falsely block resume. [restart():69-80](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/notes/decisions/v3/noao_baseline/supervisor_v3noao.sh:69) verifies both `.zip` and `.resume.pkl` against `artifacts.jsonl`, falling back to an older bundle on a cut save (~70 s max lost), or moving an uncheckpointed folder to `*_dead_<ts>`.
- **Night-2 resume guards:** [prelaunch_check.sh:51-64](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/notes/decisions/v3/noao_baseline/prelaunch_check.sh:51) checks every manifest entry (launch + recoveries) against `PIN_JACKDAW`, `PIN_DIGEST`, `route="native"`, and `native_dirty=False`; [train_ppo_baseline.py:651-658](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/scripts/train_ppo_baseline.py:651) independently refuses changed `v2_digest` or `JACKDAW_SHA` before env creation.
- **Evaluation, `ao_check`, curves:** After 3 verified `final.zip`s, [supervisor_v3noao.sh:127-146](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/notes/decisions/v3/noao_baseline/supervisor_v3noao.sh:127) runs native `v3_eval.py` (`V3_DEV`, `n=1000`, arm `V3`, joker-order check on by default, 12 workers/chunks), gates curves on `ao_check.py`, then runs the 6 curve points (`n=200`). Unit 7's `export_rows.py`, `build_results_page.py`, and `reevaluate.py` cleanly file 1.3.0 rows under `data/jackdaw_1.3.0/v3_dev_eval.csv`.

## 3. Pre-launch checks, smoke predicate, and `make_job_copy.md`

- **Pin coverage:** Wrong wheel/commit, wrong module path, dirty `native/` or jackdaw clone, changed `public_view.digest()`, and golden drift (`6a502b05`) are all caught by [prelaunch_check.sh:23-65](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/notes/decisions/v3/noao_baseline/prelaunch_check.sh:23) and/or [smoke_check.py:63-91](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/notes/decisions/v3/noao_baseline/smoke_check.py:63).
- **Incomplete joker-order stream:** Stream gaps (missing stream, mismatched `(deal, step)` vs `hands`, missing `blinds`/`game_end`/`mechanics`, `hands != PlayHand`) are caught during `smoke.sh` because `v3_eval.py:691` runs `joker_order_check.check_complete()` before writing `summary.json`. However, `smoke_check.py:90` itself checks only `bool(jo) and jo.get("selfcheck_mismatch") == 0`: see Lesser Issue 1.
- **`make_job_copy.md`:** Sound. Verified: zero tracked symlinks in `git ls-files`; `py-j130` `uv pip freeze` emits `-e file://...` and `jackdaw @ file://...` (both stripped cleanly); Python 3.13.14, the 1.3.0 wheel, and `jackdaw_v1.3.0_8a26e59a.bundle` exist; `balatro_native.pth` matches; `native/.gitignore` ignores `*.so`, `target/`, and `third_party/`; no path links back to this worktree or `jackdaw-cb107f4`.

## 4. Draft pre-registration (`hypothesis.md`)

- **A2 framing:** Honest. Explicitly descriptive only, naming all four confounds (AO, engine 0.2.3 vs 1.3.0, Python vs native route, new runs/restarts) and refusing to read a gap as "AO is worth X".
- **"Under 3 points = no measurable cost" (judgment: tighten wording):** Across `v3.0` (sd 3.03 pp), `A` (1.89 pp), and `A2` (1.18 pp), pooled copy sd is 2.17 pp, giving an unpaired 3-vs-3 SE of 1.77 pp (A2 pre-reg: 2.2–2.5 pp; 95% CI half-width ±4.9 to ±10.8 pp; 80% MDE ~6.6–9 pp). A `< 3 pp` gap is genuinely inside 3-copy noise, but calling it *"no measurable cost of switching AO off"* overstates an underpowered null (a real −2.5 pp drop is ~18% fewer wins). Rephrase to **"within 3-copy noise (`|baseline - A2| < 3 pp`: unresolved from win rates alone; use the joker-order check for the direct cost of bad orders)"**, and note 3–5 pp is still ~1.5–2 SE.
- **"Fewer than 33 of 1,000 wins = collapse" (judgment: workable with an outlier flag):** `33` is half of `v3.0`'s weakest copy (`65`), whereas half of A2's weakest (`126`) is `63`. Keeping `33` as a hard non-learning floor is defensible while No-AO's mean is unknown, provided `hypothesis.md` states its `v3.0` origin and flags any outlier copy (`< 63/1,000` or `< half the other two copies' mean`) for owner review.
- **First-deal record gap:** Accepting it is right. Verified `RecordingNativeVecEnv.reset()` ([v3_train.py:120-124](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/scripts/v3_train.py:120)) writes `TRAIN<K>x<i>_0` to `deals.jsonl`, `smoke_check.py:80-81` verifies it, and nothing outside closed `shop26_stage_c` tests reads `manifest["joker_layer"]["first_deals"]`.

## Lesser issues (non-blocking)

1. **`smoke_check.py:90` misses `order_errors`, `premise_fail`, and `hands == 0`:** Self-check (`joker_order_check.py:280-282`) checks only `out[0]` (agent's order), and `v3_eval.py:635` raises only on `selfcheck_mismatch != 0`. If alternative-order replays errored on every hand (`order_errors > 0`), both `v3_eval` and `smoke_check.py` would still PASS. Assert `jo.get("hands", 0) > 0`, `jo.get("order_errors") == 0`, and `jo.get("premise_fail") == 0` in `smoke_check.py:90`.
2. **`scripts/export_win_panel.py:86` (unit 7):** Defaults to `data/jackdaw_1.3.0/win_panel.csv` without `path.parent.mkdir(parents=True, exist_ok=True)` (unlike `export_rows.py:67`), risking `FileNotFoundError` before that folder exists. Unused by No-AO.
3. **Operational notes:** `test_noao_smoke_check.py` (in `prelaunch_check.sh`) reads A2's `jobs/v3a2/.../v3_0_short_s1/final.zip` ([unit6_support.py:26](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/tests/unit6_support.py:26))—keep `jobs/v3a2` until No-AO finishes. Curve evals ([supervisor_v3noao.sh:143](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/notes/decisions/v3/noao_baseline/supervisor_v3noao.sh:143)) also run the joker-order check (~20–25 min vs A2's 15 min). If backstop cuts a JSONL line in `v3_eval`, [rust_shop_panel.py:538-540](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/scripts/rust_shop_panel.py:538) fails closed on resume (low risk: eval ends ~03:00 SGT). `ablation_a2/paired.py:24` hardcodes `ARM = "V3AO1"` and its deal-clustered CI reflects deal sampling for 6 fixed models, not copy-to-copy variance.
