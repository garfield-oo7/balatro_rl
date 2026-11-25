# Phase 2 launch wiring brief: the production driver for the frozen stage 2a

**Goal.** Stage 2a was frozen at code commit `cbbffa198` (campaign-log freeze row, 25 Nov 2026). Build the thin
production driver that the coordinator runs on a host, to go from the pinned Phase 1 inputs to a scoring launch. The
frozen modules already do the work. This step only wires them together.

## Steps the driver must cover

1. **`record`.** Write the campaign record that `round32_p2_loaders.Pins` reads, for one host. It holds:
   - pins for `phase1_result` (`notes/decisions/rust_port/round32/results/phase1_result_v2.json.gz`), `sample`
     (`lists/sample.tsv`), `coverage`, `gate` (`facts/phase2_gate/replay_gate_verdict.json`, verdict PASS), and
     `capture_index` (the accepted Phase 1 capture index of the OUT);
   - the one host ledger path;
   - the output paths.

   Each pin is `{path, sha256, bytes}`, made from the bytes on that host. Find out from `round32_check`,
   `round32_capture` and the Phase 1 dispatcher which files are the accepted coverage and capture index of an OUT. Read
   the code and the Phase 1 build reports. Do not guess.

   Before writing the record, the driver checks the Phase 1 result's digest against the roster
   (`6420081d...cef2`, `round32/phase2_roster.md`). It also checks the gate verdict's sha256 against the committed
   copy (`cfb3311e...f054`).
2. **`units`.** Call `round32_p2_units.write_units` with `docs_of(pins)` and `units_of(pins, gate)` at the full caps.
   This runs `prepare` on every full-cap anchor. It writes UNITS and a prepare summary: counts of ok and refused
   anchors by reason and by rule. No outcomes exist at this step.
3. **`timing`.** Print the exact `round32_p2_dispatch.py timing` command line for this host. Use `--campaign`, a
   worker count from `scripts/machine.py`, and the disk cap. Also print the pmset check that comes before it.
4. **`dlog`.** Call `write_dlog` from the receipt and the pinned ledger, with the frozen frames.
5. **`run`.** Print the run-mode command line.

## The two machines

- The Phase 1 OUT is on Linux at `~/personal_projects/balatro_rl/runs/round32_phase1/phase1_mac`. It came from the
  Mac, where the original is likely still at the same relative path under `/Users/garfield007/...`.
- The record holds absolute paths, so each host gets its own record. The pins' sha256 values must agree across hosts.
  Add a `compare` step that checks two records' pins match by name and sha256.

## Rules

- **Frozen code.** Do not edit any frozen stage 2a script (`round32_p2_arms`, `round32_p2_policy`, `round32_p2_dispatch`,
  `round32_p2_units`, `round32_p2_dlog`, `round32_p2_loaders`), stage 1, the allocator, or Phase 1 files. If wiring
  needs a change to frozen code, stop and report it.
- **Where the driver lives.** Write it as `scripts/round32_p2_campaign.py`, with tests in
  `tests/test_round32_p2_campaign.py` on synthetic files only.
- **Real data.** You may read the real Phase 1 OUT's file list and sizes under `runs/round32_phase1/phase1_mac`, to
  learn its layout. Do not run `units`, `timing` or `run` on real data; the coordinator does that.
- **No outcomes.** Compute no Phase 2 outcome.
- **Machine.** Linux, at most 4 cores. No `/tmp`: put `--basetemp` and `TMPDIR` under `jobs/round32_p2_wiring/`. Use
  Python at `~/.cache/jdvenvs/py-rust023/bin/python`.
- **Git.** Commit only your own files, with `git commit -- <paths>`. The worktree is shared. Do not push.

## Report

Write `round32/p2_launch_runbook.md`. It is the exact sequence of commands for the coordinator on Linux and on the Mac,
with the expected checks at each step, and it lists:
- the files each pin names;
- every judgment call;
- the test counts.
