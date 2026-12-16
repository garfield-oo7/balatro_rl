# Council brief: why v3.1 failed, and what next (16 Dec 2026)

You are one of two council reviewers, working independently. Do not read the other reviewer's output; you can't see it anyway. You did not write either report.

## The result
- A2 (flat MLP, V3Policy, gamma 0.99, lambda 0.95) won 408 of 3,000 V3_DEV games: s1 133, s2 149, s3 126.
- v3.1 used A2's exact recipe and seeds with a new entity network (`scripts/v31_policy.py`, `--hand-cap 32`). It won 80 of 3,000: 13 / 36 / 31.
- The pre-registered reading (`notes/decisions/v3/v31/hypothesis.md`) is "worse at 30M; keep A2's network; diagnose".

## The two reports to review (worktree `/Users/garfield007/.t3/worktrees/balatro_rl/v3.1-build-55f8aa3092516fb0`)
1. **Opus report:** `notes/decisions/v3/v31/deep_dive/OPUS_REPORT.md`, which combines three tracks. Their evidence is in `deep_dive/training/`, `deep_dive/behaviour/` and `deep_dive/code/`.
2. **Neon report:** `notes/decisions/v3/v31/deep_dive/neon/REPORT.md`, with scripts and tables in the same folder. It was written independently of the Opus report.

## Raw data (read-only)
- **Jobs:** `~/personal_projects/balatro_rl/jobs/v31/run` and `jobs/v3a2/run`. Each has `logs/` (training logs), `runs/jackdaw_0.2.3/<run>_sK/` (models), `eval/` (results.json, summary.json, curves).
- **Code:** `scripts/`.
- **Plan:** `notes/decisions/v3/ADVICE.md`.

## Limits
- Read-only.
- No training and no evaluation panels. Small probes are fine, at most 2 cores.
- No file deletion.
- Write only your output file.

## Questions
1. Where do the two reports agree, and where do they disagree? For each disagreement, which side does the evidence support? The known one: is latent growth and tanh saturation the cause (Neon ranks it first) or a symptom (the Opus code track tested it and demoted it), and how does the Opus training track's "effective step 3x" fit in? Check against the data and scripts, not just the prose.
2. Which claims are wrong, unsupported or overstated in either report? Give file and line, and the evidence.
3. Your ranked explanation of the failure, each item with a confidence.
4. **What next.** Judge the proposed options:
   - Neon: a fixed v3.1b from scratch with several fixes and a 15M gate.
   - Opus: no-training checks first, then a lower-learning-rate resume from 5M, then v3.1b only if that passes.
   - Staying on A2.
   - Where two-step Tarot targeting should go.

   Give your own recommendation, with costs on one MacBook (v3.1 runs about 1 night per 15M steps for 3 copies) and a stop rule. Keep to blockers and decisions that matter. Fight scope creep: one change at a time unless bundling is justified.
5. Is anything in the deep dive itself likely to mislead the owner?

## Output
Plain language for an owner new to RL, 1-2 pages, and a verdict at the top.
