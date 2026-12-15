# Council brief, v3.1 step 2: the code (15 Dec 2026)

Council (owner, 15 Dec): GPT-6.3 Astra and Gemini 4 Neon, one delegate each, read-only review. Repository: the
worktree you were started in, branch `v3.1-build`. Review the diff `git diff 3b928da6..HEAD` (the plan commit to now;
`git log --oneline 3b928da6..HEAD`). A speed smoke (`smoke_v31_*` runs under `runs/`) may be running on the Mac while you
read; do not stop it, and keep to 2 cores.

## Your limits

- Read-only. Do not edit, create, commit or delete any file in the repository, under `~/personal_projects/balatro_rl`
  or under `jobs/`. Do not start training, evaluation, launchd jobs or `maturin`. You may run existing pytest files
  with `.venvs/py-v31/bin/python -m pytest -q -p no:cacheprovider <files>` and small read-only Python, at most 2 cores.
- Answer as your final message in Markdown. The coordinator saves it as
  `notes/decisions/advisor/v3_31_code_<model>.md`.
- Report **blockers first**: a problem that would waste a 24-33 hour training run, make v3.1 vs A2 untrustworthy, leak
  hidden information, break route parity, or break resume / evaluation. Then other findings, at most five, ranked. No
  style notes. Say what you checked and what you could not.

## What to review

- The contract: `notes/decisions/v3/v31/build_plan.md` (amendments 1-3: hand cap 32 with sentinel 33; amendment 2's
  policy changes), `hypothesis.md`, `notes/decisions/v3/decisions.md` (15 Dec rows), step 1's answers
  `notes/decisions/advisor/v3_31_plan_{astra,neon}.md` and `council.md` (what was adopted).
- Native and both env routes: `native/crates/balatro_native/src/{types,env,table,native,public,py,py_vec}.rs`,
  `scripts/{v3_shapes,public_view,hand_features,compat_env,native_env,native_vec_env,evaluate,balatro_wrappers}.py`.
- Policy: `scripts/v31_policy.py` (against `scripts/v3_policy.py`, `shop_head.py`, `slot_head.py`, `scored_menu.py`).
- Trainer and evaluator: `scripts/train_ppo_baseline.py` (`--policy v31`, `--hand-cap`, manifest, resume checks,
  `check_effective_v3`, `GATE_TOTAL_KEYS`), `scripts/v3_eval.py`.
- Tests: `tests/test_v31_*.py`, `tests/v31_obs.py`, and the changed `tests/test_v3_*.py`.
- Launch scripts: `notes/decisions/v3/v31/{env.sh,supervisor_v31.sh,guard_v31.sh,install_run.sh,gate_a6.sh,hb.sh,
  rss_sampler.sh,prelaunch_check.sh,dryrun.sh}` (A2's, adapted for one continuous run with no stop time; A2's
  originals in `notes/decisions/v3/ablation_a2/`).
- Results so far: `notes/decisions/v3/v31/launch_log.tsv` (integration tests, golden, regression).

## Questions

1. **Correctness:** does `hand_refs` match the action table on both routes for every hand size, including the
   subsampled 9+-card tables and the 33 sentinel? Any way `hand_cap=8` differs from obs v3?
2. **Policy:** does V31Policy score each action from what it does (hand rows from `hand_refs`, shop rows from
   `shop_refs`, the rest by index), with the menu bias intact, no hidden information, no NaN path, and no
   actor/critic gradient leak? Does it save, load and resume exactly like V3Policy?
3. **Trainer / evaluator / provenance:** can a v31 run be resumed, evaluated and recorded with its `hand_cap` without
   a silent mismatch? Is anything A2's twin comparison needs missing from the manifest or the evaluator output?
4. **Launch scripts:** will the supervisor start three copies now, resume a dead copy from a verified checkpoint,
   never stop on a schedule, stop everything on a guard rule, and run the evaluation and curves at the end?

## Answer format

- One line per question: your verdict.
- Blockers, each with file:line, the failure it causes, and the fix.
- Other findings (at most five).
- A score out of 10 for "launch once the speed smoke passes", and what would raise it.
