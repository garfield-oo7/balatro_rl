# Round 29 Stage B: operator scripts

Stage B of `notes/decisions/rust_port/round29_plan.md` (frozen; sections 8-10) under amendment A1: every chunk is
scheduled on the Mac. Linux commits each chunk's list, writes the receipt and token, and runs the per-chunk validity
check. It is also the fallback for a whole unstarted chunk moved under the battery rule. Every job runs from the job copies at
build head `e1bb69cf9237f18d5076ab19dff3e8fbb542cb70` (`jobs/round29/run`, outputs in `jobs/round29/out`, same paths
on both machines). The sizing record `round29/stageA/sizing.json` (sha256 `1384bb0d…0ae0c`) sets N = 1,000: deals
980000-980999 in 20 chunks of 50. N is at most 1,800, so no council approval or `--approval` flag is needed.

## Files

| File | What it is | sha256 |
|---|---|---|
| `chunks.tsv` | The fixed schedule: `chunk start machine`, rows 0-19, every machine `mac`. Never edited; a move is a record. | `41a14432df1703e1176b89dd603edaca124cbdbcf96283a7da3903818d61d7bc` |
| `control_lists/Bkk.txt` | Chunk kk's control list: all three copies × the 50 deals, in `round27_check.list_text` bytes. | listed in `control_lists.sha256` |
| `control_lists.sha256` | sha256 of the 20 control lists. | `524c4eb1932e7457fb02638c7eee197bef982e3760105f1c62190af2afe8ceb6` |
| `progress.tsv` | The table `stage-b --chunks` reads. The committer fills it, one row per chunk. | changes per chunk |
| `stageB_mac.sh` | Mac dispatcher: control, token, treatment; power gate; first-chunk stop. | |
| `stageB_linux.sh` | Linux committer (systemd user unit): pull, `lists-b`, commit and push, token, `chunk`. | |
| `test_stageB.py` | Stub test of both scripts (fakes for Python, ssh, scp, rsync, pmset, pgrep and the job copy's git). | |
| `lists/`, `reassign/` | Made by the committer (lists, receipts, check logs) and by the operator (move records). | |

Chunk kk (00-19) is the schedule row kk, deals 980000 + 50 × kk to +49. Files on both machines use the name `Bkk`.

## How the route works (read from the code at e1bb69cf9)

1. **The control's `--lh-deal-list`.** Route B plays committed lists only (`rust_shop_panel.py:1405`). A control list
   must hold all three copies on the whole chunk and no receipt (`:1453-1458`). No frozen hash exists for Stage B
   lists. The code checks the list's content, and the manifest pins the list file's sha256 (`:1003-1004`). A restart must
   match the manifest exactly (`:1015`), so the list bytes must not change between starts. The lists here are
   committed, in `list_text` format (`round27_check.py:238`: `shop13c_s<k>+ov2 <deal>` per line, sorted by copy then
   deal). `test_stageB.py` and the check below run each one through `read_deal_list`, `round29_chunk` and
   `parse_list`. Each launch passes `--list-sha256` from the file itself.
2. **The receipt.** `lists-b` validates the control and only then writes the treatment list at `--out` and the
   chunk-control receipt beside it, `X.txt` → `X.receipt.json` (`round29_check.py:1548`, `:1188`, `:1563-1569`). A
   second `lists-b` with the same `--out` refuses (`:1193`, created once). The committer runs it with
   `--out <notes checkout>/…/stageB/lists/Bkk.txt`, so the list and receipt land in the notes checkout and are committed
   there. The treatment launch needs `--round29-receipt` with its sha256 (`rust_shop_panel.py:1460-1463`). The receipt
   binds the chunk, machine, wheel, sizing, schedule, approval (`""`), reassignment (`""` or the record's sha256), the
   list sha256 and the control's results sha256.
3. **An empty list.** `lists-b` still writes a 0-byte list and a receipt. A launch with no listed game refuses
   (`rust_shop_panel.py:1423`). The row gets `treatment_out` `-`, and `chunk` takes `--treatment -` with `--list` and
   the receipt (`round29_check.py:1616`). A copy with zero listed games gets no job (`rust_shop_panel.py:860`).
4. **Finalization.** Stage B's checks do not need it (`finalized_failures`, `round29_check.py:1287`, is called by the
   smoke only, `:1391`). The receipt binds `control_results_sha256` to the raw bytes of whichever results file
   `read_out` finds, `.json` or `.json.gz` (`round27_check.py:290`, `shop22_check.py:198`). `stage-b` later re-hashes
   the control and compares. So the scripts finalize each job on its own machine **right after it ends, before any
   pull**, with `finalize_panel.py OUT --list FILE` (required for a Round 29 list output, `finalize_panel.py:65`). They
   never change the form afterwards, and close-out must not re-finalize. The panel resumes from `ckpt/*.jsonl` only
   (`rust_shop_panel.py:342`). A finalized out must therefore never be relaunched: both scripts skip the launch when
   `results.json` or `results.json.gz` exists.
5. **The two tables.** `chunks.tsv` (the schedule) is `chunk<TAB>start<TAB>machine`, rows `i`, `980000+50i`,
   `mac|linux` (`rust_shop_panel.py:1307`). It is verified here by `round29_schedule` and `round29_host` on the real
   sizing record. `progress.tsv` (the chunks table) has the columns `stage-b` requires (`round29_check.py:1648`):
   `chunk start machine control_out treatment_out list_file list_sha256 receipt receipt_sha256 status`. It also has
   the optional `reassignment reassignment_sha256` (`-` for an unmoved chunk). The status starts at `not_counted` and
   becomes `done` after the chunk check (`round27_check.py:121`). The committer writes absolute Linux paths, so the
   readout runs on Linux.
6. **Flags per launch** (route B, `rust_shop_panel.py:1356`; stray flags refused at `:1395`):
   - both arms: `--round29-production B --round29-head H --round29-sizing F --round29-sizing-sha256 S
     --round29-schedule chunks.tsv --round29-schedule-sha256 S --lh-deal-list F --list-sha256 S --agents` (all three)
     `--arms` (one) `--workers 12 --chunks 4 --out OUT`;
   - the treatment adds `--round29-receipt Bkk_list.receipt.json --round29-receipt-sha256 S`;
   - a moved chunk adds `--round29-reassignment F --round29-reassignment-sha256 S` to both arms;
   - no `--fresh` and no `LHF_H2_CHECK` (only the smoke takes it).

   The manifest binds `--chunks`, not `--workers` (`rust_shop_panel.py:1006`). `--chunks 4` is fixed for both arms:
   the control's 3 × 50 games become 12 pieces, and a treatment list (a few to about 25 pairs per copy) also becomes
   at most 12 pieces. These are Round 27's values.
7. **The checker calls** (`round29_check.py:1797-1808`): `lists-b --control OUT --deals START 50 --machine M --sizing F
   --sizing-sha256 S --schedule chunks.tsv --schedule-sha256 S [--reassignment F --reassignment-sha256 S]
   --build-head H --out LIST`. `chunk` takes the same flags with `--treatment OUT|- --list F --receipt F
   --receipt-sha256 S` in place of `--out`. Both resolve the host through `round29_host` (`:1514`). Relative paths
   resolve against the checker's own repo root (`shop09_check.py:150`), so the scripts pass absolute paths.

## Setup (once, before the first launch)

1. Merge this branch into `jackdaw-rust-upgrade` (plan section 9: the schedule is committed before the first launch)
   and log the schedule row with the chunks.tsv sha256 above.
2. Update the Linux notes checkout and deploy the scripts. Copy only the listed files. Run each script from its
   deployed copy, never from the notes checkout: the committer moves that checkout, and bash reads a script as it
   runs.

   ```bash
   N=~/.t3/worktrees/balatro_rl/round29-sched; R29=$N/notes/decisions/rust_port/round29
   J=~/personal_projects/balatro_rl/jobs/round29; MJ=personal_projects/balatro_rl/jobs/round29
   git -C $N fetch origin && git -C $N checkout --detach origin/jackdaw-rust-upgrade
   mkdir -p $J/stageB $J/logs && cp $R29/stageB/stageB_linux.sh $J/stageB/
   (cd $R29/stageB && ls stageB_mac.sh chunks.tsv control_lists.sha256 control_lists/B*.txt) > $J/logs/stageB_deploy.files
   ssh mac "mkdir -p $MJ/stageB/control_lists"
   rsync -a --files-from=$J/logs/stageB_deploy.files $R29/stageB/ mac:$MJ/stageB/
   scp $R29/stageA/sizing.json mac:$MJ/stageB/sizing.json
   ssh mac "cd $MJ/stageB && shasum -a 256 stageB_mac.sh chunks.tsv control_lists.sha256 sizing.json && \
     (cd control_lists && shasum -a 256 -c --quiet ../control_lists.sha256) && echo DEPLOY_OK"
   sha256sum $R29/stageB/stageB_mac.sh $J/stageB/stageB_linux.sh
   ```

   Both scripts check the sizing, schedule and control-list hashes, the job copy's HEAD and a clean tree at start.

## Launch

1. Linux committer, as a systemd user unit (it waits for the Mac's first control):

   ```bash
   systemd-run --user --unit=round29-stageB-linux --collect /bin/bash $J/stageB/stageB_linux.sh
   ```

2. Mac checks (plan section 9), then log one row with the output: `ssh mac uptime`, no `rust_shop_panel.py` running
   (`ssh mac pgrep -fl rust_shop_panel.py` prints nothing), and `ssh mac 'pmset -g batt'` says `AC Power`. On
   battery: ask the owner and start the 5-minute timer (below). The dispatcher prints `scripts/machine.py` before each
   launch.
3. Mac dispatcher, first chunk only (the default). It runs `caffeinate -i -w <its pid>` itself:

   ```bash
   ssh mac "cd $MJ && nohup /bin/bash stageB/stageB_mac.sh > out/stageB_nohup.log 2>&1 < /dev/null &"
   ```

4. Wake: arm the heartbeat (a T3 scheduled task, about 2 h) and a background until-loop on the markers:

   ```bash
   until ssh mac "cd $MJ/out && ls stageB_FAILED stageB_WAIT_AC stageB_STOPPED stageB_games_DONE linux_committer_FAILED 2>/dev/null | grep -q ." \
     || [ -e $J/out/STAGEB_FAILED ] || [ -e $J/out/STAGEB_ALL_DONE ]; do sleep 300; done
   ```

5. Check the first chunk. The Mac stops after B00 with `stageB_STOPPED`. Wait for row 0 `done` in `progress.tsv` on
   origin, then read `lists/B00_lists.txt`, `lists/B00_chunk.txt` (gates PASS) and both status files. Release the
   rest:

   ```bash
   ssh mac "cd $MJ && rm -f out/stageB_STOPPED && nohup /bin/bash stageB/stageB_mac.sh --all >> out/stageB_nohup.log 2>&1 < /dev/null &"
   ```

Status files: Mac `out/stageB_status.txt`, Linux `jobs/round29/logs/stageB_linux_status.txt`, journal of
`round29-stageB-linux`. They report validity, counts and timing only. The panel's own end summary on a Round 29 route
prints games and seconds only. Do not open any results before the readout (plan section 8: no interim looks).

## Markers and recovery

| Where | Marker | Meaning and action |
|---|---|---|
| Mac `out/` | `stageB_WAIT_AC` | On battery: before a launch it waits; a running job is paused (`kill -STOP` of its group). Battery rule below. |
| Mac `out/` | `PERMIT_BATTERY` | Operator writes it after the owner's yes (`ssh mac "touch $MJ/out/PERMIT_BATTERY"`); the dispatcher removes it when AC returns. |
| Mac `out/` | `stageB_WAIT_BUSY` | Another `rust_shop_panel.py` runs on the Mac; the next launch waits. |
| Mac `out/` | `stageB_FAILED` | A job or its finalization failed. Read the status line and `out/<job>.log` or `<job>_finalize.log`, fix it, remove the marker, rerun with `--all`. The job resumes in its out. The committer keeps waiting. |
| Mac `out/` | `stageB_STOPPED` | Clean stop: first chunk done, or `STOP_stageB`. Remove it when you rerun. |
| Mac `out/` | `STOP_stageB` | Operator: stop before the next chunk or while waiting for a token. A running job finishes first. |
| Mac `out/` | `stageB_games_DONE` | Every chunk is done on the Mac or moved. |
| Linux `out/`; on the Mac `linux_committer_FAILED` | `STAGEB_FAILED` | The committer stopped. (The Mac's APFS volume ignores case, so the mirror has its own name: `STAGEB_FAILED` there would be the Mac's `stageB_FAILED`.) A `lists-b` or `chunk` **gate failure** is evidence (an invalid chunk): report it to the council, do not rerun. An infrastructure failure (ssh, git, push): fix it, remove `STAGEB_FAILED` on Linux and `linux_committer_FAILED` on the Mac, restart the unit (it first commits a row a stop left uncommitted), then rerun the Mac (it exits when it sees the marker while waiting for a token). |
| Linux `out/` | `STOP_stageB_linux` | Operator: stop the committer between steps. |
| Linux `out/` | `STAGEB_ALL_DONE` | All 20 rows `done` and pushed: run the readout. |

Both scripts are safe to rerun. Jobs with `_DONE` are skipped. An out with results is finalized, not relaunched. A
row whose receipt exists skips `lists-b`, and a committed row skips to the token. The committer writes the token only
after the list commit is on `origin/jackdaw-rust-upgrade`. If the dispatcher died while a job was paused, resume the
job with `ssh mac 'kill -CONT -<pgid>'` before rerunning (the rerun waits while that job runs).

## Battery rule and moving a chunk to Linux

On battery before a launch, the dispatcher waits with `stageB_WAIT_AC`. Ask the owner whether to run on battery and
start a 5-minute timer (`sleep 300` with `run_in_background`). On a yes, write `PERMIT_BATTERY`. With no yes when the
timer fires, the chunk can move to Linux only if it is unstarted. A partial chunk stays on the Mac and waits for AC.
To move chunk kk (start S = 980000 + 50 × kk):

1. Confirm it is unstarted: `ssh mac "ls $MJ/out/Bkk_control $MJ/out/Bkk_control.log"` finds nothing, and the
   campaign log and `progress.tsv` show no launch for it.
2. Write the Mac marker first, then repeat check 1. If `Bkk_control` exists now, remove the marker: the chunk stays.

   ```bash
   ssh mac "echo '<YYYY-MM-DD HH:MM SGT> <reason>' > $MJ/out/Bkk_MOVED"
   ```

3. In your own worktree on `jackdaw-rust-upgrade`, write `notes/decisions/rust_port/round29/stageB/reassign/Bkk.json`
   (format from `build_report.md`, accepted by `rust_shop_panel.round29_host`), commit, push, and log its sha256 with
   the date (SGT) and reason. Leave `chunks.tsv` and its sha256 unchanged.

   ```json
   {"tool": "round29 reassignment", "schedule_sha256": "41a14432df1703e1176b89dd603edaca124cbdbcf96283a7da3903818d61d7bc",
    "build_head": "e1bb69cf9237f18d5076ab19dff3e8fbb542cb70",
    "sizing_sha256": "1384bb0d84480a5f592f5949ab243623e58a43e143e90b5accc03d19c8a0ae0c", "chunk_start": S,
    "from": "mac", "to": "linux", "unstarted": true, "prior_launches": [], "logged": "YYYY-MM-DD HH:MM SGT, <reason>"}
   ```

4. Nothing else. When the committer reaches chunk kk it pulls the record and checks the Mac marker (and that the Mac
   has no `Bkk_control`). It rewrites that one `progress.tsv` row in place: machine `linux`, plus the record path and
   sha256. `stage-b` refuses a moved chunk that still has a row on its original machine (`round29_check.py:1694`). The
   committer commits the row and plays the control and treatment itself on Linux, with the record flags, W =
   `STAGEB_LINUX_W` (default 6, the smoke's Linux value). It then runs `lists-b` and `chunk` with `--machine linux` and
   the record flags. The Mac skips the chunk.

   The committer handles chunks in order. While it plays a moved chunk (about 2.7 times slower per game than the Mac),
   the Mac waits at the next chunk's token. To use a different W, restart the unit with
   `systemd-run --user --setenv=STAGEB_LINUX_W=8 …`. The manifest binds `--chunks`, not `--workers`, so W may change
   between starts.

## Readout (after `STAGEB_ALL_DONE`)

All 20 rows must be `done`. Run on Linux from the job copy, with the committed tables. No `--approval`: N = 1,000.

```bash
N=~/.t3/worktrees/balatro_rl/round29-sched; SD=$N/notes/decisions/rust_port/round29/stageB
git -C $N fetch origin && git -C $N checkout --detach origin/jackdaw-rust-upgrade
cd ~/personal_projects/balatro_rl/jobs/round29/run && ~/.cache/jdvenvs/py-rust023/bin/python scripts/round29_check.py stage-b \
  --chunks $SD/progress.tsv --schedule $SD/chunks.tsv \
  --schedule-sha256 41a14432df1703e1176b89dd603edaca124cbdbcf96283a7da3903818d61d7bc \
  --sizing $N/notes/decisions/rust_port/round29/stageA/sizing.json \
  --sizing-sha256 1384bb0d84480a5f592f5949ab243623e58a43e143e90b5accc03d19c8a0ae0c \
  --build-head e1bb69cf9237f18d5076ab19dff3e8fbb542cb70 --out $SD/readoutB.json > $SD/readoutB.txt 2>&1
```

On HELPS it also writes `readoutB.receipt.json` (the panel route needs it). Commit the readout from the notes checkout.
Deadline (plan section 8): seven days after the first Stage B launch, report checked counts only and pause launches.
At close-out do not re-finalize the outs: the receipts bind the bytes of the finalized results.

## Test

```bash
nice -n 10 ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q notes/decisions/rust_port/round29/stageB/test_stageB.py
```

It runs both scripts end to end against fakes. It covers the first-chunk stop, a treatment crash and its resume (same
argv, same out), a finalize crash after results (no relaunch), the empty-list token, a chunk moved to Linux, the STOP
files, the power gate, and a committer restart after a failed list commit (the pending row is committed, no second
`lists-b`, no token before the push). It then replays every recorded `rust_shop_panel.py` call through the real argparse and
the whole Round 29 precheck, on the real sizing record, schedule and lists, stopping at the manifest before any
worker. Every `lists-b` and `chunk` call, and the readout command above, go through `round29_check.main` up to the
empty control folder. `stageB_mac.sh` also parses under the Mac's `/bin/bash` 3.2 (`bash -n`).
