# Council brief, v3.1 step 1: the build plan (15 Dec 2026)

Council (owner, 15 Dec: "use the council of astra 6.3 + neon over here as well"): GPT-6.3 Astra and Gemini 4 Neon,
one delegate each, read-only review. Repository: the worktree you were started in, branch `v3.1-build`, plan commit
3b928da6 (`git log --oneline -3`). Two builders are editing this checkout while you read (Track P: `scripts/v31_policy.py`,
the trainer, `v3_eval.py`, tests); their work is not under review yet. Review the plan, not their partial code.

## Your limits

- Read-only. Do not edit, create, commit or delete any file in the repository, under `~/personal_projects/balatro_rl`
  or under `jobs/`. Do not start training, evaluation, launchd jobs, `maturin` or pytest. Reading files and data, and
  small read-only Python on saved results, are fine, at most 2 cores.
- Answer as your final message in Markdown. The coordinator saves it as
  `notes/decisions/advisor/v3_31_plan_<model>.md`.
- Report **blockers first**: a problem that would waste a 24-33 hour training run, make v3.1 vs A2 (Ablation B)
  untrustworthy, leak hidden information, or break route parity. Then other findings, at most five, ranked. No style
  notes. Say what you checked and what you could not. Push back on scope: anything that does not earn its place.

## What v3.1 is

`notes/decisions/v3/v31/build_plan.md` (the contract: observation option `hand_cap=12` with `hand_refs`, the
`V31Policy` entity actor-critic, trainer and evaluator wiring, checks, work split). Source plan:
`notes/decisions/v3/ADVICE.md` (Neon's plan, accepted as written by the owner; v3.1 at lines 67-69, 98-101, 114-115,
234, 254-259). Owner decisions: `notes/decisions/v3/decisions.md` (D-caps row; the 15 Dec rows on A2). A2's result:
`notes/decisions/v3/ablation_a2/readout.md`. v3.0 build contract: `notes/decisions/v3/build_plan.md` sections 2-3.
Code: `scripts/v3_policy.py`, `scripts/shop_head.py`, `scripts/slot_head.py`, `scripts/scored_menu.py`,
`native/crates/balatro_native/src/table.rs` (combo budget and table order), `scripts/compat_env.py` (Python twin).

## Questions

1. **Scope.** Is this the v3.1 the plan calls for? Is leaving out two-step Tarot targeting right (A2: 0.18 Arcana
   packs, 0.08 Tarots used per game)? Is anything in the plan unnecessary for the first v3.1 run?
2. **Observation contract (section 2).** Is `hand_refs` (436, 6), rows for the first 436 action indices only, correct
   given the table order and the 218 combo budget? Any hidden-information leak, parity trap, or a case where a
   play/discard sits at index 436 or above? Is the 12-card cap with an overflow counter enough?
3. **Policy contract (section 3).** Will this network plausibly match or beat A2's V3Policy at 30M steps with A2's
   hyperparameters (lr 3e-4 to 3e-5, ent 0.03 to 0.005, n_epochs 5, batch 2048), or is there a design choice likely to
   make it learn slower (e.g. replacing the index term on hand slots, separate encoders, widths, no LayerNorm inside
   the encoders, pooling choice)? Is the menu bias kept correctly? Is anything missing that A2's actor had?
4. **Ablation B.** With A2 as the twin (same seeds, deal streams, schedules), what confounds remain, and does the
   comparison need anything else recorded?
5. **Checks (section 5).** Anything missing that would let a wrong network or a parity bug through to a 30-hour run?

## Answer format

- One line per question: your verdict.
- Blockers, each with file:line, the failure it causes, and the fix.
- Other findings (at most five).
- A score out of 10 for "build this as written", and what would raise it.
