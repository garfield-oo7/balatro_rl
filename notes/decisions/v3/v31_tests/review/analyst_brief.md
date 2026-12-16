# Analyst brief: independent evaluation of one v3.1 test arm at 5M (17 Dec 2026)

You are one of two analysts. Each of you evaluates the arm on your own. A council then reviews both reports without
knowing who wrote which. Work alone: do not read any other `analyst_*` folder or any `council/` folder under
`notes/decisions/v3/v31_tests/review/`, and do not sign the report with your model or vendor name.

Arm: **{ARM}** (run name `{RUN}`). Repository (read it here):
`/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0`. Job copy (read only):
`/Users/garfield007/personal_projects/balatro_rl/jobs/v31t/run`.

## Question

The arm adds one change to v3.1 (the entity network that won 80 of 3,000 V3_DEV games against A2's 408). Read
`notes/decisions/v3/v31_tests/hypothesis.md` first: it names the change, the pre-registered 5M gate (two bars), and
what each outcome means. Answer:

1. **Gate.** Does the arm pass or fail each bar, recomputed by you from the raw data (not copied from the gate file)?
   How far from the bar, and how sure (copy-to-copy spread, window noise)?
2. **Did the change do what it was meant to?** For L: is the actor latent's size now bounded, and did approx_kl and
   clip fraction fall towards A2's? For S: does the shop behave more like A2's (buy, sell, skip, reroll rates;
   what it buys)? Measure, don't infer.
3. **Learning pace and behaviour** against A2 and plain v3.1 at the same steps: the training ante curve over
   0-5M, the 600 curve games (antes reached, Ante 5 Boss share, wins), and the per-copy habits the v3.1 deep dive
   found (s1 never sells, s2 never skips; weak boss-specific hand play, e.g. The Needle). Which of v3.1's failure
   signs are gone, which remain?
4. **What next**, as options with your recommendation and its reasons, for the owner to decide: continue this arm to
   15M (its bar there: 30 or more wins of 600), drop it, or something else. Flag anything that makes the result
   untrustworthy (a bug, a broken evaluation, a confound).

## Data

- Arm: `jobs/v31t/run/logs/{RUN}_s{1,2,3}.*.log` (SB3 tables; parse with
  `notes/decisions/v3/v31/kl_analysis/parse_logs.py` `series`, as `notes/decisions/v3/v31_tests/gate_5m.py` does),
  `logs/gate_5m_{RUN}.txt`, `logs/supervisor.log`, `logs/curve_{RUN}_5M.log`, `eval/{RUN}_5M_dev200/` (600 curve
  games), `runs/jackdaw_0.2.3/{RUN}_s{1,2,3}/` (final.zip, manifest, tb). The arm paused 17:57-00:31 SGT; that
  changes wall time only.
- References at the same 5M point: A2 `jobs/v3a2/run/logs/v3_0_short_s*.log`, `jobs/v3a2/run/eval/curves/v3_0_short_5013504_dev200/`;
  v3.1 `jobs/v31/run/logs/v3_1_s*.log`, `jobs/v31/run/eval/curves/v3_1_5013504_dev200/`. Later curve points exist for
  both (10M-30M) if useful for context.
- What we already believe about v3.1: `notes/decisions/v3/v31/readout.md`, `notes/decisions/v3/v31/deep_dive/`
  (`OPUS_REPORT.md`, `neon/REPORT.md`), `notes/decisions/advisor/v3_31_deepdive_council_*.md`. Treat these as
  claims to check, not facts.
- The change itself: `scripts/v31_policy.py` (`latent_norm`, `shop_direct`), `scripts/shop_head.py`.

## Limits

- Read only, except your output folder. Do not commit, push, or change code, notes or jobs.
- Arm S of the same test is training on this Mac. Use at most 2 CPU cores, for small diagnostics only (parsing logs,
  reading results, loading one model on CPU for a few hundred observations). No training, no new evaluation panels.
- Every number you report comes from a command you ran or a file you cite (path and line or field). Say plainly where
  you could not check something.
- Plain language: the owner is learning RL. Explain a term on first use.

## Output

Write `notes/decisions/v3/v31_tests/review/{RUN}/{SLOT}/REPORT.md` (at most about 400 lines), plus any scripts and CSVs
you used in the same folder. Open with a 10-line summary: gate verdict per bar, the three most important findings, and
your recommendation. Finish within about 75 minutes.
