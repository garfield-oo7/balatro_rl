# Mac job 02: Stage 1 step 1 test data (9 Nov 2026)

Brief: `../../stage1/helper_brief_testdata.md`. Report and results: `../../stage1/testdata/report.md`.

- `run_tapes.sh`: step 1.1, P1 tapes, 8 processes (seed shards), 6 s per shard.
- `run_cases.sh`: steps 1.2 and 1.3, case builder (8 processes), the unchanged `stage0/vi/export_py.py`, the fixtures,
  then the Rust load check.

Scratch on the Mac: `~/jru/stage1_testdata/` (`code/` is an rsync copy of `notes/decisions/rust_port/` without
`deckvalue`, `readers`, `x` and `*/out`; `tapes/`, `cases/`, `logtxt/`). The Mac logs were copied to
`../../stage1/testdata/out/mac_*.txt`. Nothing was written outside `~/jru/` on the Mac.
