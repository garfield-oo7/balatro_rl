# Round 29 descriptive panel: operator steps

The Stage B verdict is HELPS, so the frozen plan (`notes/decisions/rust_port/round29_plan.md`, section 8 "Routes" and
the section 10 row for 100000-100299) admits one descriptive panel row: LHF2RR78AOa4 with the three copies
`shop13c_s1+ov2`, `shop13c_s2+ov2` and `shop13c_s3+ov2` on the 300-deal panel 100000-100299 (900 games), played on the
Mac. The panel gives no verdict. The verdict stays Stage B's.

| Input | Path | sha256 |
|---|---|---|
| Build head (job copies on both machines) | `jobs/round29/run` | `e1bb69cf9237f18d5076ab19dff3e8fbb542cb70` |
| Stage B readout, verdict HELPS | `round29/stageB/readoutB.json` | `d99bef1c4e95df8baaf93343b2233f1ddc2964935b025fd83351fcff89ba7e8f` |
| HELPS receipt (gate `helps`) | `round29/stageB/readoutB.receipt.json` | `d6ac05f9af802ea1a902eb166829d075055fbaf7d8abdd16f4f35759a063808f` |

Files here: `panel_mac.sh` (the Mac launcher), `test_panel.py` (its stub test), this README.

## How the route works (read from the code at e1bb69cf9)

Line numbers are in `scripts/rust_shop_panel.py` unless a file is named.

1. **Launch flags.** The panel route is chosen by the verdict flags (`:1392`). It needs `--round29-head H`
   (`:1372`), the readout with its sha256 (tool `round29_check stageB`, verdict HELPS, the same build head, `:1465-1467`)
   and the HELPS receipt with its sha256 (gate `helps`, binding the readout's sha256, `:1468`). It plays one arm,
   LHF2RR78AOa4 (`:1387`, `rust_scripted_shop.py:406` `ROUND29_ROUTE_ARMS["panel"]`), on all three copies and
   `--seed-offset 100000 --seeds 300` only (`:1469-1470`). It takes no list (`:1417-1418`) and no sizing, schedule,
   approval or reassignment flag (`:1395-1399`). `--workers 12 --chunks 12` are Round 27's panel values (campaign log
   row 953, 2026-11-20, `W=12 chunks=12`). The manifest pins `--chunks` and the deal range, not `--workers`
   (`:1003-1009`). A restart into the same `--out` must match the first start exactly (`:1011-1015`), so the launcher
   keeps the out path, the deploy paths and `--chunks` fixed.
2. **`LHF_H2_CHECK` must be off.** The live H2 check runs in the smoke only (`:1211` `ROUND29_H2_ROUTES`). Every other
   route refuses it on (`:1471-1473`). The checker expects `h2_check "0"` in the panel manifest
   (`round29_check.py:771`, `:684-686`). `panel_mac.sh` unsets it before the launch.
3. **Order: games, finalize, pull, AO check, panel check, export.** Two facts fix it.
   - `round29_check.py panel` (`round29_check.py:1741`) writes the `panel` receipt only on PASS. It binds
     `results_sha256`, the sha256 of the raw bytes of the results file that `read_out` finds (`round27_check.py:290`).
     `read_out` takes `results.json` when it exists, else `results.json.gz` (`shop22_check.py:925`, `:194-198`).
   - The export hashes the raw bytes of the file named in `--record-from` and requires that receipt to bind them
     (`:1533-1535`).

   So the check and the export must read the same file in the same form. Finalize first, on the Mac, right after the
   games (`panel_mac.sh`). The check then binds `results.json.gz`, and the export names `results.json.gz`. These are
   the bytes that are kept, as for every Stage B out and Round 27's panel row (export from `results.json.gz`, commit
   64a65a84e). Checking `results.json` and finalizing later would leave a receipt bound to a file that no longer
   exists. After the check, never re-finalize, relaunch or rewrite the out. `panel_mac.sh` refuses to write
   `panel_DONE` unless `results.json.gz` exists and `results.json` does not. With both present, the checker would bind
   the uncompressed file and the export of the `.gz` would refuse. `test_panel.py` shows both refusals.
4. **Finalization of a range output.** The panel output has `seed_offset 100000, n 300`, so `finalize_panel.py OUT`
   takes no `--list` (`finalize_panel.py:131-142` at e1bb69cf9, `check_complete`). The panel resumes from
   `ckpt/*.jsonl` only (`:342`), so a finalized out must never be relaunched. The launcher finalizes an out that
   already holds results and never relaunches it.
5. **The AO never-drop rule.** The finalizer at e1bb69cf9 predates `scripts/ao_check.py` and has no AO refusal. The
   current `finalize_panel.py` has one (commit 4451838f2). So `scripts/ao_check.py` runs on the pulled output from the
   notes checkout, and must print PASS before the panel check. LHF2RR78AOa4 is an AO arm (`ao=True`,
   `rust_scripted_shop.py:132`). The Stage B treatment B00 passes it (3 jobs, 70 games, 88 reorder events).
6. **Where `--record` writes.** The data folder is `reevaluate.data_dir()`, `<checkout>/data/jackdaw_<version>/`
   (`scripts/reevaluate.py:238`). The export writes these files (`record`, `:571-664`):
   - rows `shop13c_s{1,2,3}+ov2+shopLHF2RR78AOa4` in `data/jackdaw_0.2.3/eval_summary.csv`, `eval_histogram.csv` and
     `per_seed.csv`. Other agents' rows are kept.
   - the folders `data/jackdaw_0.2.3/shop_baseline/shop13c_s{k}+ov2+shopLHF2RR78AOa4/`. It refuses if one exists.

   The LHF rows (`lhf`, `h2_boards`, `net_type`) reach `lh_decisions.csv` as extra columns (`_write_csv`, `:557`). The
   `lhf_exec` stream is not exported. It stays in the raw `results.json.gz`.
   The export must run from a **notes checkout at the current `jackdaw-rust-upgrade` head**, never from a job copy, so
   the rows land in the checkout that commits them. Round 27's panel row was recorded on Linux from the notes checkout
   (commit 64a65a84e). The export has no HEAD check (`:1515-1542`). Its code equals the build head's: between
   e1bb69cf9 and `origin/jackdaw-rust-upgrade` (1a9ea6368), `scripts/` and `native/` differ only in `ao_check.py` and
   `finalize_panel.py`, and `data/` does not differ. Step 6 below checks this before the export.

## Run time (estimate)

About **2 h 25 min** on the Mac at W = 12. The range is 2 h 20 min to 2 h 50 min. The plan's figure was 3-4 h.

- Anchor (measured): Round 27's panel played the same 900 deals (LH2RR78AOa4, W = 12, `--chunks 12`) on the Mac in
  2 h 17 min (15:39-17:56Z on 20 Nov, 23:39-01:56 SGT).
- LHF's cost (measured, paired): Stage B checkpoints give per-game seconds. B11 and B16 are excluded because they were
  restarted. The other 18 chunks hold 2,700 control games at 96.3 s each. On the 1,155 pairs LHF played, the control
  took 103.4 s per game and LHF 117.3 s. That is 6.0 s more per game over all deals, a factor of 1.062, if LHF's
  other games cost what the control's do. That is inferred, not measured: Stage B did not play them, and the plan fills
  them with difference 0 because LHF plays the control's game there. So the estimate is 2 h 17 min × 1.062 ≈ 2 h 25 min.
- Upper end (inferred): the unpaired totals from the logs, 118.6 worker-s per LHF game against 97.0 per control game
  (factor 1.22), give 2 h 48 min. That factor overstates LHF's cost, because the treated pairs are the longer games.

## Steps

Shell variables used below (Linux):

```bash
N=~/.t3/worktrees/balatro_rl/round29-sched          # a notes checkout of jackdaw-rust-upgrade (Stage B's)
R29=$N/notes/decisions/rust_port/round29
J=~/personal_projects/balatro_rl/jobs/round29; LO=$J/out
MJ=personal_projects/balatro_rl/jobs/round29; MO=$MJ/out  # Mac paths, relative to the Mac home
P=panel_LHF2RR78AOa4; H=e1bb69cf9237f18d5076ab19dff3e8fbb542cb70
V=d99bef1c4e95df8baaf93343b2233f1ddc2964935b025fd83351fcff89ba7e8f
PY=~/.cache/jdvenvs/py-rust023/bin/python
```

### 1. Deploy (after this branch is merged into `jackdaw-rust-upgrade`)

```bash
git -C $N fetch origin && git -C $N checkout --detach origin/jackdaw-rust-upgrade
ssh mac "mkdir -p $MJ/panel"
scp $R29/panel/panel_mac.sh $R29/stageB/readoutB.json $R29/stageB/readoutB.receipt.json mac:$MJ/panel/
ssh mac "cd $MJ/panel && shasum -a 256 panel_mac.sh readoutB.json readoutB.receipt.json"
sha256sum $R29/panel/panel_mac.sh
```

The Mac must print `d99bef1c…` for `readoutB.json` and `d6ac05f9…` for `readoutB.receipt.json`. Its
`panel_mac.sh` hash must equal the local one. Log the row with the three hashes.

### 2. Launch on the Mac

Check the Mac first (plan section 9, AGENTS.md power rule) and log the output:

```bash
ssh mac uptime
ssh mac "pgrep -fl '[r]ust_shop_panel'"      # prints nothing
ssh mac 'pmset -g batt'                      # Now drawing from 'AC Power'
```

On battery: ask the owner and start the 5-minute timer (a background `sleep 300` with `run_in_background`). On a yes,
`ssh mac "touch $MO/PERMIT_BATTERY"`. With no yes, wait for AC. The panel route is Mac-only.

```bash
ssh mac "cd $MJ && nohup /bin/bash panel/panel_mac.sh > out/panel_nohup.log 2>&1 < /dev/null &"
```

The launcher checks the job copy's HEAD and clean tree and both sha256 values, then plays, finalizes and writes
`out/$P.sha256` and `out/panel_DONE`. It runs `caffeinate -i -w <its pid>` itself. Status: `out/panel_status.txt`
(counts and timing only). Wake on the markers:

```bash
until ssh mac "cd $MO && ls panel_DONE panel_FAILED panel_WAIT_AC 2>/dev/null | grep -q ."; do sleep 300; done
```

| Mac `out/` marker | Meaning and action |
|---|---|
| `panel_WAIT_AC` | On battery. Before the launch it waits. A running job is paused (`kill -STOP` of its group). Battery rule above. |
| `PERMIT_BATTERY` | The owner's yes. The launcher removes it when AC returns. |
| `panel_WAIT_BUSY` | Another `rust_shop_panel.py` runs on the Mac. The launch waits. |
| `panel_FAILED` | A check, the job or its finalization failed. Read `panel_status.txt` and `out/$P.log` or `out/${P}_finalize.log`. Fix the cause, remove the marker, then rerun the launch command. The job resumes in its out. An out with results is finalized only. |
| `panel_DONE` | Games finalized and listed. A rerun does nothing. |

If the launcher died while the job was paused, resume the job with `ssh mac 'kill -CONT -<pgid>'` first.

### 3. Pull to Linux

Explicit file list from the Mac's own sha256 list, then a check here (the Stage B committer's `pull`):

```bash
scp mac:$MO/$P.sha256 $LO/$P.sha256
grep -q ' \./results\.json\.gz$' $LO/$P.sha256 && grep -q ' \./manifest\.json$' $LO/$P.sha256 \
  && grep -q ' \./finalized\.json$' $LO/$P.sha256 && ! grep -q ' \./results\.json$' $LO/$P.sha256
awk '{print $2}' $LO/$P.sha256 > $LO/$P.files
mkdir -p $LO/$P && rsync -a --files-from=$LO/$P.files mac:$MO/$P/ $LO/$P/
(cd $LO/$P && sha256sum -c --quiet ../$P.sha256) && \
  [ "$(cd $LO/$P && find . -type f | wc -l)" -eq "$(wc -l < $LO/$P.sha256)" ] && echo PULL_OK
```

### 4. AO never-drop rule (notes checkout)

```bash
nice -n 10 $PY $N/scripts/ao_check.py $LO/$P
```

It must print `PASS` with reorder events for LHF2RR78AOa4. On FAIL, stop: no panel check and no export. Report it to
the owner (an AO exception needs the owner's sign-off).

### 5. Panel validity check (Linux job copy at the build head)

Check the job copy's HEAD first and stop unless it prints H with no tracked changes. Then run the check like the
Stage B readout, from the job copy, with absolute paths (relative paths resolve against the checker's
repo root). The report and receipt land in the notes checkout:

```bash
cd $J/run && git rev-parse HEAD && git status --porcelain --untracked-files=no    # H, then nothing
nice -n 10 $PY scripts/round29_check.py panel --panel $LO/$P \
  --verdict $R29/stageB/readoutB.json --verdict-sha256 $V --build-head $H \
  --out $R29/panel/panel_check.json > $R29/panel/panel_check.txt 2>&1; echo rc=$?
```

On PASS, `rc=0`. `panel_check.txt` ends with `panel: 900 LHF games of 900; results sha256 …; PASS -> …` and
`receipt panel -> … sha256 S`, and the checker writes `$R29/panel/panel_check.receipt.json`. Log S. `rc=1` (a gate
failed) or `rc=2` (refused) is evidence. Report it to the council and do not export.

### 6. Export the rows (notes checkout at the current `jackdaw-rust-upgrade` head)

```bash
cd $N && git fetch origin && git status --short --untracked-files=no    # nothing; HEAD = origin/jackdaw-rust-upgrade
git diff --name-only $H HEAD -- scripts/ native/   # only scripts/ao_check.py and scripts/finalize_panel.py
nice -n 10 $PY scripts/rust_shop_panel.py --agents shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2 \
  --arms LHF2RR78AOa4 --seeds 300 --seed-offset 100000 --record --record-from $LO/$P/results.json.gz \
  --round29-head $H --round29-verdict $R29/stageB/readoutB.json --round29-verdict-sha256 $V \
  --round29-receipt $R29/panel/panel_check.receipt.json --round29-receipt-sha256 S \
  --entry "NN; descriptive panel row of the Round 29 treatment, the next baseline, played on the Mac at e1bb69cf9"
```

If the `git diff` lists any other file, stop. The export code then differs from the build, and that needs a decision.
`NN` is the lab-notebook entry of the write-up. `S` is the panel receipt's sha256 from step 5. Leave
`LHF_H2_CHECK` unset.

Commit from the notes checkout:
- `data/jackdaw_0.2.3/{eval_summary,eval_histogram,per_seed}.csv`, with appended rows only;
- the three `shop_baseline/...+shopLHF2RR78AOa4/` folders;
- `round29/panel/panel_check.{json,txt,receipt.json}`;
- a copy of `$LO/$P.sha256`.

`$N` is detached, so push with `git -C $N push origin HEAD:jackdaw-rust-upgrade`. The write-up then follows AGENTS.md "After every training run": results page,
notebook entry, README row.

At close-out (`notes/campaign_protocol.md` step 7) do not re-finalize the panel out. The receipt binds its finalized
bytes.

## Test

```bash
nice -n 10 ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q notes/decisions/rust_port/round29/panel/test_panel.py
```

The test runs `panel_mac.sh` under bash with fakes for Python, pmset, pgrep and the job copy's git. It covers these
cases:
- a full run: one launch, then finalize, then a sha256 list that checks, then `panel_DONE`. `LHF_H2_CHECK=1` in the
  environment is unset before the launch. A rerun does nothing.
- a crash, resumed with the same argv into the same out.
- a finalize crash after results: the rerun finalizes and does not relaunch.
- refusals before any launch: wrong HEAD, tracked changes, a changed readout or receipt.
- the power gate: waits on battery and while another panel runs. Pauses a running job (its process is stopped, state
  `T`) and resumes it on AC. `PERMIT_BATTERY` allows a launch on battery.

It replays the recorded launch flags through the real argparse and the whole panel precheck, on the committed readout
and receipt, stopped at the manifest before any worker. The admission must be 3 copies × 300 deals. `LHF_H2_CHECK=1`
and a wrong receipt sha256 refuse. It runs step 6's export through the real record precheck, on a synthetic finalized
output and panel receipt, stopped before anything is recorded (`data/` unchanged). An export of `results.json` against
a receipt for the `.gz` refuses, and so does the reverse. It runs step 5's command through `round29_check.main` up to
an empty panel folder. It also parses `panel_mac.sh` with the Mac's `/bin/bash` 3.2 over ssh, and skips that case when
the Mac is unreachable.
