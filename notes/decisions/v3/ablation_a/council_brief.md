# Council brief: v3 learning curves and Ablation A (night 2, 13-14 Dec 2026)

Council (owner, 13 Dec): GPT-6.3 Astra, Claude Opus 5.5, Gemini 4 Neon, each at high effort, one delegate per model,
following the council skill (github.com/t3dotgg/tstack, `skills/council/SKILL.md`). Read-only review.

## Your limits

- Read-only: do not edit, create, commit or delete any file in the repository or under `jobs/`. Do not start training
  or evaluation. Small read-only diagnostics (reading JSON, TensorBoard event files, logs) are fine, at most 2 cores.
- Return your answer as your final message, in Markdown, with the sections asked for below. The coordinator saves it
  as `notes/decisions/advisor/v3_curves_council_<model>.md`.
- Check claims against the data files, not against this brief. Say when you could not check something.

## What to read

Project and plan:
- `AGENTS.md` (goals, glossary: blind, ante, panel, training seed vs game seed, recipe).
- `notes/decisions/v3/ADVICE.md` (the accepted v3 plan): section 3 (ablations), section 7 (judging, deal blocks, the
  exploratory rule), section 9 (early-warning signs), the week-by-week plan.
- `notes/decisions/v3/decisions.md` (the owner's decisions, including softlock-as-loss and skip-tag logging).
- `notes/decisions/v3/ablation_a/hypothesis.md` (written before launch: the question, the one change, the reading rule).
- `notes/decisions/v3/night2_launch_log.tsv` (launch, gate, the external kill at 0.39M steps and the resume).

Data (absolute paths on this Mac):
- Curve table: `CURVE_TABLE` (built by `notes/decisions/v3/ablation_a/curve_table.py`).
- v3.0 finals on 1,000 V3_DEV deals per copy: `~/personal_projects/balatro_rl/jobs/v3/run/eval/v3_0_30M_dev/summary.json`.
- Ablation A finals on 1,000 V3_DEV deals per copy:
  `~/personal_projects/balatro_rl/jobs/v3a/run/eval/v3_0_myopic_30M_dev/summary.json`.
- 200-deal curve evaluations: `~/personal_projects/balatro_rl/jobs/v3a/run/eval/curves/<recipe>_<step>_dev200/summary.json`.
- Training logs and TensorBoard: `~/personal_projects/balatro_rl/jobs/v3/run/runs/jackdaw_0.2.3/v3_0_s{1,2,3}/tb`,
  `~/personal_projects/balatro_rl/jobs/v3a/run/runs/jackdaw_0.2.3/v3_0_myopic_s{1,2,3}/tb`, logs under each job's
  `run/logs/`.

## Questions

1. **Is v3.0 still improving at 30M?** From the curve (win rate and mean blinds at about 5, 10, 15, 20, 25 and 30M on
   200 deals per copy) and the training diagnostics. Note that the learning rate and entropy coefficient anneal to
   their floors at 30M, so "flat at the end" and "converged" are different claims. Would you extend v3.0 (and how:
   a new schedule from the 30M weights, or a fresh longer run), or move on? Say what evidence would change your mind.
2. **Ablation A verdict**, by the rule written before launch in `hypothesis.md` (pooled win rate on 1,000 deals per
   copy, 2-3 points, at least 2 of 3 paired copies). State the verdict, the numbers, and how sure it is, given 3 copies
   whose v3.0 spread was 6.5-11.8%. Compare the two curves too: does the myopic recipe learn faster early and
   plateau lower, or the reverse?
3. **What should the next training pass be?** Within the accepted plan (`ADVICE.md` Week 2-3: v3.1 entity network
   built by day; the owner's decisions in `decisions.md`). The next pass must include the softlock-as-loss change and
   the skip-tag logging (both on `main`). Name one recommendation and its hypothesis, in a few lines.
4. **Integrity.** Anything in the data or the procedure that would make these readings wrong: the external kill and
   exact resume of Ablation A, the 200-deal curves, greedy evaluation, deal blocks, the AO1 joker reorder (must be
   active in every arm), the code head (e89087c3 for both recipes).

## Answer format

- One line per question: your verdict.
- Then the reasoning per question, with the file and number for each claim.
- A section "Disagreements with the coordinator's draft readout" (the draft is in `DRAFT_READOUT`), listing each claim
  you think is wrong or unsupported.
- A score out of 10 for the draft readout's correctness, and what would raise it.
