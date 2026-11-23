# Round 30 build brief (v2, after amendment A1): the DC arm, its Python reroll route, routes, checker and tests

Goal: build everything the frozen Round 30 plan needs before its code review and smoke, on a branch the thread merges.
The plan is `notes/decisions/rust_port/round30_plan.md` v4 (FROZEN, sha256
8484b832378d457716ec7322639f768cb6d87efd602bf3011dd0f0c02a8f1280; check it before any work) **as amended by A1**
(`notes/decisions/rust_port/round30/amendment_A1.md`, IN EFFECT, sha256
33b514f40215eae2d527de1b35d28b71d3169955e15709ebf16146a46bf93ee7). A1 replaces plan section 4 and parts of 3.4, 3.5, 7.1
and 11; where they differ, A1 wins. The first build attempt stopped correctly (`round30/build_report.md`); its
prototype `round30/build_stop/proto_reroll.py` is a starting point, not reviewed code. Follow the plan and A1 exactly. A
deviation, an ambiguity you cannot resolve from the plan's text, or a plan rule the code cannot meet is a stop and a
report to the thread, never a quiet change.

## Before any edit
- Work under pstack poteto-mode: find the pstack root (`installPath` of `pstack@cursor-plugins` in
  `~/.claude/plugins/installed_plugins.json`), read `<root>/docs/harness/claude-code.md`, then
  `<root>/skills/poteto-mode/SKILL.md`, and follow it. Do both reads before your first edit.
- Read the plan in full, then `round29_plan.md` sections 5-11 (the template; Round 29's code is the pattern for routes,
  admission, receipts, lists, finalization and the checker: `scripts/rust_shop_panel.py` Round 29 route,
  `scripts/rust_scripted_shop.py` :395-460, `scripts/round29_check.py`, `scripts/finalize_panel.py`).
- Confirm no `native/` or `V2_SOURCES` change has entered your base: `git diff f6b0baa46 HEAD -- native/ scripts/` shows
  no change to `native/` or any `V2_SOURCES` file, and `public_view.digest()` is 7d6e2895... (A1.1, D1). If not, stop.

## Setup
- Your worktree is the one T3 made for you (branch from round30's frozen head). Commit and push your branch only. The
  thread merges. Never touch the home checkout `/home/lostcase/personal_projects/balatro_rl` except to read `archive/`.
- Python: `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`. jackdaw source for citations:
  `/home/lostcase/personal_projects/jackdaw-wt/score-api-023`. Do not edit or rebuild `native/` (A1). CPU jobs with `nice -n 10`, at most 6 cores. Linux only: no Mac
  jobs, no agent games beyond unit-test fixtures and short checks on spent deals 980000-980999 and probe deal 988006.
  **Never play any game on 983000-985999 or 953000-955999.**

## Work (plan section 11 is the list; each item ends in a test)
1. The scripted-only RerollBoss route as a Python step in `scripts/dc_rule.py` (A1.1, A1.4, A1.9, A1.10): the
   pre-check (predicate first, then the engine flag), the temporary table entry, the AOV-style cap exemption, the loop
   accounting, the `finally` cleanup, and the network's next decision on the returned observation. Tests D1-D7b. No
   change to `native/`, `obs_compat.py`, `blind_recorder.py`, `crash_capture.py` or any `V2_SOURCES` file; no clean-clone
   regression (A1.1).
2. `scripts/dc_rule.py`: the one purchase predicate (3.1), the reroll (3.2), the Retcon mask (3.3), the hidden
   Director's Cut obs bit at the policy boundary and its isolated diagnostic (3.4, A1.3), logging and the per-game `dc` block (3.6).
3. `scripts/rust_scripted_shop.py`: ARMS entry `LHF2RR78DCAOa4` = `LHF2RR78AOa4`'s entry plus `dc=True`; the two hooks;
   3.5 accounting (AOV-style scripted steps, the row invariant in Sol r2 B1's text, `dc_steps` its own counter);
   `ROUND30_ARMS`, `ROUND30_ROUTE_ARMS`, `ROUND30_RESERVED = (983000, 985999)`, the held 953000-955999 (rejects all
   play until an amendment receipt), and the permission checks of section 10; control code path byte-identical.
4. `scripts/rust_shop_panel.py`: `--round30-production smoke|A|B|panel` routes, mutually exclusive with the other
   rounds' flags; head manifest, committed list hashes, per-worker arm/copy/deal checks, sizing-record and chunk
   receipts, the HELPS receipt for the panel; end summary on Round 30 routes prints counts and timing only.
5. `scripts/boss_list.py`: verified substitutions (section 6); the no-play boss list for 983000-985999.
6. `scripts/finalize_panel.py`: Round 30 list outputs (as Round 29's).
7. `scripts/round30_check.py`: the smoke, Stage A and Stage B gates (7.3, 8.3, 8.4), the 5.3 purchase gate and prefix
   comparison (both the live and the archive forms), list derivation for each chunk, the Stage A measures (7.4), the
   sizing record (7.6, exact M from the F1 list and hash rules), the readout (8.5-8.7), the panel check. Stage A and
   Stage B readouts are computed once; per-chunk commands report validity and counts only.
8. `tests/test_round30.py` with every case section 11 lists; `tests/test_ao_rule.py` scanning the new constants.
9. Committed inputs the smoke and Stage A need: `round30/stageA/pairs.tsv` (533 rows, recomputed by the checker from
   the archive and the F1 list), the smoke list and the Stage A rerun and skip lists by the plan's hash rules.

## Done when
- `notes/minimum_tests.md` items your change touches pass, plus `tests/test_round30.py` (D1-D7b and section 11's
  cases), `tests/test_ao_rule.py`, `tests/test_round29.py`, and the control golden-state check (A1.5).
- Baseline integrity holds (A1.5): no diff since `f6b0baa46` to `native/`, `lookahead_hand_rule.py`, `lhf_rule.py`,
  `rust_baselines.py`, `obs_compat.py`, `blind_recorder.py`, `crash_capture.py` or any `V2_SOURCES` file; the obs v2
  (7d6e2895...), RR78 and LHF digests equal the recorded ones; golden network states unchanged.
- A build report `notes/decisions/rust_port/round30/build_report.md` (replace the stop report; keep its history in a
  short "First attempt" section): what each plan item maps to (file:line), test
  results with counts, the integrity checks, anything deferred or deviating (each named, none silent).
- Branch committed and pushed. Final reply: branch, head SHA, tests passed/failed with counts, deviations or stops.

## Rules
- No training, no reward term, no panel or verdict game, nothing on 983000-985999 or 953000-955999.
- Joker reorder never drops: the DC arm sets `ao=True`; do not add any arm to `LEGACY_NO_REORDER_ARMS`. AO2 untouched.
- Delete nothing outside your own scratch and build folders.
