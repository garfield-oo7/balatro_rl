# Review brief: bu_bc_ppo, what next after the teacher measured 2.8% (19 Dec 2026)

You are a fresh, independent, **read-only** reviewer. Do not edit, create or delete any file in the repository except
your one output file (below). Do not commit, push or launch training or evaluation. You may run at most 2 cores of
small diagnostics: reading files, `git` reads, `python -c` arithmetic, and the teacher runner on **scratch deals
1451000-1451999 only** with `--out` under `/tmp` (single process; never 1401000-1401999, never any evaluation block).
Do not play any trained network (A2 or other): that needs the owner's approval.

Repository (this worktree): `/Users/garfield007/.t3/worktrees/balatro_rl/bu-bc-ppo-b6bd0b73050c69e1`, branch
`bu-bc-ppo`, head `22a5bd77`, based on `main` `21e50f2d`. Python: `.venvs/py-j130/bin/python`.

## Goal of the project

An RL agent (MaskablePPO, network `V3Policy` [128,128], obs v3) that wins Balatro, Red Deck White Stake. Best so far:
A2, 13.6% wins on V3_DEV (with a scripted joker reorder, now retired; the owner forbids any script in play).

## What was planned (Path 2, owner-approved via a coordinator thread)

Build an offline rule teacher from Balatro University heuristics; Gate 1: teacher alone >= 30% wins on 1,000 deals
(1401000-1401999). Record its games; behaviour-clone (BC) a fresh `V3Policy` plus a critic; Gate 2: the clone alone
>= 10% wins on V3_DEV[:200]. Then a 6-copy head-to-head: 3 seeds pure PPO from scratch vs 3 seeds PPO from the BC
warm start, 30M steps each. Brief: `/Users/garfield007/.t3/userdata/providers/antigravity/ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32/antigravity-acp/brain/4cab6b99-5b51-4747-a787-a25930c35644/scratch/bu_swarm_brief.md`.

## What was measured (raw material: read it, do not trust the summary)

- Teacher: `scripts/bu_teacher.py` (v5), runner `scripts/bu_teacher_run.py`, tests `tests/test_bu_teacher.py`.
- Development log with every version and the correction: `notes/decisions/v3/bu_bc_ppo/teacher_dev.md`; raw
  summaries `notes/decisions/v3/bu_bc_ppo/teacher_dev/*.json`; the split diagnostic script and outputs
  `teacher_dev/split_diag.py`, `split_*.txt`; campaign log `notes/decisions/v3/bu_bc_ppo/log.tsv`.
- Headline: teacher v5 wins 17 of 600 scratch deals 1450000-1450599 (2.8%), 12.6 blinds/game, 0 dead ends,
  truncations, forced exits. Earlier 6-10% figures read the wrong win flag (snapshot `run.won`) and are retracted.
- Split diagnostic (blinds only valid): A2 network on everything 13.3 blinds; teacher hands + A2 shop 12.0;
  A2 hands + teacher v4 shop 10.3; teacher v5 alone 12.5 on the same 200 deals.
- Trainer: `scripts/train_ppo_baseline.py` lines ~905-1100 (`--init-from` builds a fresh `FastVecNormalize`; the
  resume bundle loads only under `--resume`). The No-AO control recipe: `notes/decisions/v3/noao_baseline/env.sh`.
- Project rules: `AGENTS.md` (compute only 23:00-08:00 SGT with owner approval; no scripts in play; no strategy reward
  terms), `notes/campaign_protocol.md`.

## The decisions to review

1. **What next for Path 2?**
   - **A (recommended by the builder):** pause the teacher; run only the pure-PPO control first (3 seeds x 30M on
     `21e50f2d`, about 30 min, the No-AO recipe), then decide on Path 2 with that baseline.
   - **B:** one more time-boxed day on the teacher with a new bar of about 13% (A2's level); BC only if it clears.
   - **C:** replace both gates with behaviour checks (teacher and clone show the shop habits and load with Metal and
     AMX on); the 6-copy head-to-head decides whether a weak teacher's warm start helps; about half a day to build
     the BC trainer.
2. **Rerun the A2-vs-teacher split check with the correct win count** (1 core, about 10 min, plays A2's network).

## What to return

For **each option** (A, B, C, and decision 2): try to refute it. Give a verdict (`sound` / `sound with fix` /
`unsound`), the strongest argument against it, its cost and its risk, and file:line evidence for every factual claim.
Then: any **blocker** in the work so far (a defect that would waste a night of compute, leak hidden deck or evaluation
state into the teacher or its labels, put a script into play, or make a win-rate comparison untrustworthy), with
file:line and a concrete failure scenario. Then your own recommendation in one paragraph. No style nits. Plain
language: the owner is new to RL.

Write your report to your output file only:
- Gemini 4 Neon: `notes/decisions/advisor/bu_bc_ppo_decision_neon.md`
- GPT-6.3-Astra: `notes/decisions/advisor/bu_bc_ppo_decision_astra.md`
