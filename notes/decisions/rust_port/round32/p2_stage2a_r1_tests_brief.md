# Stage 2a r1 tests-only brief: turn Sol r1 into red tests

**Input.**
- Sol code review r1: `notes/decisions/advisor/round32_p2s2a_code_review_sol_r1.md`. Its verdict is FIX on both
  stages.
- Probes: `notes/decisions/rust_port/round32/facts/p2s2a_cr_sol1/probe.py` and `probe.out`. 23 probes are red and
  `worker_process_identity` passes.
- Review head: `1a944552b`.

**Pre-declared route** (`round32/process_note_review_rounds.md`): a tests-only child turns the review into tests,
red first. A fix child then makes them green without editing them.

## What to write

1. `tests/test_round32_p2_stage2a_r1.py`: one test per red probe, A1-A5 and D1-D7, named after the probe.
   - Each test asserts the review's **required behaviour** as a property, not the probe's one example.
   - Where cheap, add a second member that varies the example. For instance, A2 covers a free action, a known
     positive debit above cash, and an unknown price. D5 covers each D boundary at exact equality.
   - Quote the review's required-behaviour sentence in each docstring.
   - Keep each probe's synthetic setup; import from the probe file only if that is the simplest route.
2. `tests/test_round32_p2_writers.py`: the review's "Writer acceptance properties", for the two writers not yet
   built. A synthetic Phase 1 result and synthetic accepted capture documents stand in for the real ones.
   - Full-cap manifest: `scripts/round32_p2_units.py`, `write_units(phase1_result, out, ...) -> UNITS`.
   - D log: `scripts/round32_p2_dlog.py`, `write_dlog(receipt, ledger, allocation, ...) -> DLOG`.
   - Define the interface in the file's header docstring. That header binds the builder. Fit it to the existing
     `build_units` loader callables and `choose_D` in `scripts/round32_p2_dispatch.py`.
   - Cover every bullet: the full-cap manifest, M2 provenance, scorability and timing selection, descriptor privacy,
     and the D log and scoring manifest.
3. **Storage** (coordinator ruling under the review's "Stored output and disk" section, no amendment):
   - Unit files are gzipped JSON.
   - Every draw keeps its full pair record: the unit join, bank and draw identity, pair and cell dispositions with
     reasons, each arm's reach-and-clear per cell, Mr. Bones saves by cell, the face-down and both refusal flags per
     arm, and the exit cash or its difference.
   - Full action traces (ordered actions, fields, start and step hashes) are stored only for draws 0-3 in each bank.
     This sample is fixed and does not depend on outcomes.
   - Resume validation and the reader agree on the format.
   - Before launch and at each publish, the dispatcher checks the cumulative output size against a `--disk-cap-bytes`
     limit and refuses to publish past it.
   - Test that the pair records are complete for every draw and that traces exist only in the sample.

## Rules

- Red now, and red for the right reason. Run each test once at `1a944552b`'s code and record the failure line.
- Do not edit `scripts/` or any existing test.
- If a required behaviour needs a reading the review and the frozen texts do not settle, list it as "reading needed",
  with options. Leave it out or mark it xfail.
- Synthetic and Round 24 development inputs only. Never open `runs/round32_phase1/` or `runs/round32_phase2/`. Never
  run an arm, rebuild or dispatcher on a Phase 1 state.
- Linux, at most 4 cores. Do not use `/tmp`; use `--basetemp` under `jobs/round32_p2_stage2a_r1_tests/`. Python:
  `~/.cache/jdvenvs/py-rust023/bin/python`.
- Commit only your files, with `git commit -- <paths>`. The worktree is shared.

**Report:** the commit, the test count per file, a map from each finding and writer bullet to its tests, each test's
red reason, and the "reading needed" list.
