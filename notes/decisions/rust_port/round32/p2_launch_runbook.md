# Round 32 Phase 2 launch runbook

The exact command sequence for the coordinator, from the pinned Phase 1 inputs to a scoring launch, on Linux and on
the Mac. The driver is `scripts/round32_p2_campaign.py`; it only wires the frozen stage 2a modules (frozen at
`cbbffa198`). Brief: `round32/p2_launch_wiring_brief.md`. Tests: `tests/test_round32_p2_campaign.py`.

## Blocker: the shrink path refuses the committed gate file

**Read this first.** The frozen loader `round32_p2_loaders.units_of` reads a top-level `"verdict"` key from the pinned
gate file and refuses unless it equals the gate string. The committed replay-gate verdict
(`facts/phase2_gate/replay_gate_verdict.json`, sha256 `cfb3311e...f054`) is `round32_replay_gate`'s format:
`{"pass": true, "failures": [], "incomplete": [], ...}`. It has no `"verdict"` key.

What this breaks and what it does not:
- `record`, `units`, `timing` and `run` do not read the gate's content through the loaders. `Pins`, `write_units` and
  the dispatcher's `_campaign` check only its sha256 and size. These steps work.
- `dlog` calls `units_of` only when D needs a shrink, that is when the forecast at the full caps does not fit even at
  D = 32. Then `units_of` raises `PinError`. The driver catches it, writes nothing and reports `BLOCKER (frozen code)`.
  At the full caps `dlog` works.
- Reproduced on synthetic files: `test_dlog_shrink_is_blocked_by_the_gate_file_shape`. The contrast test
  `test_dlog_shrink_works_when_the_gate_pin_carries_a_verdict_key` shows that only the file's shape differs.

The driver pins the committed file as the brief says. It does not pin a driver-written verdict file instead, and it
does not change the loader: either is a ruling on frozen material. The coordinator rules before a launch that might
shrink. The two options are (a) amend `units_of` to read the replay gate's `pass` field, or (b) pin a reviewed
`{"verdict": "pass", ...}` file whose provenance names the committed verdict. The forecast at the full caps is known
only after timing, so this must be settled before `dlog` runs.

## What each pin names

Each pin is `{path, sha256, bytes}`, made from the bytes on that host by `record`.

| Pin | File | Check at `record` and at every later step |
|---|---|---|
| `phase1_result` | `notes/decisions/rust_port/round32/results/phase1_result_v2.json.gz` in the checkout | its `digest` field is `6420081d775c2f56f7c48e5c6e9b20594e3a63b29984d75501527aedc974cef2` (`phase2_roster.md`), and `round32_phase1.verify_result` recomputes it |
| `sample` | `notes/decisions/rust_port/round32/lists/sample.tsv` in the checkout | sha256 is the result's `inputs.lists.sample` (`42037e3a...`) |
| `coverage` | `<Phase 1 OUT>/ledger.jsonl` | sha256 is the result's `inputs.snapshot.ledger_sha256` (`9b9c4f47...`) |
| `gate` | `notes/decisions/rust_port/round32/facts/phase2_gate/replay_gate_verdict.json` in the checkout | sha256 `cfb3311e288e82508d8eb249c643f0e5335d07b962173d168f5b017407d0f054`, and `pass` is true with no failures and nothing incomplete |
| `capture_index` | `<DIR>/capture_index.json`, written by `record` | built from `round32_check.accepted_games(OUT)`; the accepted game count equals the result's `inputs.snapshot.games` (1655) |

Why these files:
- **Coverage.** `round32_check` (the "A dispatcher OUT" comment above `MODE_CELLS`) names each status "pass" row of the
  OUT's `ledger.jsonl` as the immutable acceptance record. It binds the line's sha256, each capture part's file and
  sha256, and the coverage receipt's file and sha256. `accepted_games` reads every accepted game through those rows,
  and the Phase 1 result's snapshot binds the ledger's sha256. The 1655 receipts under `coverage/` are bound through
  it. No other single coverage file exists in the OUT.
- **Capture index.** The OUT has no capture index file: `capture/{records,public,hidden}/` hold 1655 files each,
  and the acceptance rows are the index. `record` calls `accepted_games(OUT, "block")`, which re-verifies every
  accepted line, part and coverage receipt. It then writes one entry per game: the records, public and hidden parts,
  each with its absolute path, the acceptance row's sha256, and its size on disk (checked against the row's `bytes`).

Also in the record: `ledger` (the Phase 2 host ledger, default `<DIR>/ledger.jsonl`); `outputs` (the Phase 1 OUT plus
each `--prior-output`, for the disk inventory); `paths` (the driver's own files); `host`; `gate_verdict`;
`roster_digest`; `capture_index_content_sha256`; and `accepted_games`.

## Folders and interpreters

| | Linux | Mac |
|---|---|---|
| Checkout (`$REPO`) | the worktree or job copy holding the frozen code | `~/personal_projects/balatro_rl/jobs/round32_p2/run` (APFS clone of the pushed head) |
| Python (`$PY`) | `~/.cache/jdvenvs/py-rust023/bin/python` | `~/personal_projects/balatro_rl/.venvs/py-rust023/bin/python` (check it exists) |
| Phase 1 OUT (`$OUT`) | `~/personal_projects/balatro_rl/runs/round32_phase1/phase1_mac` | `~/personal_projects/balatro_rl/runs/round32_phase1/phase1_mac` (the original; the result's snapshot names `/Users/garfield007/...`) |
| Campaign folder (`$DIR`) | `~/personal_projects/balatro_rl/runs/round32_phase2/linux` | `~/personal_projects/balatro_rl/runs/round32_phase2/mac` |

**Not checked on a Mac.** Nothing in the Mac column was run on a Mac in this build: `$PY`, `$REPO`, `$OUT` and the
ssh launch line below are unverified. Check each path exists before step 1.

The committed Phase 1 result, sample list and gate verdict pass the driver's own provenance checks (checked on Linux
outside the tests: the result's digest is the roster's and `verify_result` recomputes it, the sample's sha256 is the
result's, and `gate_verdict` gives `pass`).

Run every step on one host with the same `$PY` from `$REPO`. The timing receipt binds `runtime()` (the jackdaw wheel,
the Python version and the interpreter path) and `implementation()` (the sha256 of every dispatcher-closure script).
`dlog` and `run` refuse if either has changed. The same holds for the host name, which `settings.json`, the receipt
and the D log all bind. Do not change `$REPO`'s scripts, the hostname or `$PY` between `timing` and the end of `run`.

## Sequence

Plan section 9 sets the Phase 2 cap at "6 Mac h" and marks Phase 2 on Linux as "not planned". So Linux runs `record`
and `compare`, and runs `units` if a cross-check is wanted. Timing and scoring run on the Mac.

### 1. Record (each host)

```bash
cd $REPO
$PY scripts/round32_p2_campaign.py record --dir $DIR --phase1-out $OUT [--prior-output FOLDER ...]
```

Expected output: one line per pin (name, sha256, bytes, path), then the capture index content digest with
`1655 games`, the ledger and the outputs. A refusal exits 2 with `refused:` and the reason. The record is written
once; a second `record` into the same `$DIR` refuses.

`--prior-output` is the coordinator's call: list each earlier output folder on that host that counts toward the
1 GB cumulative cap (plan 9). On Linux these are candidates: `runs/round32_phase1/identity_linux` and
`identity_linux2`. The Phase 1 OUT (about 426 MB on Linux) is always included.

### 2. Compare the two hosts' records (on Linux)

```bash
mkdir -p ~/personal_projects/balatro_rl/runs/round32_phase2/mac_record
rsync -av mac:personal_projects/balatro_rl/runs/round32_phase2/mac/campaign.json \
          mac:personal_projects/balatro_rl/runs/round32_phase2/mac/capture_index.json \
          ~/personal_projects/balatro_rl/runs/round32_phase2/mac_record/
$PY scripts/round32_p2_campaign.py compare $DIR/campaign.json \
    ~/personal_projects/balatro_rl/runs/round32_phase2/mac_record/campaign.json
```

Expected: `the two records pin the same artifacts`, exit 0. `phase1_result`, `sample`, `coverage` and `gate` must
match by sha256 and size. The capture index sha256 differs by host because it holds absolute paths. `compare` matches
its path-free content digest instead, recomputed from the index bytes (the copy beside the record, checked against
its pin).

### 3. Units (Mac; Linux optional)

```bash
$PY scripts/round32_p2_campaign.py units --dir $DIR
```

This runs `round32_p2_units.write_units` with `docs_of(pins)` at caps 600 and 600. That prepares every full-cap
anchor and checks the frozen roster (`check_roster`). Expected: a JSON summary with `work_units`, `ok`, `refused`,
`by_reason` (refusals only), `by_rule`, `units_sha256`, `units_file_sha256` and `units_bytes`. No outcome exists at this step. A
roster difference exits 2 with `does not reproduce the frozen roster`, and Phase 2 stops before timing. UNITS is
written once, because prepare draws a fresh routing token per unit. So the two hosts' `units_sha256` differ, and
that is expected.

### 4. Timing (Mac)

```bash
$PY scripts/round32_p2_campaign.py timing --dir $DIR [--workers W]
```

The first call fixes `settings.json`: workers (default `machine.recommended_workers()` now), the hard cap (default
21600 s, plan 9's 6 Mac hours) and the disk cap (default 1,000,000,000 bytes, `DISK_CAP`). Later calls must not
change them. Neither cap can be set above those values: plan 9 allows no cap rise without a reviewed amendment. The call prints three lines:
1. `# <machine.py summary>`;
2. `pmset -g batt   # must print: Now drawing from 'AC Power'` (on Linux: a note that no battery check applies);
3. the exact command, for example
   `$PY $REPO/scripts/round32_p2_dispatch.py timing --campaign $DIR/campaign.json --units $DIR/units.json
   --out $DIR/timing_1 --workers W --cap-seconds 21600.0 --disk-cap-bytes 1000000000`.

Run the pmset check (AGENTS.md power rule: on battery, ask the owner and start the 5-minute timer). Record the line in
the launch row. Then launch the printed command detached, as Phase 1 did (`round32_dispatch` Mac launcher:
`caffeinate -i -w` on the dispatcher), with an exit file and a wake. For example:

```bash
ssh mac "cd $REPO && nohup sh -c 'caffeinate -i <printed command> > $DIR/timing_1.log 2>&1; echo \$? > $DIR/timing_1.exit' >/dev/null 2>&1 &"
```

In this line `$REPO` and `$DIR` expand on Linux inside the double quotes, so set them to the Mac's paths first.
Arm a Monitor until-loop on `ssh mac test -f $DIR/timing_1.exit` before ending the turn. Expected:
`$DIR/timing_1/timing_receipt.json` with `"complete": true`, and `exit.json` with status `complete`. Another status
(`refused`, `shortfall`, `capped`, `failed`) is read from `exit.json` before anything else is done. A second `timing`
prints the next free `timing_<n>`, because the dispatcher refuses an OUT that already holds a receipt.

### 5. D log (Mac)

```bash
$PY scripts/round32_p2_campaign.py dlog --dir $DIR [--timing-out $DIR/timing_1]
```

By default the step reads the newest `timing_<n>` that holds a receipt. It calls `round32_p2_dlog.write_dlog` with the
receipt, the pinned host ledger, the frozen full-cap allocation of the pinned result and sample, UNITS, `units_of(pins,
gate)` and the settings. It writes `$DIR/dlog.json` and `$DIR/scoring_units.json`, and refuses if `dlog.json`
exists. Expected: a JSON with `D` (256, 128, 64 or 32), `loss_cap`, `clear_cap` (600 and 600 unless shrunk),
`work_units`, `forecast_seconds`, `shortfall` false, `remaining_cap_seconds`, `workers` and `host`. A timing shortfall
writes a shortfall D log and no scoring units; then there is no scoring launch. **If D needs a shrink, this step stops
with the BLOCKER above and writes nothing.**

### 6. Run (Mac)

```bash
$PY scripts/round32_p2_campaign.py run --dir $DIR
```

The step first checks the D log with `round32_p2_dispatch.verify_dlog` against the scoring units, the settings and the
pinned ledger. It refuses a shortfall. It prints `# the D log verifies`, the pmset line and the exact command:
`$PY $REPO/scripts/round32_p2_dispatch.py run --campaign $DIR/campaign.json --units $DIR/scoring_units.json --d-log
$DIR/dlog.json --out $DIR/run --workers W --cap-seconds 21600.0 --disk-cap-bytes 1000000000`. Run the pmset check,
then launch it detached with an exit file and a wake, as in step 4. A resume uses the same command. The dispatcher's
binding refuses a changed D log, units, settings or runtime.

## Judgment calls

1. **The gate pin and the shrink blocker** (above). The driver pins the committed file and derives the gate string
   `"pass"` from its `pass`, `failures` and `incomplete` fields. It wires only PASS: Sol r2 says the fail and
   incomplete branches need an amendment.
2. **Coverage is the OUT's `ledger.jsonl`.** `round32_check` names it the acceptance record that binds every coverage
   receipt, and the Phase 1 result binds its sha256.
3. **The capture index is derived.** The OUT has no index file. `record` writes one from `accepted_games`. Part sizes
   come from disk and are checked against the acceptance row's `bytes`. A part the row binds as absent is left out of
   the index, so that game gives a refused row through `docs_of`.
4. **The capture index sha256 is per host.** `Pins._check` opens `pin["path"]` exactly as written, so the index
   paths must be absolute, and its sha256 cannot agree across hosts as the brief asks. `compare` matches a path-free
   content digest instead, recomputed from the index bytes, and matches every other pin by sha256.
5. **The record's `outputs` are prior output folders only:** the Phase 1 OUT and each `--prior-output`. This is the
   loader contract's "Phase 1 and prior Phase 2". Phase 2 OUTs are counted through the dispatcher's output registry,
   and the driver's own files are listed under `paths`. `units.json`, `scoring_units.json` and `dlog.json` live in
   `$DIR`. They are not under any listed output, so they do not count toward the 1 GB cap.
6. **`units` calls `write_units` with `docs_of(pins)` only.** `units_of(pins, gate)` is `write_dlog`'s argument for a
   shrink. The brief's step 2 names both. `write_units` takes no `units_of`, and a second full prepare pass to call
   it would add nothing.
7. **Settings are fixed once, at the first `timing`.** `recommended_workers()` depends on the memory free at that
   moment, and `verify_dlog` refuses another worker count or hard cap once timing has been charged. The hard cap
   defaults to plan 9's 21600 s and the disk cap to `DISK_CAP`; neither can be raised above those values. On Linux
   `timing` prints the same 6-hour cap, which plan 9 sets for the Mac; the plan gives Linux no Phase 2 cap.
8. **Write-once files.** `campaign.json`, `units.json` and `dlog.json` refuse a rewrite. Replacing one needs a new
   `$DIR`, or the owner's approval to remove the old file.
9. **Timing OUTs are `timing_<n>`.** The step picks the first one without a receipt, or the next number.
10. **Provenance is checked again at every step**, on the pinned bytes, not only at `record`.
11. **The Phase 1 ledgers are refused as the Phase 2 host ledger** (the OUT's `ledger.jsonl` and
    `round32_dispatch.HOST_LEDGER`).
12. **Real data read while building:** the file list and sizes under `runs/round32_phase1/phase1_mac`, plus beyond
    that allowance its `manifest.json`, the first row of `ledger.jsonl`, the row counts (1655 pass rows of 1655), the
    sha256 of `ledger.jsonl` (`9b9c4f47...`) and of `launch.json`. Also read: the committed result's `inputs` and
    `digest`, and the committed gate verdict's top-level keys. No step ran on the real data and no Phase 2 outcome
    was computed.
13. **`units.json` holds a public state per ok row and is not counted toward the 1 GB cap** (call 5). Its size is
    in the summary (`units_bytes`) so the coordinator can add it to the disk report.
14. **The "synthetic" capture documents are relabelled Round 24 development states**
    (`archive/round24/replay_c2/exits`), as in the stage 2a tests. Where that archive is absent the tests that need it
    skip.
15. **The blocker catch is narrow.** `dlog` reports the BLOCKER only for the loader's verdict refusal on a gate file
    without a `"verdict"` key. Any other `PinError` (a changed pin inside `units_of`) passes through as itself.

## Tests

`tests/test_round32_p2_campaign.py`: 19 tests, all pass on Linux (4 cores, `--basetemp` and `TMPDIR` under
`jobs/round32_p2_wiring/`, 29 s). They use synthetic files only: a synthetic Phase 1 OUT that `accepted_games`
accepts, built from the stage 2a writer-shaped capture documents (Round 24 development states, relabelled). Digests
and the roster check are injected as function arguments. Timing launches run through the real
`round32_p2_dispatch.main` with worker doubles. A firewall refuses any open of the real Phase 1 and Phase 2 paths.

```bash
TMPDIR=$PWD/jobs/round32_p2_wiring/tmp taskset -c 0-3 ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q \
    tests/test_round32_p2_campaign.py --basetemp jobs/round32_p2_wiring/basetemp -p no:cacheprovider
```

Covered: the record's pins and index; seven provenance refusals (roster digest, altered body, sample, acceptance
ledger, gate sha256, gate not PASS, a Phase 1 ledger as host ledger); a changed accepted part; the index's absent
part and size check; the units summary with a refused row; a changed pin and a roster difference; the timing command,
fixed settings and the cap ceilings; timing, dlog and run end
to end at the full caps; the shrink blocker, its narrow catch and its contrast; missing inputs; compare across hosts, with a copied
index and a tampered one; the CLI.
