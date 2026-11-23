# Round 30 A2 build report: the Stage A pause correction in `round30_check.py stage-a` (23 Nov 2026)

Goal: `stage-a` subtracts the logged battery pause P from the 12 spanning Stage A treatment timings before it computes
the sizing record, as `amendment_A2.md` A2.1 (a)-(g) and A2.2 state. Built by an Opus 5.5 high child under pstack
poteto-mode on branch `t3/round30-a2-timing`, from round30 `6fa947856` (ae9979ebe + one log row). It used synthetic
checkpoint lines and the two committed launcher files only. It read no Stage A out under `jobs/round30/` and did not run
`stage-a` on real data.

## What changed

`scripts/round30_check.py` only (plus its tests):
- `:1285-1292` constants: the two pinned sha256 values, the three job names, the 12 spanning (copy, deal) keys, 533.
- `:1295` `a2_pinned`: a file's bytes must match both its `--*-sha256` flag and A2's pin.
- `:1311` `a2_pause`: A2.1 (a) and (e). P is the treatment row's 4th field. Skip and rerun pauses must be 0. The status
  file must hold exactly one `PAUSED stageA_treatment` line and one `RESUMED stageA_treatment` line, and no other
  pause line. The pair must lie strictly inside the treatment start-end, P apart within 2 s. The active wall (last end
  - first start - paused total) must equal `--wall-seconds`, and `--active-hours` must equal it in hours to 4
  decimals.
- `:1354` `a2_lines_over`: every checkpoint line over P, with its part file name (reads `.jsonl` and `.jsonl.gz`).
- `:1368` `a2_correct`: A2.1 (b)-(d).
  - All 533 treatment timings must be present, positive and finite.
  - The lines over P must be exactly the 12 keys, one per part file, and each must equal its checked timing.
  - Skip and rerun must have no line over P.
  - Every other game must be under P / 2.
  - Each `seconds - P` must be positive, finite and within the other 521 games' range, and the 12 must sum to at most
    12 × (P + 1).
  - It returns the corrected timings (the other games, skip and rerun stay raw) and the (f) log.
- `cmd_stage_a`:
  - `:1414` runs `a2_pause` before any input is read.
  - `:1435` runs `a2_correct` right after the three samples' timings are read. That is before `status_of` and before
    either `write_doc`, so any A2 failure is `Refused` (rc 2) and leaves no readout or sizing file.
  - The corrected timings then feed `measures_a`: the 7.4 quantiles, and the summed seconds of the wall factor at the
    active wall. They also feed `inp["t"]`.
- `:1466`, `:1502`: the readout and the sizing record each carry one new key, `pause_correction`. It holds both
  sha256 values, P, `paused_at` and `resumed_at`, the treatment run, `raw_wall` and `active_wall`, and the 12 keys
  with raw and corrected seconds. It also holds `t_raw`, `t_corrected`, both summed-seconds totals, `wall_factor_raw`
  (raw wall, raw seconds) and `wall_factor_corrected`, and `f`.
- `:1485-1487`: `raw_t_disclosure`, which reruns `classify` with only `t` set to the raw mean. It logs T, the region
  and the reason, with `governs: false`. The corrected inputs govern.
- `:2139-2140` argparse and the docstring usage line: four new required flags.

`inputs` keeps its shape. `cmd_sizing`, `round30_schedule` and `rust_shop_panel` read nothing new.

## The stage-a command line

```
round30_check.py stage-a --treatment OUT [..] --skip OUT [..] --rerun OUT [..] --build-head d75ca286b... \
    --out READOUT.json --sizing-out SIZING.json --wall-seconds 6610 --active-hours 1.8361 --smoke-receipt FILE \
    --timing stageA_timing.txt --timing-sha256 ce3f6ff897310af37219b4a26a751b451050f359bf4926973e847f319e6d15f9 \
    --status stageA_status.txt --status-sha256 bdbd75c255c58a6c6dc8519f05c23c0373dae48a25d5e0d760ad472df4651050 \
    [--archive DIR]
```

## Tests

`tests/test_round30_check.py`, commit `4174e13dc` first (failing first: all 8 A2 and stage-a tests failed at the base
checker, `8 failed`):
- `test_a2_pause_record_from_the_committed_launcher_files`: P 5764, walls 12374 / 6610, the pause epochs.
- `test_a2_pause_record_refusals` covers each of these, and each is Refused naming its check:
  - the raw wall 12374, and wrong active hours;
  - a wrong `--timing-sha256` or `--status-sha256`, and a pinned file whose bytes were edited;
  - two pause pairs, a skip pause line, no RESUMED line, a resume 5 s late;
  - a pause outside the run, a non-zero skip pause, a non-zero rerun pause, a missing row.
- `test_a2_clean_correction_replaces_exactly_the_twelve_spanning_timings` (synthetic lines, one part gzipped): only
  the 12 change. Raw and corrected `t`, the totals and both wall factors are checked.
- `test_a2_spanning_set_and_bounds_refusals` covers each of these:
  - a key outside the 12 over P;
  - two spanning games in one part;
  - raw = P (a non-positive correction, which is not over P, so (b));
  - a skip line over P;
  - a game between P/2 and P;
  - a correction above or below the range;
  - 532 of 533 timings;
  - a line that differs from its checked timing.
- `test_a2_stage_a_logs_raw_and_corrected_timing_and_prices_the_corrected` (CLI, archive world, synthetic lines):
  - the record and readout carry the same `pause_correction`;
  - `inputs.t` equals the corrected `t`;
  - the quantiles and the wall factor use the corrected seconds;
  - the disclosure line is present.
- `test_a2_stage_a_refuses_before_writing_anything` (CLI): an outside key over P, and `--wall-seconds 12374`, each give
  rc 2 with neither file written.
- The two existing stage-a tests now pass the A2 flags with 6610 / 1.8361, and their treatment lines carry the 12
  spanning games at P + 100 s, each in its own part. `t` stays 100 s.

Results at the final checker (`9c8edc089`), with `nice -n 10`, serial, and `--basetemp` under /dev/shm:
- The A2 and stage-a subset (`-k "a2 or stage_a"`): `8 passed` (342 s).
- The full `tests/test_round30_check.py tests/test_round30.py tests/test_ao_rule.py`: `1 failed, 104 passed, 4
  skipped` (424 s).
  - The one failure is `test_round30.py::test_worker_checks_admission_before_reset_and_before_cached_rows`. It needs
    `runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s1/manifest.json`, which this worktree lacks (models are git-ignored).
  - It fails the same way with the base checker from ae9979ebe swapped in (`1 failed in 1.26s`), so it predates this
    change.

## Behaviour notes

- **A duplicate or missing treatment timing now gives Refused (rc 2), not INVALID EVIDENCE (rc 1).** A2.1 (c) lists
  "all 533 treatment timings present, positive and finite" among the A2 checks, and (g) makes every such failure a
  Refused before any file is written. This follows A2 literally, and it is the direction that does not spend the
  run-once. Skip and rerun timing failures stay INVALID, as frozen. The existing `dup` case was updated, and a skip
  duplicate case was added that still gives INVALID. The flip covers every way the treatment timings can fall short
  of exactly the 533, and each of these used to be INVALID through the `complete` gate:
  - a duplicate or missing checkpoint line;
  - a line that does not match its checked game;
  - a game missing from the merged results;
  - a non-positive or non-finite `seconds`.

  This needs the council's and the Sol reviewer's acceptance against "gates stay as frozen".
- **`raw_t_disclosure` can hold `T: null`.** When `classify` with the raw `t` stops early (N_sized above 2,440, or a
  block short of screen deals) or returns `pending`, it computes no T. The record then holds `T: null` with the region
  and the reason. That is the disclosure itself, not a missing (f) field.
- **Nothing downstream checks the sizing record's key set.** `passed_sizing` calls `rust_shop_panel.round30_n_off`,
  which reads fields with `.get`. `cmd_sizing` copies the pending record whole. The new `pause_correction` key changes
  no downstream check.
- **The (c) sum bound is implemented as A2 writes it:** the 12 corrected values sum to at most 12 × (P + 1). The Opus
  seat's text bounded the sum of *all* corrected treatment seconds by W × (end - start - P), also 69,180. It was not
  added. With every corrected value inside the other games' range and that range under P / 2, A2's bound cannot fail
  on its own, so no test isolates it.
- The status file's RESUMED line reads `RESUMED stageA_treatment: Now drawing ...`. The job token's trailing colon is
  stripped.

## Integrity

- `git diff ae9979ebe -- native/`: empty (0 lines).
- The V2_SOURCES files (`scripts/public_view.py` lists them), `rust_shop_panel.py`, `rust_scripted_shop.py` and
  `dc_rule.py`: no diff against ae9979ebe.
- obs v2 digest: `7d6e2895`.
- A fresh Sol code review (A2.2) is the parent thread's step and was not run here.

## Fix round 1 (fresh Sol code review r1, CODE: NEEDS FIXES)

The review is `notes/decisions/rust_port/advisor/round30_a2_code_review_sol_r1.md`, copied into this branch. This
round fixes its two blocking items and its two should-fix items. The work used synthetic checkpoint lines and the two
committed launcher files only. It read no Stage A out under `jobs/round30/` and did not run `stage-a` on real data.
The failing tests went in first (`0888a9bda`), then the checker fix (`7c55c87cb`).

### Blocking 1: the frozen verdict comes first

`cmd_stage_a` now runs in three steps:
1. **Preflight** (`scripts/round30_check.py:1414-1420`). The output paths must not exist. `stage_a_inputs` checks the
   wall and hours inputs, and `a2_pause` checks the pins, the pause record and the wall. The smoke receipt is checked
   too. Any failure is `Refused` (rc 2), and neither output file is written.
2. **Frozen gates**, unchanged. `sample_timings` still adds every treatment timing failure to `complete`, and the gate
   verdict comes from `status_of`. On any gate failure, the checker writes the usual diagnostic readout and returns
   INVALID EVIDENCE (rc 1) (`:1470-1473`). That readout has no `pause_correction` key, and `a2_correct` does not run.
   This covers a missing, duplicate, mismatched, extra, non-positive or non-finite treatment timing, including a
   failure that would also fail an A2 check.
3. **A2 checks, on frozen PASS only** (`:1474`). `a2_correct` runs before either `write_doc`. It checks the 533
   invariant, the 12 spanning keys, one part per key, the skip and rerun lines over P, and the correction bounds. Any
   discrepancy is `Refused` (rc 2), and neither output file is written. The measures, stop rules and sizing follow only
   after `a2_correct` returns.

No frozen gate reads the treatment timings except the completeness gate. The rerun ratio reads the rerun timings, which
A2 never corrects. So moving `a2_correct` after the verdict changes no gate input.

This reverses the earlier behaviour note: a duplicate or missing treatment timing is INVALID EVIDENCE again, as frozen.
It also replaces the `cmd_stage_a` bullet under "What changed". `a2_correct` no longer runs before `status_of`; it runs after the
frozen PASS.

Tests (`tests/test_round30_check.py`):
- `:921` `test_stage_a_timing_gate_before_sizing`: the frozen duplicate-treatment case is back to rc 1 with an INVALID
  readout and no sizing record.
- `:1126` `test_a2_frozen_treatment_timing_gate_decides_before_the_correction` (new, CLI): each of these is rc 1, an
  INVALID readout with `complete` failures and no `pause_correction`, and no sizing record:
  - a duplicate treatment line;
  - a missing treatment line;
  - a line that is not the checked game;
  - an extra line over P for a game outside the list;
  - zero seconds;
  - infinite seconds.

  Before the fix, the first case already failed (rc 2, `REFUSED: A2 (c): 532 positive finite treatment timings ...`).
- `test_a2_stage_a_refuses_before_writing_anything` is kept. On clean evidence, a 13th key over P and
  `--wall-seconds 12374` each still give rc 2 with neither file written.

### Blocking 2: active hours at the launcher's precision

`a2_pause` (`:1348-1354`) formats the derived active wall / 3600 with `.4f`. That matches the launcher's
`printf "%.4f"` (`stageA.sh:66`). It refuses a `--active-hours` whose `.4f` form differs. The `--wall-seconds` check
stays exact. `a2_pause` returns `active_hours`, the logged value from the pinned wall (1.8361), and `cmd_stage_a` uses
that value from `:1419` on. So S3 (`active > S3_HOURS`), the readout's `stop_rules.S3.active_hours`, the sizing record's
`active_hours` and `pause_correction.active_hours` all carry 1.8361, whatever float within the logged precision was
supplied.

Tests:
- `test_a2_pause_record_refusals` (`:975`): `1.83616` is refused with `A2 (e)`. It logs as 1.8362, and before the fix
  it passed.
- `test_a2_pause_record_from_the_committed_launcher_files`: `1.8361` and `1.83606` are both accepted, and both give
  `active_hours` 1.8361. Before the fix, `1.83606` was refused.
- `test_a2_stage_a_logs_raw_and_corrected_timing_and_prices_the_corrected` (CLI): this run passes `--active-hours
  1.83606`. It checks that the sizing record and the readout's S3 both hold 1.8361.

### Should-fix

- **Disclosure test** (`:1117-1120`). The test now checks that the corrected classification's `T` equals
  `hours(N_sized, M, inputs)`. It also checks that the disclosure's `T` equals `hours(N_sized, M, inputs with only t
  set to t_raw)` and is greater than the corrected `T`. `M` must be non-null, so this test cannot pass on a `T: null`
  disclosure.
- **The full run SHA for `--build-head`.** The smoke receipt stores `build_head`
  `d75ca286bc3dd9e51b9c45524028dd91b26a05ed` (`round30/smoke/smoke.receipt.json:6`). `smoke_receipt_sha256` compares
  that value exactly, so `--build-head d75ca286b` is refused. The command line below uses the full SHA, which flows
  into the readout and the sizing record. Stage B's `--round30-head` must use the same full SHA.

### The stage-a command line

```
round30_check.py stage-a --treatment OUT [..] --skip OUT [..] --rerun OUT [..] \
    --build-head d75ca286bc3dd9e51b9c45524028dd91b26a05ed \
    --out READOUT.json --sizing-out SIZING.json --wall-seconds 6610 --active-hours 1.8361 --smoke-receipt FILE \
    --timing stageA_timing.txt --timing-sha256 ce3f6ff897310af37219b4a26a751b451050f359bf4926973e847f319e6d15f9 \
    --status stageA_status.txt --status-sha256 bdbd75c255c58a6c6dc8519f05c23c0373dae48a25d5e0d760ad472df4651050 \
    [--archive DIR]
```

### Test results at `7c55c87cb`

All runs were serial, under `nice -n 10`, with `--basetemp` and `TMPDIR` under `/dev/shm`, using
`~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q`.
- Failing first, at `0888a9bda` with the old checker (`-k "test_a2 or test_stage_a_timing_gate"`): `5 failed, 3
  passed`. The failures were the restored dup case (rc 2), the missing `active_hours`, `1.83616` not refused, `1.83606`
  refused, and the new frozen-order test (rc 2).
- After the fix (`-k "test_a2 or test_stage_a"`): `9 passed, 54 deselected` (608 s).
- The full `tests/test_round30_check.py tests/test_round30.py tests/test_ao_rule.py`: `1 failed, 105 passed, 4
  skipped` (541 s). The earlier run had 104 passed; the extra pass is the new frozen-order test. The one failure is
  again `test_round30.py::test_worker_checks_admission_before_reset_and_before_cached_rows`. It fails because this
  worktree has no `runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s1/manifest.json` (models are git-ignored). The base
  has the same failure (see Tests above).

### Integrity

- `git diff ae9979ebe -- native/ scripts/rust_shop_panel.py scripts/rust_scripted_shop.py scripts/dc_rule.py`: 0
  lines. The files changed against ae9979ebe are `scripts/round30_check.py`, `tests/test_round30_check.py` and notes
  only. No V2_SOURCES file is among them.
- obs v2 digest (`public_view.digest()`): `7d6e2895`.
