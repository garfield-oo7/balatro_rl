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
