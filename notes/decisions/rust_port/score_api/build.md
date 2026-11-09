# Score API: build report (in progress, 9 Nov 2026)

Opus 5.5 build thread on `jackdaw-score-api`. This file grows as the gates finish; the final version replaces it.

## Provenance of the control wheel and `py-rust023-local` (owner question, via the coordinator, 13:20 SGT)

`py-rust023-local` is the toolchain control of plan 4.1: an **unpatched** local build of jackdaw v0.2.3, to show that
this box's toolchain builds the same engine as the official (PGO) wheel before the patch is measured.

- Wheel: `~/.cache/jdrust/wheel023_local_control/jackdaw-0.2.3-cp312-abi3-linux_x86_64.whl`,
  sha256 `c883f1ab4aa92c4143aadac3d735cf23d1101c9dcf83a52076cfd118bfc5207b`, written 12:38:19 SGT.
- Built from `~/personal_projects/jackdaw-wt/score-api-023`, `CARGO_BUILD_JOBS=1 taskset -c 7 maturin build --release
  --compatibility linux` (maturin 1.16.0, rustc 1.98.1 from `rust-toolchain.toml`), log `build.log` beside the wheel.
- Venv: `~/.cache/jdvenvs/py-rust023-local`, Python 3.13.16, every package pinned to `py-rust023`'s `uv pip freeze`
  (`diff` empty), jackdaw installed `--no-deps` from that wheel.

Evidence that the tree was clean v0.2.3 when it was built (`git reflog --date=iso`, file times):

| SGT | Event |
|---|---|
| 12:24:53 | worktree `score-api-023` created, branch `score-api/v0.2.3` at `cb8bb1b` (= tag v0.2.3) |
| 12:34 | control build started |
| 12:38:19 | control wheel written |
| 12:44:52 | patch file `scoreapi_draft1.diff` written from the **other** worktree (`score-api-dev`), where all Rust edits were made; applied to `score-api-023` in the same command |
| 12:45:33 | commit `597d581` (the patch) on `score-api/v0.2.3` |
| 12:45:40 | commit `cb107f4` (the version label) |

Until 12:44:52 no file in `score-api-023` was edited: every edit before then was in `score-api-dev`. No `git status`
was saved at build time, so the timeline is the only direct record. **Rebuild check (done):** a clean rebuild of
detached v0.2.3 in the same worktree path with the same command (`~/.cache/jdrust/wheel023_local_rebuild/`, wheel
sha256 `e9db710972df0f68df315c22dfa7f3276e4d5267cf06755d3029c0da5e935c33`) has a different wheel hash only because RECORD and the SBOM differ; its engine binary
`jackdaw/_core.abi3.so` is byte-identical to the control's (sha256 `f9e92dbd630560bae9a1e8c0e8c17b22eb375dc4e1f7c26cb88db581b5907c50` in both).

The Linux recordings were stopped and the gates moved to the Mac (owner, evening of 9 Nov: the Linux box was
overloaded). The Linux recordings are not used as evidence; the gate results are in "Gates 4.1 and 4.2 on the Mac".

## CPU use (correction)

From 12:58 to 13:20 SGT this thread ran two recordings in parallel on CPUs 10 and 14, plus short jobs on 11 and 15.
I counted that as "two physical cores", but with Balatro.exe on about 4 cores the box went to load 9-10. From 13:20,
per the coordinator: one process at a time, `taskset -c 5`, `OMP_NUM_THREADS=1`, no builds during a recording; parallel
work only on the Mac.

## Gates 4.1 and 4.2 on the Mac (612cb85, 9 Nov, 18:03-18:26 SGT)

Four oracle recordings (`build/oracle_record.sh`, parts suite, t and c), all four at once on the Mac, one process each,
data from the checksum-verified oracle copy `~/jru/wt_sapi/data/jru`. Folders under `~/jru/wt_sapi/runs/`.

| Recording | Wheel (sha256) | Engine `_core.abi3.so` | Port checkout |
|---|---|---|---|
| reference: `mac_official_612cb85` | official v0.2.3 macOS release wheel `cded1ff536fd55edd5ef2499b4710f5123916c282f1970b669793437c17c4cd1` (venv `py-rust023`; same file as `~/.cache/jdrust/wheel023_mac/`, beside the official manylinux wheel `07d093d1…`) | `a952ccf3ee14f648a7a771e3dba579518224e501ef59b0d91d8b6b00fd35fc56` | 612cb85 |
| control: `mac_ctl_612cb85` | local unpatched v0.2.3 `bb0be6138ffaefaeb7db78bc29a39c2cfe547119392331f63dd07e8a4d1c5471` | `d6d52e250dabe960ce0d58069617eb6ad892eae774b1591bd43d87da6e3c1de2` | 612cb85 |
| 4.1: `mac_patched_head_612cb85` | local patched `3d259c23e2b47e9dd0010699b4dc83e3ea296696d75cbddb90639035f15d4fb0` (`0.2.3+scoreapi.597d581`) | `1daf75106262c651e88d4eacf842d02f86b79778b11e8a4071c24a61e16915c3` | 612cb85 (dict route only) |
| 4.2: `mac_patched_api_90b9564` | same patched wheel | same | 90b9564, `BALATRO_SCORE_ROUTE=auto` |

Linux wheels for the record: control `c883f1ab4aa92c4143aadac3d735cf23d1101c9dcf83a52076cfd118bfc5207b`, patched `134947b8e6d137544bed9765cfd5af3badd652cddce5c70d85e7d14260c34e83` (MANIFEST in
`~/.cache/jdrust/wheel023_scoreapi/`), official manylinux `07d093d1ec1669cf76fe2cc6966fb33e35671fc591f442737412ffd16f1025a8`.

Comparison with the reference (`build/oracle_compare.py`):

| Part | Control | 4.1 | 4.2 |
|---|---|---|---|
| suite: test results | 439 passed | 437 passed, 2 failed | 449 passed, 2 failed |
| suite: recorded calls (252,799 records) | byte-identical | byte-identical | same content: 219,492 keys, 0 only-in-one, 0 differing (records of the new `tests/test_rs_score_api.py` left out) |
| T: replay of the T tapes (36,252 records) | byte-identical | byte-identical | byte-identical |
| C: 6 configs x 300 games, seeds 761001-761300 (1,131,155 records) | byte-identical | byte-identical | byte-identical |
| T and C outputs (`t11_replay.json`, six `c_*.jsonl.gz`) | identical | identical | identical |

The 2 failures in 4.1 and 4.2 are the label tests classified before the run (`test_rs_scripts.py`: they expect the
version string `0.2.3` and read `0.2.3+scoreapi.597d581`). The 4.2 suite has 12 more tests, the new API tests, all
passed. Gates 4.1 (the patch changes nothing on the old route) and 4.2 (the API route gives the same answers) pass.

Wall times of the recordings (with the tap writing every call, so not a speed measurement): C's checkpoint-driven
`dm D` took 9:38 on the reference and 2:50 on 4.2, and the whole of T and C 13:55 against 5:02. The speed gate (A5)
is measured separately, without the tap.

## Later opportunity (not built): Stage 3's lookahead and shop boards

Stage 3 builds on the current `rust_score` route (`stage3.md` decision 2). Its lookahead makes about 3,700 board builds
per decision (`stage3/facts.md` section 8, on `jackdaw-rust-upgrade`), so it is the largest user the API could serve.
Its shop boards go through `Game.from_dict`, outside this API: the scope is Stage 2's menus (owner answer 5), and a
`set_area` or shop-board primitive is a later decision. Nothing here is built for it. When Stage 2b lands it re-gates
Stage 3's recorded A and T outputs on the new route (plan addendum 2).

## Seeds

This thread: game seeds 780001-789999 only. The seed checks (`build/check_seeds_sapi.py` on data files; `check_seed`
in `bench_driver.py`, `bench_speed_sapi.py`, `precheck_layer1.py`) refuse the panel 100000-100299, the pilot
200000-200029 and Stage 3's block 790001-799999. The oracle replays Stage 2's own inputs (C's 761001-761300, the 2.1-2.3
states, the T tapes); those are passed as `--reuse` ranges, never new games.
